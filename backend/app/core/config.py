from pathlib import Path

from pydantic import AnyHttpUrl, PositiveInt, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[3] / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )
    gemini_api_key: SecretStr | None = None
    gemini_model: str = ""
    database_url: SecretStr = SecretStr("sqlite:///./hercule.db")
    backend_host: str = "127.0.0.1"
    backend_port: int = 8000
    frontend_url: AnyHttpUrl = AnyHttpUrl("http://localhost:3000")
    max_tool_calls: PositiveInt = 12
    max_model_calls: PositiveInt = 16
    max_seconds: PositiveInt = 120


settings = Settings()
