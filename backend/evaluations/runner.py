"""Offline scoring and optional paired Gemini runs. Never import this module from the agent."""
import argparse
import asyncio
import json
import re
from pathlib import Path
from time import perf_counter

from app.agent.engine import investigate
from app.api.investigations import SCENARIOS
from app.core.config import settings
from app.providers.gemini import Gemini, Provider
from app.schemas.investigation import InvestigationState

TRUTH = json.loads(Path(__file__).with_name("scenarios.json").read_text())
BASELINE = """Answer the operational query in one response without tools or external data.
Use finish with a likely cause only when justified, otherwise use inconclusive.
Set tool and arguments to null. Leave citations and hypotheses empty. Use questions
and actions for missing information and next steps. Do not invent any records."""


def score(order_id, outcome, cause, citations, evidence, tool_calls, seconds):
    expected = TRUTH[order_id]
    available = {row.id: row.record_id for row in evidence}
    required = set(expected["events"])
    retrieved = required.intersection(available.values())
    valid = bool(citations) and set(citations) <= available.keys()
    cited = {available[key] for key in citations if key in available}
    insufficient = expected["cause"] is None
    failed = outcome == "failed"
    matches = bool(cause) and all(re.search(pattern, cause.lower()) for pattern in expected["concepts"])
    return {
        "outcome": outcome, "claim": cause,
        "cause_match": None if insufficient or failed else bool(matches and outcome == "completed"),
        "required_retrieval": len(retrieved) / len(required),
        "missing_records": sorted(required - retrieved),
        "citations_valid": valid if citations or cause else None,
        "unsupported_root_claim": bool(cause and (
            insufficient or not valid or expected["decisive"] not in cited or not matches
        )) if not failed else None,
        "insufficient_handled": (outcome == "inconclusive" and not cause) if insufficient and not failed else None,
        "tool_calls": tool_calls, "seconds": seconds,
    }


def evaluate(order_id: str, case: InvestigationState, seconds: float):
    root = case.final_report.root_cause
    return score(order_id, case.status, root.claim if root else None,
                 root.evidence_ids if root else [], case.evidence, len(case.tool_history), seconds)


async def compare(provider: Provider, baseline: Provider, scenarios):
    for scenario in scenarios:
        key, query = scenario["id"], scenario["query"]
        started = perf_counter()
        case = await investigate(query, provider)
        hercule = evaluate(key, case, perf_counter() - started)
        started = perf_counter()
        try:
            async with asyncio.timeout(settings.max_seconds):
                answer = await baseline.decide({"query": query})
            if answer.action not in ("finish", "inconclusive") or answer.tool or answer.arguments:
                raise ValueError("Invalid baseline response")
            outcome = "completed" if answer.action == "finish" else "inconclusive"
            if (outcome == "completed") != bool(answer.cause):
                raise ValueError("Inconsistent baseline answer")
            single = score(key, outcome, answer.cause, answer.citations, [], 0, perf_counter() - started)
        except Exception:
            single = score(key, "failed", None, [], [], 0, perf_counter() - started)
        yield {"id": key, "hercule": hercule, "baseline": single}


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", required=True, help="Send queries to Gemini (billable).")
    parser.add_argument("--order", choices=list(TRUTH))
    args = parser.parse_args()
    if not settings.gemini_model or not settings.gemini_api_key:
        parser.error("Set GEMINI_MODEL and GEMINI_API_KEY in the root .env for live evaluation.")
    agent = Gemini(settings.gemini_model, settings.gemini_api_key)
    single = Gemini(settings.gemini_model, settings.gemini_api_key, instructions=BASELINE)
    scenarios = [s for s in SCENARIOS if not args.order or s["id"] == args.order]
    failed = False
    async for pair in compare(agent, single, scenarios):
        line = json.dumps({"mode": "live", "model": settings.gemini_model, **pair})
        with Path(__file__).with_name("live.jsonl").open("a", encoding="utf8") as log:
            print(line, file=log)
        print(line, flush=True)
        failed |= any(pair[arm]["outcome"] == "failed" for arm in ("hercule", "baseline"))
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    asyncio.run(main())
