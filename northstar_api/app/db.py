"""Database connection. One connection per request; services open explicit transactions for writes."""
from collections.abc import Iterator

import psycopg
from psycopg.rows import dict_row

from app.config import settings


def connect() -> psycopg.Connection:
    return psycopg.connect(settings.database_url, autocommit=True, row_factory=dict_row,
                           options=f'-c search_path={settings.db_schema}')


def get_db() -> Iterator[psycopg.Connection]:
    conn = connect()
    try:
        yield conn
    finally:
        conn.close()
