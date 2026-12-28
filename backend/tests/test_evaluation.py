import asyncio
from uuid import uuid4

from app.api.investigations import SCENARIOS
from evaluations.runner import compare, score
from tests.test_engine import MockInvestigator, decision


def test_invalid_claim():
    result = score("ORD-1001", "completed", "Carrier token expired", [uuid4()], [], 2, 1)
    assert result["citations_valid"] is False
    assert result["unsupported_root_claim"]
    assert result["required_retrieval"] == 0
    wrong = score("ORD-1002", "completed", "Carrier token expired", [], [], 0, 1)
    assert not wrong["cause_match"]
    assert score("ORD-1005", "failed", None, [], [], 0, 1)["insufficient_handled"] is None


def test_mock_comparison():
    class NoTools:
        def __init__(self):
            self.queries = []

        async def decide(self, context):
            assert set(context) == {"query"}
            self.queries.append(context["query"])
            return decision("inconclusive")

    baseline = NoTools()

    async def run():
        return [pair async for pair in compare(MockInvestigator(), baseline, SCENARIOS)]

    pairs = asyncio.run(run())
    assert baseline.queries == [s["query"] for s in SCENARIOS]
    for pair in pairs:
        assert pair["baseline"]["tool_calls"] == 0
        hercule = pair["hercule"]
        assert hercule["seconds"] > 0 and hercule["tool_calls"] > 0
        assert hercule["required_retrieval"] == 1
        if pair["id"] == "ORD-1005":
            assert hercule["insufficient_handled"]
        else:
            assert hercule["cause_match"] and hercule["citations_valid"]
            assert not hercule["unsupported_root_claim"]
    print("MOCK", [(p["id"], p["hercule"]["tool_calls"], round(p["hercule"]["seconds"], 3)) for p in pairs])
