import asyncio
import json

import pytest
from pydantic import ValidationError

from app.agent.engine import investigate
from app.providers.gemini import Decision
from app.schemas.investigation import ExecutionBudget


def decision(action, tool=None, arguments=None, **kwargs):
    data = dict(action=action, tool=tool, arguments=arguments, hypotheses=[], questions=[],
                cause=None, citations=[], actions=[])
    return Decision(**(data | kwargs))


class MockInvestigator:
    """Test-only policy using discovered links and event text, never evaluation labels."""

    async def decide(self, context):
        if context["mode"] == "review":
            return decision("approve")
        records = context["records"]
        if not records:
            return decision("lookup", "get_order", {"order_id": context["identifiers"][0]})
        order = records[0]
        sources = {r["source"] for r in records}
        claim = {"claim": "Charge was declined", "status": "proposed"}
        if "payments" not in sources:
            return decision("lookup", "get_payment", {"payment_id": order["payment_id"]}, hypotheses=[claim])
        payment = records[1]
        if payment["status"] == "captured":
            claim.update(status="contradicted", evidence_ids=[payment["evidence_id"]])
        if payment["refund_id"] and not any(r["id"] == payment["refund_id"] for r in records):
            return decision("lookup", "get_refund", {"refund_id": payment["refund_id"]})
        if order["shipment_id"] and "shipping" not in sources:
            return decision("lookup", "get_shipment", {"shipment_id": order["shipment_id"]})
        if order["status"] == "backordered" and "inventory" not in sources:
            return decision("lookup", "get_inventory", {"sku": order["sku"]})
        if "logs" not in sources:
            return decision("lookup", "search_system_logs", {"order_id": order["id"]}, hypotheses=[claim])
        for row in records:
            if row.get("service") != "notifications" and any(
                word in row.get("message", "") for word in ("rejected", "dropped")
            ):
                return decision("finish", cause=row["message"], actions=["Review the failed operation."],
                                citations=[r["evidence_id"] for r in records if r["source"] != "logs" or r == row])
        return decision("inconclusive", questions=["Where is the next carrier scan?"])


@pytest.mark.parametrize("number,expected", [
    (1, "token expired"), (2, "invalid signature"), (3, "dropped"),
    (4, "missing currency"), (5, None),
])
def test_scenarios(number, expected):
    events = []
    case = asyncio.run(investigate(f"Investigate ORD-100{number}", MockInvestigator(), emit=events.append))
    report = case.final_report
    assert events == case.events
    assert all(e.investigation_id == case.investigation_id for e in events)
    assert case.status == ("completed" if expected else "inconclusive"), events
    assert len(case.evidence) == len(set(report.evidence_ids))
    assert report.findings == case.evidence
    assert all(item.call_id in {call.call_id for call in case.tool_history} for item in case.evidence)
    with pytest.raises(ValidationError):
        case.evidence[0].source = "changed"
    if expected:
        assert expected in report.root_cause.claim
        assert set(report.root_cause.evidence_ids) <= set(report.evidence_ids)
        assert report.rejected[0].claim == "Charge was declined"
        assert any(e.kind == "verification_started" for e in events)
    else:
        assert report.root_cause is None and report.questions
    if number == 1:
        print("MOCK", [call.name for call in case.tool_history], report.summary, report.root_cause.evidence_ids)


class Sequence:
    def __init__(self, *responses):
        self.responses = iter(responses)

    async def decide(self, context):
        return next(self.responses)


def test_invalid_duplicate_and_unknown_citation():
    request = decision("lookup", "get_order", {"order_id": "ORD-1001"})
    model = Sequence(
        decision("lookup", "get_order", {"order_id": "bad"}),
        request, request,
        decision("finish", citations=["00000000-0000-0000-0000-000000000000"], cause="Unverified"),
        decision("inconclusive"),
    )
    case = asyncio.run(investigate("ORD-1001", model))
    assert case.status == "inconclusive"
    assert len(case.evidence) == 1
    assert case.tool_history[0].error and case.tool_history[2].error
    assert case.final_report.root_cause is None


def test_limits():
    lookup = decision("lookup", "get_order", {"order_id": "ORD-9999"})
    budget = ExecutionBudget(max_tool_calls=1, max_model_calls=2, max_seconds=20)
    case = asyncio.run(investigate("ORD-9999", Sequence(lookup, lookup), budget))
    assert case.remaining_tools == case.remaining_models == 0
    assert case.status == "inconclusive" and len(case.tool_history) == 1


def test_model_failure():
    class Broken:
        async def decide(self, context):
            raise RuntimeError("private error")

    case = asyncio.run(investigate("test", Broken()))
    assert case.status == "failed"
    assert "private error" not in case.model_dump_json()
    assert case.events[-2].kind == "investigation_error"
