import asyncio
import json
import re
from collections.abc import Callable
from typing import TypedDict
from uuid import UUID, uuid4
import httpx

from langgraph.graph import END, START, StateGraph

from app.core.config import settings
from app.providers.gemini import Decision, Gemini, Provider
from app.schemas.investigation import (
    Evidence, ExecutionBudget, Hypothesis, InvestigationEvent, InvestigationReport,
    InvestigationState, ToolResult,
)
from app.tools.registry import execute_tool, list_tools


class Workflow(TypedDict):
    case: InvestigationState
    decision: Decision | None
    issues: list[str]


def conflicts(case: InvestigationState) -> list[str]:
    rows = {item.record_id: json.loads(item.observation) for item in case.evidence}
    warnings = []
    for row in rows.values():
        if row["source"] == "orders":
            payment = rows.get(row["payment_id"])
            if payment and payment["status"] == "captured" and row["status"] == "awaiting_payment":
                warnings.append(f"{row['id']} awaits payment despite capture in {payment['id']}.")
        if row["source"] == "inventory" and row["storefront_available"] > row["on_hand"]:
            warnings.append(f"{row['id']} storefront availability exceeds warehouse stock.")
    return warnings


def check_support(case: InvestigationState, draft: Decision) -> list[str]:
    by_id = {e.id: e for e in case.evidence}
    if not set(draft.citations) <= by_id.keys():
        return ["Replace unknown citations with retrieved evidence IDs."]
    cited = [json.loads(by_id[key].observation) for key in draft.citations]
    orders = [r for r in cited if r["source"] == "orders"]
    if not orders:
        return ["Retrieve and cite the relevant order."]
    order = orders[0]
    requested = set(re.findall(r"\bORD-[0-9]{4}\b", case.query.upper()))
    if requested and order["id"] not in requested:
        return ["Cite the requested order."]
    links = {order["id"], order["payment_id"], order["sku"], order["shipment_id"]}
    for row in cited:
        if row.get("order_id", order["id"]) != order["id"]:
            return ["Resolve unrelated order citations."]
        if row["source"] == "payments" and row.get("payment_id") == order["payment_id"]:
            links.add(row["id"])
    if any(r["source"] not in ("logs", "support") and r["id"] not in links for r in cited):
        return ["Check transaction, shipment and SKU links."]
    if not any(r["source"] == "logs" and r["service"] != "notifications" for r in cited):
        return ["Seek operational events explaining the failure."]
    if not any(r["source"] in ("payments", "inventory", "shipping") for r in cited):
        return ["Corroborate events with transaction, inventory or shipping records."]
    if any(h.claim == draft.cause and h.status == "contradicted" for h in case.hypotheses):
        return ["Reconcile the proposed cause with its contradictory evidence."]
    for row in cited:
        if row["source"] == "payments" and row.get("payment_id") and row["payment_id"] != order["payment_id"]:
            return ["Check the refund's original payment."]
        if row["source"] == "logs" and row["payment_id"] != order["payment_id"]:
            return ["Verify event and payment correlation."]
    if not draft.cause:
        return ["Identify a supported cause or mark the investigation inconclusive."]
    return []


