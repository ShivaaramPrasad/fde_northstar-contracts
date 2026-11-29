"""Settings, read from NORTHSTAR_* environment variables (or backend/.env) so nothing secret lives in the repo."""

import os
from typing import Annotated

from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="NORTHSTAR_", env_file=".env", extra="ignore")

    # "local" and "staging" expose /docs and /openapi.json; any other value (for example "production") hides them.
    environment: str = "local"
    database_url: str = "postgresql+pg8000://northstar:northstar@localhost:5440/northstar"
    # Replace in any shared environment. The default only makes a local demo start.
    jwt_secret: str = "dev-only-secret-change-me-dev-only-secret-change-me"
    jwt_minutes: int = 30
    seed_password: str = "Northstar#2026"
    cors_origins: Annotated[list[str], NoDecode] = ["http://localhost:5190", "http://127.0.0.1:5190"]
    # Pin "today" (ISO date) for repeatable demos and tests. Empty = the real date in the business timezone.
    today: str = ""
    # Private document storage: opaque file keys, never a public path.
    storage_dir: str = os.path.join(os.path.dirname(os.path.dirname(__file__)), "storage")
    max_upload_mb: int = 10
    # SMTP (local Mailpit by default). Credentials only through the environment.
    smtp_host: str = "localhost"
    smtp_port: int = 1025
    smtp_user: str = ""
    smtp_password: str = ""
    mail_from: str = "northstar@northstar.example"
    # Normally the notification worker is its own process (python -m app.worker). Set true to run it inside the API for a quick demo.
    embed_worker: bool = False
    # Leave a few requests in flight in the demo data (off in tests, which build their own).
    seed_workflow: bool = True
    # Alert window used for the dashboard "due renewals" count.
    notice_window_days: int = 30
    retry_backoff_minutes: tuple[int, ...] = (1, 5, 30)  # max 3 retries after the first attempt

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_origins(cls, v):
        return [o.strip() for o in v.split(",") if o.strip()] if isinstance(v, str) else v


settings = Settings()
