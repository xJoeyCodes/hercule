import asyncio

import httpx
import pytest
from pydantic import SecretStr

from app.agent.engine import investigate
from app.core.config import settings
from app.providers.gemini import Gemini
from app.schemas.investigation import ExecutionBudget
from tests.test_engine import decision


@pytest.mark.parametrize("mode", ["missing", "unauthorized", "invalid_json"])
def test_fail_closed(monkeypatch, mode):
    monkeypatch.setattr(settings, "gemini_api_key", None)
    monkeypatch.setattr(settings, "gemini_model", "test-model")

    async def post(self, url, **kwargs):
        return httpx.Response(401 if mode == "unauthorized" else 200,
                              request=httpx.Request("POST", url), json={
                                  "candidates": [{"content": {"parts": [{"text": "garbage"}]}}]
                              })

    monkeypatch.setattr(httpx.AsyncClient, "post", post)
    provider = None if mode == "missing" else Gemini("test-model", SecretStr("dummy-test-value"))
    case = asyncio.run(investigate("Check ORD-1001", provider))
    assert case.status == "failed"
    assert not case.tool_history
    assert "dummy-test-value" not in case.model_dump_json()


def test_repeating_provider_cannot_loop():
    class Repeat:
        async def decide(self, context):
            return decision("lookup", "get_order", {"order_id": "ORD-9999"})

    limits = ExecutionBudget(max_model_calls=5, max_tool_calls=3, max_seconds=30)
    case = asyncio.run(investigate("ORD-9999", Repeat(), limits))
    assert case.status == "inconclusive"
    assert len(case.tool_history) == 3
    assert all(item.error for item in case.tool_history[1:])
    assert not case.evidence
