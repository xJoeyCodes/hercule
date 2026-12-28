from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.db.database import initialize_database


def test_initialize(tmp_path):
    path = tmp_path / "test.db"
    engine = create_engine(f"sqlite:///{path}")
    initialize_database(engine)
    initialize_database(engine)
    assert path.exists()
    with Session(engine) as session:
        assert session.scalar(text("SELECT 1")) == 1
    engine.dispose()