async def investigate(query: str, provider: Provider | None = None,
                      budget: ExecutionBudget | None = None,
                      emit: Callable[[InvestigationEvent], None] | None = None,
                      investigation_id: UUID | None = None,
                      checkpoint: Callable[[InvestigationState], None] | None = None) -> InvestigationState:
    limits = budget or ExecutionBudget(
        max_tool_calls=settings.max_tool_calls, max_model_calls=settings.max_model_calls,
        max_seconds=settings.max_seconds,
    )
    case = InvestigationState(investigation_id=investigation_id or uuid4(), query=query, budget=limits, remaining_tools=limits.max_tool_calls,
                              remaining_models=limits.max_model_calls, remaining_seconds=limits.max_seconds)
    loop = asyncio.get_running_loop()
    deadline = loop.time() + limits.max_seconds
    seen = set()
    model = provider

    def event(kind, message):
        entry = InvestigationEvent(kind=kind, message=message, status=case.status,
                                   investigation_id=case.investigation_id)
        case.events.append(entry)
        if checkpoint and case.status in ("investigating", "verifying"):
            case.remaining_seconds = max(0, deadline - loop.time())
            checkpoint(case)
        if emit:
            emit(entry)

    def initialize(state):
        case.status = "investigating"
        case.objective = case.query
        case.identifiers.update(re.findall(r"\b(?:ORD|PAY|SHP|REF)-[0-9]{4}\b", case.query.upper()))
        event("investigation_started", "Investigation started.")
        return {"case": case}

    async def ask(mode, state):
        nonlocal model
        case.remaining_models -= 1
        case.remaining_seconds = max(0, deadline - loop.time())
        context = {
            "mode": mode, "query": case.query, "identifiers": sorted(case.identifiers),
            "tools": [t.model_dump() for t in list_tools()],
            "records": [json.loads(e.observation) for e in case.evidence],
            "question_gaps": [t.name for t in case.tool_history if not t.error and not t.output["records"]],
            "history": [t.model_dump(mode="json", exclude={"output"}) for t in case.tool_history],
            "hypotheses": [h.model_dump(mode="json") for h in case.hypotheses],
            "questions": case.unresolved_questions, "checks": state["issues"],
            "conflicts": conflicts(case), "remaining_tools": case.remaining_tools,
            "remaining_models": case.remaining_models,
        }
        if mode == "review":
            context["draft"] = state["decision"].model_dump(mode="json")
        if model is None:
            model = Gemini(settings.gemini_model, settings.gemini_api_key)
        for attempt in range(4):
            try:
                result = Decision.model_validate(await model.decide(context))
                break
            except (httpx.HTTPStatusError, httpx.TransportError) as exc:
                if isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code not in (500, 502, 503, 504):
                    raise
                delay = 2 ** attempt
                if attempt == 3 or not case.remaining_models or loop.time() + delay >= deadline:
                    raise
                event("provider_retry", f"Provider temporarily unavailable. Retrying in {delay}s.")
                await asyncio.sleep(delay)
                case.remaining_models -= 1
                context["remaining_models"] = case.remaining_models
        if settings.gemini_api_key:
            secret = settings.gemini_api_key.get_secret_value()
            if secret and secret in result.model_dump_json():
                raise ValueError("Sensitive output blocked")
        return result

    def update_hypotheses(items):
        known = {e.id for e in case.evidence}
        current = {h.claim: h for h in case.hypotheses}
        for item in items:
            if not set(item.evidence_ids) <= known:
                continue
            if item.status in ("supported", "contradicted") and not item.evidence_ids:
                continue
            if current.get(item.claim) != item:
                current[item.claim] = item
                event("hypothesis_updated", f"Hypothesis {item.status} with {len(item.evidence_ids)} references.")
        case.hypotheses = list(current.values())

    async def investigator(state):
        case.status = "investigating"
        decision = await ask("investigate", state)
        if decision.action not in ("lookup", "finish", "inconclusive"):
            raise ValueError("Unexpected investigator action")
        update_hypotheses(decision.hypotheses)
        case.unresolved_questions = decision.questions
        if decision.action == "lookup":
            registered = {t.name for t in list_tools()}
            name = decision.tool if decision.tool in registered else "unknown tool"
            event("tool_selected", f"Requested {name}.")
        return {"decision": decision, "issues": [], "case": case}

    def execute(state):
        decision = state["decision"]
        name = decision.tool or "invalid"
        args = decision.arguments or {}
        case.remaining_tools -= 1
        signature = (name, tuple(sorted((key, value.strip()) for key, value in args.items())))
        if signature in seen:
            result = ToolResult(name=name, arguments=args, error="Duplicate lookup blocked")
        else:
            seen.add(signature)
            result = execute_tool(name, args)
        case.tool_history.append(result)
        event("tool_executed", f"{name}: " + ("request rejected" if result.error else
              f"{len(result.output['records'])} records returned."))
        return {"case": case}

    def collect(state):
        result = case.tool_history[-1]
        known = {e.id for e in case.evidence}
        for row in (result.output or {}).get("records", []):
            key = UUID(row["evidence_id"])
            if key in known:
                continue
            known.add(key)
            case.evidence.append(Evidence(
                id=key, source=row["source"], record_id=row["id"], tool=result.name,
                timestamp=row["timestamp"], call_id=result.call_id, observation=json.dumps(row, sort_keys=True),
            ))
            case.identifiers.update(value for field, value in row.items()
                                    if value and (field.endswith("_id") or field in ("sku", "id"))
                                    and field != "evidence_id")
            event("evidence_collected", f"{row['source']} {row['id']} retrieved.")
        return {"case": case}

    async def verify(state):
        case.status = "verifying"
        event("verification_started", "Checking record links, competing explanations and citations.")
        draft = state["decision"]
        if draft.action == "inconclusive":
            return {"issues": ["No records found. Try a linked identifier or clarify the query."], "case": case}
        issues = check_support(case, draft)
        if not issues:
            review = await ask("review", state)
            if review.action == "approve":
                update_hypotheses(review.hypotheses)
                case.status = "completed"
            elif review.action == "revise":
                issues = review.questions or ["Seek stronger corroboration."]
            else:
                raise ValueError("Unexpected review action")
        if issues:
            event("verification_revision", "Additional evidence or corrected references required.")
        case.unresolved_questions.extend(issues)
        return {"issues": issues, "case": case}

    def report(state):
        draft = state["decision"]
        complete = case.status == "completed"
        cause = None
        if complete:
            cause = Hypothesis(claim=draft.cause, status="supported", evidence_ids=draft.citations)
            update_hypotheses([cause])
        elif case.status != "failed":
            case.status = "inconclusive"
            event("investigation_inconclusive", "Evidence did not establish a verified cause.")
        limitations = list(state["issues"])
        if not complete and not limitations:
            limitations.append("Insufficient verified evidence.")
        for result in case.tool_history:
            if not result.error and not result.output["records"]:
                limitations.append(f"{result.name} returned no matching records.")
        if not case.remaining_models or not case.remaining_tools:
            limitations.append("Execution budget reached.")
        summary = f"Likely cause: {cause.claim}" if cause else "No verified cause established."
        if conflicts(case):
            summary += " " + " ".join(conflicts(case))
        case.final_report = InvestigationReport(
            summary=summary, outcome=case.status, root_cause=cause,
            findings=list(case.evidence), evidence_ids=[e.id for e in case.evidence],
            rejected=[h for h in case.hypotheses if h.status == "contradicted"] if complete else [],
            questions=case.unresolved_questions, limitations=limitations,
            actions=draft.actions if complete else ["Obtain missing records and request manual review."],
        )
        event("report_completed", f"Report ready with {len(case.evidence)} records.")
        return {"case": case}

    def next_step(state):
        case.remaining_seconds = max(0, deadline - loop.time())
        if not case.remaining_models or not case.remaining_seconds:
            return "report"
        if state["issues"] and not case.remaining_tools:
            return "report"
        return "investigator"

    def route(state):
        action = state["decision"].action
        if action == "lookup" and case.remaining_tools:
            return "execute"
        if action == "finish" and case.remaining_models:
            return "verify"
        if action == "inconclusive" and case.remaining_tools and case.remaining_models and (
            not case.tool_history or case.tool_history[-1].error
        ):
            return "verify"
        return "report"

    graph = StateGraph(Workflow)
    for node in (initialize, investigator, execute, collect, verify, report):
        graph.add_node(node.__name__, node)
    graph.add_edge(START, "initialize")
    graph.add_edge("initialize", "investigator")
    graph.add_conditional_edges("investigator", route)
    graph.add_edge("execute", "collect")
    graph.add_conditional_edges("collect", next_step)
    graph.add_conditional_edges("verify", lambda state: "report" if case.status == "completed" else next_step(state))
    graph.add_edge("report", END)
    initial = {"case": case, "decision": None, "issues": []}
    try:
        async with asyncio.timeout_at(deadline):
            await graph.compile().ainvoke(initial, {"recursion_limit": 5 * limits.max_model_calls + 5})
    except Exception as exc:
        case.status = "failed"
        reason = "Investigation execution failed. Check provider configuration and response."
        if isinstance(exc, (TimeoutError, httpx.TimeoutException)):
            reason = "Investigation timed out."
        elif isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code == 429:
            reason = "Provider rate limit reached. Retry later."
        event("investigation_error", reason)
        report({**initial, "issues": [reason]})
    case.remaining_seconds = max(0, deadline - loop.time())
    return case
