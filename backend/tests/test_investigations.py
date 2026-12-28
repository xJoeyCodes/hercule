import asyncio
import json
import threading
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine

from app.api import investigations
from app.main import create_app
from app.core.config import settings
from tests.test_engine import MockInvestigator


@pytest.fixture
def local(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'api.db'}")
    original = investigations.investigate

    async def mocked(query, **kwargs):
        return await original(query, provider=MockInvestigator(), **kwargs)

    monkeypatch.setattr(investigations, "investigate", mocked)
    yield engine
    engine.dispose()


def test_history_and_replay(local):
    with TestClient(create_app(local)) as client:
        scenarios = client.get("/api/scenarios").json()
        assert len(scenarios) == 5 and all(set(s) == {"id", "query"} for s in scenarios)
        paths = []
        for scenario in (scenarios[0], scenarios[-1]):
            result = client.post("/api/investigations", json={"query": scenario["query"]})
            assert result.status_code == 202
            paths.append("/api/investigations/" + result.json()["investigation_id"])
        for path in paths:
            stream = client.get(path + "/events")
            assert stream.headers["content-type"].startswith("text/event-stream")
            data = client.get(path).json()
            assert data["status"] == ("completed" if path == paths[0] else "inconclusive")
            assert data["metrics"]["tool_calls"] == len(data["tool_history"]) > 0
            assert data["metrics"]["elapsed_seconds"] > 0
            assert all(str(e["investigation_id"]) == data["investigation_id"] for e in data["events"])
            assert [json.loads(line[6:]) for line in stream.text.splitlines()
                    if line.startswith("data: ")] == data["events"]
            resumed = client.get(path + "/events", headers={"Last-Event-ID": "2"})
            assert resumed.text.startswith("id: 3\n")
            assert resumed.text == client.get(path + "/events?after=2").text
            assert client.get(path + "/events?after=9999").status_code == 400
            assert client.get(path + "/evidence").json() == data["final_report"]["findings"]
            assert all(path_id not in str(data["evidence"]) for path_id in
                       (["ORD-1005"] if path == paths[0] else ["ORD-1001"]))
    with TestClient(create_app(local)) as client:
        assert len(client.get("/api/investigations").json()) == 2
        assert client.get(paths[0]).json()["final_report"]["root_cause"]
        assert client.get(paths[1]).json() == data


def test_validation(local):
    with TestClient(create_app(local)) as client:
        for body in [{"query": " "}, {"query": "q" * 2001}, {"query": "ok", "id": "x"}]:
            assert client.post("/api/investigations", json=body).status_code == 422
        assert client.get("/api/investigations/invalid").status_code == 422
        assert client.get(f"/api/investigations/{uuid4()}").status_code == 404
        assert client.get("/api/investigations?limit=0").status_code == 422
        assert client.get("/api/scenarios", headers={"Origin": "https://example.org"}).headers.get(
            "access-control-allow-origin") is None


@pytest.mark.parametrize("code,expected", [(429, "rate limit"), (408, "timed out")])
def test_provider_errors(local, monkeypatch, code, expected):
    async def broken(self, context):
        if code == 408:
            raise httpx.ReadTimeout("sensitive")
        httpx.Response(code, request=httpx.Request("POST", "https://example.org")).raise_for_status()

    monkeypatch.setattr(MockInvestigator, "decide", broken)
    with TestClient(create_app(local)) as client:
        key = client.post("/api/investigations", json={"query": "test"}).json()["investigation_id"]
        response = client.get(f"/api/investigations/{key}/events")
        assert expected in response.text and "sensitive" not in response.text
        assert client.get(f"/api/investigations/{key}").json()["status"] == "failed"


def test_interleaved_checkpoints(local, monkeypatch):
    both_started = threading.Event()
    release = threading.Event()
    waiting = set()
    original = MockInvestigator.decide

    async def pause_after_order(self, context):
        if len(context["records"]) == 1:
            waiting.add(context["records"][0]["id"])
            if len(waiting) == 2:
                both_started.set()
            await asyncio.to_thread(release.wait, 10)
        return await original(self, context)

    monkeypatch.setattr(MockInvestigator, "decide", pause_after_order)
    with TestClient(create_app(local)) as client:
        try:
            ids = {}
            for order in ("ORD-1001", "ORD-1002"):
                result = client.post("/api/investigations", json={"query": order})
                ids[order] = result.json()["investigation_id"]
            assert both_started.wait(8)
            for order, key in ids.items():
                snapshot = client.get(f"/api/investigations/{key}").json()
                assert snapshot["status"] == "investigating"
                assert [e["record_id"] for e in snapshot["evidence"]] == [order]
        finally:
            release.set()
        for order, key in ids.items():
            stream = client.get(f"/api/investigations/{key}/events?after=1")
            assert "report_completed" in stream.text
            assert client.get(f"/api/investigations/{key}").json()["status"] == "completed"
        cors = client.options(f"/api/investigations/{key}/events", headers={
            "Origin": str(settings.frontend_url).rstrip("/"),
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "Last-Event-ID",
        })
        assert cors.status_code == 200
