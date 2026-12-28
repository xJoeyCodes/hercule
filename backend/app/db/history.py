from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import JSON, Column, String, Table, insert, select, update
from sqlalchemy.engine import Engine

from app.db.database import Base
from app.schemas.investigation import InvestigationEvent, InvestigationState

runs = Table(
    "investigations", Base.metadata,
    Column("id", String, primary_key=True),
    Column("query", String, nullable=False),
    Column("status", String, nullable=False),
    Column("created_at", String, nullable=False),
    Column("finished_at", String),
    Column("snapshot", JSON, nullable=False),
)

TERMINAL = {"completed", "failed", "inconclusive"}


def utc():
    return datetime.now(timezone.utc).isoformat()


class History:
    """One atomic snapshot per investigation. Event positions are stable within each run."""

    def __init__(self, engine: Engine):
        self.engine = engine

    def create(self, case: InvestigationState):
        with self.engine.begin() as db:
            db.execute(insert(runs).values(
                id=str(case.investigation_id), query=case.query, status=case.status,
                created_at=utc(), snapshot=case.model_dump(mode="json"),
            ))

    def save(self, case: InvestigationState, finished=False):
        with self.engine.begin() as db:
            db.execute(update(runs).where(
                runs.c.id == str(case.investigation_id), runs.c.finished_at.is_(None)
            ).values(status=case.status, snapshot=case.model_dump(mode="json"),
                     finished_at=utc() if finished else None))

    def read(self, key: UUID):
        with self.engine.connect() as db:
            row = db.execute(select(runs).where(runs.c.id == str(key))).mappings().first()
        if not row:
            return None
        data = dict(row["snapshot"])
        data.update(created_at=row["created_at"], finished_at=row["finished_at"])
        data["metrics"] = {
            "tool_calls": len(data["tool_history"]),
            "model_calls": data["budget"]["max_model_calls"] - data["remaining_models"],
            "elapsed_seconds": data["budget"]["max_seconds"] - data["remaining_seconds"],
        }
        return data

    def recent(self, limit: int, offset: int):
        columns = runs.c
        query = select(columns.id.label("investigation_id"), columns.query, columns.status,
                       columns.created_at, columns.finished_at).order_by(columns.created_at.desc(), columns.id)
        with self.engine.connect() as db:
            return [dict(row) for row in db.execute(query.limit(limit).offset(offset)).mappings()]

    def recover(self):
        with self.engine.connect() as db:
            snapshots = db.scalars(select(runs.c.snapshot).where(runs.c.finished_at.is_(None))).all()
        for snapshot in snapshots:
            self.fail(InvestigationState.model_validate(snapshot), "Local worker stopped before completion.")

    def fail(self, case: InvestigationState, reason: str):
        case.status = "failed"
        case.events.append(InvestigationEvent(
            investigation_id=case.investigation_id, status="failed", kind="investigation_error", message=reason,
        ))
        self.save(case, finished=True)
