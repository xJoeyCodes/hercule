from sqlalchemy import create_engine

from app.db.database import initialize_database
from app.db.history import History
from app.schemas.investigation import InvestigationState, ExecutionBudget


def test_restart(tmp_path):
    url = f"sqlite:///{tmp_path / 'history.db'}"
    engine = create_engine(url)
    initialize_database(engine)
    history = History(engine)
    case = InvestigationState(query="test", budget=ExecutionBudget(max_tool_calls=1, max_seconds=5))
    history.create(case)
    engine.dispose()
    reopened = History(create_engine(url))
    reopened.recover()
    reopened.recover()
    data = reopened.read(case.investigation_id)
    assert data["status"] == "failed" and len(data["events"]) == 1
    assert reopened.recent(1, 0)[0]["query"] == "test"
    reopened.engine.dispose()
