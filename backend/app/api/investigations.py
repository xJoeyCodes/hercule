import asyncio
import json
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Header, HTTPException, Query, Request
from fastapi.responses import StreamingResponse

from app.agent.engine import investigate
from app.core.config import settings
from app.db.history import History
from app.schemas.investigation import ExecutionBudget, InvestigationRequest, InvestigationState

router = APIRouter(prefix="/api")

SCENARIOS = [
    {"id": f"ORD-{number}", "query": f"{question} ORD-{number}?"}
    for number, question in enumerate([
        "Why has delivery stalled for", "Why does checkout still request payment for",
        "Why is stock unavailable for", "Why is the refund outstanding for",
        "What happened after carrier handover for",
    ], start=1001)
]


@router.get("/scenarios")
def scenarios():
    return SCENARIOS


async def run_case(history: History, case: InvestigationState):
    try:
        result = await investigate(case.query, investigation_id=case.investigation_id,
                                   budget=case.budget, checkpoint=history.save)
        history.save(result, finished=True)
    except Exception:
        snapshot = history.read(case.investigation_id)
        current = InvestigationState.model_validate({k: snapshot[k] for k in InvestigationState.model_fields})
        history.fail(current, "Local worker failed. Please start a new investigation.")


@router.post("/investigations", status_code=202)
async def start(body: InvestigationRequest, request: Request):
    budget = ExecutionBudget(max_model_calls=settings.max_model_calls, max_tool_calls=settings.max_tool_calls,
                             max_seconds=settings.max_seconds)
    case = InvestigationState(query=body.query, budget=budget, remaining_models=budget.max_model_calls,
                              remaining_tools=budget.max_tool_calls, remaining_seconds=budget.max_seconds)
    history = request.app.state.history
    history.create(case)
    tasks = request.app.state.tasks
    task = asyncio.create_task(run_case(history, case))
    tasks.add(task)
    task.add_done_callback(tasks.discard)
    return {"investigation_id": case.investigation_id, "status": "pending"}


@router.get("/investigations")
def history(request: Request, limit: Annotated[int, Query(ge=1, le=100)] = 25,
            offset: Annotated[int, Query(ge=0, le=2147483647)] = 0):
    return request.app.state.history.recent(limit, offset)


@router.get("/investigations/{key}")
def detail(key: UUID, request: Request):
    snapshot = request.app.state.history.read(key)
    if snapshot is None:
        raise HTTPException(404, "Investigation not found.")
    return snapshot


@router.get("/investigations/{key}/evidence")
def evidence(key: UUID, request: Request):
    return detail(key, request)["evidence"]


@router.get("/investigations/{key}/events")
async def stream(key: UUID, request: Request,
                 after: Annotated[int, Query(ge=0)] = 0,
                 last_event_id: Annotated[int | None, Header(ge=0)] = None):
    initial = detail(key, request)
    cursor = last_event_id if last_event_id is not None else after
    if cursor > len(initial["events"]):
        raise HTTPException(400, "Event cursor exceeds recorded history.")

    async def generate():
        snapshot = initial
        position = cursor
        idle = 0
        while True:
            for item in snapshot["events"][position:]:
                position += 1
                yield f"id: {position}\ndata: {json.dumps(item)}\n\n"
            if snapshot["finished_at"]:
                return
            if await request.is_disconnected():
                return
            await asyncio.sleep(0.25)
            idle += 1
            if idle % 40 == 0:
                yield ": keep-alive\n\n"
            snapshot = request.app.state.history.read(key)

    return StreamingResponse(generate(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@router.get("/evaluations")
def evaluations():
    from pathlib import Path

    path = Path(__file__).resolve().parents[2] / "evaluations/live.jsonl"
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf8").splitlines() if line.strip()]
