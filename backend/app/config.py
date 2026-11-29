"""Settings, read from the environment so nothing secret lives in the repo."""
import os


class Settings:
    database_url: str = os.getenv("NORTHSTAR_DATABASE_URL", "postgresql+pg8000://northstar:northstar@localhost:5440/northstar")
    # Replace in any shared environment. The default only makes a local demo start.
    jwt_secret: str = os.getenv("NORTHSTAR_JWT_SECRET", "dev-only-secret-change-me-dev-only-secret-change-me")
    jwt_minutes: int = int(os.getenv("NORTHSTAR_JWT_MINUTES", "30"))
    seed_password: str = os.getenv("NORTHSTAR_SEED_PASSWORD", "Northstar#2026")
    cors_origins: list[str] = os.getenv("NORTHSTAR_CORS_ORIGINS", "http://localhost:5190,http://127.0.0.1:5190").split(",")
    # Pin "today" (ISO date) for repeatable demos and tests. Empty = the real date in the business timezone.
    today: str = os.getenv("NORTHSTAR_TODAY", "")
    # Private document storage: opaque file keys, never a public path.
    storage_dir: str = os.getenv("NORTHSTAR_STORAGE_DIR", os.path.join(os.path.dirname(os.path.dirname(__file__)), "storage"))
    max_upload_mb: int = int(os.getenv("NORTHSTAR_MAX_UPLOAD_MB", "10"))
    # SMTP (local Mailpit by default). Credentials only through the environment.
    smtp_host: str = os.getenv("NORTHSTAR_SMTP_HOST", "localhost")
    smtp_port: int = int(os.getenv("NORTHSTAR_SMTP_PORT", "1025"))
    smtp_user: str = os.getenv("NORTHSTAR_SMTP_USER", "")
    smtp_password: str = os.getenv("NORTHSTAR_SMTP_PASSWORD", "")
    mail_from: str = os.getenv("NORTHSTAR_MAIL_FROM", "northstar@northstar.example")
    # Normally the notification worker is its own process (python -m app.worker). Set true to run it inside the API for a quick demo.
    embed_worker: bool = os.getenv("NORTHSTAR_EMBED_WORKER", "false").lower() == "true"
    # Leave a few requests in flight in the demo data (off in tests, which build their own).
    seed_workflow: bool = os.getenv("NORTHSTAR_SEED_WORKFLOW", "true").lower() == "true"
    # Alert window used for the dashboard "due renewals" count.
    notice_window_days: int = 30
    retry_backoff_minutes: tuple = (1, 5, 30)  # max 3 retries after the first attempt


settings = Settings()
