from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from sqlalchemy import create_engine


def test_health(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'health.db'}")
    app = create_app(engine)
    with TestClient(app) as client:
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json() == {"service": "Hercule", "status": "ok"}


    engine.dispose()


def test_settings(tmp_path, monkeypatch):
    path = tmp_path / ".env"
    path.write_text("GEMINI_API_KEY=example-value\nBACKEND_PORT=9000")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setenv("BACKEND_PORT", "8123")
    config = Settings(_env_file=path)
    assert config.backend_port == 8123
    assert config.gemini_api_key.get_secret_value() == "example-value"
    assert "example-value" not in repr(config)
