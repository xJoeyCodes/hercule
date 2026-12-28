"""Refresh browser examples from offline test runs using simulated records."""
import asyncio
import json
from pathlib import Path

from app.agent.engine import investigate
from app.api.investigations import SCENARIOS
from tests.test_engine import MockInvestigator


async def export():
    rows = []
    for scenario in SCENARIOS:
        case = await investigate(scenario["query"], MockInvestigator())
        if case.status not in ("completed", "inconclusive"):
            raise RuntimeError(f"Could not produce sample for {scenario['id']}")
        rows.append({
            "id": scenario["id"],
            "query": case.query,
            "status": case.status,
            "summary": case.final_report.summary,
            "questions": case.final_report.questions,
            "checks": [
                {"name": tool.name, "arguments": tool.arguments,
                 "records": [e.record_id for e in case.evidence if e.call_id == tool.call_id]}
                for tool in case.tool_history
            ],
            "evidence": [json.loads(e.observation) for e in case.evidence],
        })
    path = Path(__file__).resolve().parents[2] / "frontend/app/samples.json"
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf8")


if __name__ == "__main__":
    asyncio.run(export())
