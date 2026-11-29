"""Settings read from .env (northstar_api/.env first, then the parent folder's .env)."""
import os
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

from dotenv import load_dotenv

API_DIR = Path(__file__).resolve().parent.parent          # <repo>/northstar_api
load_dotenv(API_DIR / '.env')
load_dotenv(API_DIR.parent / '.env')                      # <repo>/.env (does not override values already set)


def _with_database(server_url: str, database: str) -> str:
    parts = urlsplit(server_url)
    return urlunsplit((parts.scheme, parts.netloc, '/' + database, parts.query, parts.fragment))


class Settings:
    def __init__(self) -> None:
        self.server_url = os.getenv('POSTGRES_SERVER_URL') or ''
        if not self.server_url:
            raise RuntimeError('POSTGRES_SERVER_URL is not set. Copy .env.example to .env and fill it in.')
        self.database_name = os.getenv('DATABASE_NAME', 'contract_management')
        self.database_url = _with_database(self.server_url, self.database_name)
        self.db_schema = 'northstar'   # fixed: db/schema.sql creates this schema
        self.jwt_secret = os.getenv('JWT_SECRET', 'dev-only-change-me-northstar-renewal-mvp-secret')
        self.jwt_expires_minutes = int(os.getenv('JWT_EXPIRES_MINUTES', '60'))
        self.storage_dir = Path(os.getenv('NORTHSTAR_STORAGE_DIR', str(API_DIR / 'storage')))


settings = Settings()
