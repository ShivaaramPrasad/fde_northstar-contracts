"""Create the database (if missing), (re)build the northstar schema, load seed data and write the seeded PDFs.

Usage (from northstar_api/):
    python -m scripts.init_db

WARNING: drops and recreates the `northstar` schema, so all Northstar data is reset.
Other schemas in the same database are not touched.
"""
import hashlib
from pathlib import Path

import psycopg
from psycopg import sql

from app.config import API_DIR, settings

DB_DIR = API_DIR / 'db'


def ensure_database() -> None:
    with psycopg.connect(settings.server_url, autocommit=True) as conn:
        exists = conn.execute('SELECT 1 FROM pg_database WHERE datname = %s', (settings.database_name,)).fetchone()
        if not exists:
            conn.execute(sql.SQL('CREATE DATABASE {}').format(sql.Identifier(settings.database_name)))
            print(f'created database {settings.database_name}')


def _pdf_bytes(lines: list[str]) -> bytes:
    """A minimal, valid one-page PDF showing the given lines of text."""
    def esc(s: str) -> str:
        return s.replace('\\', '\\\\').replace('(', '\\(').replace(')', '\\)')

    text = 'BT /F1 14 Tf 72 760 Td 18 TL ' + ' '.join(f'({esc(l)}) Tj T*' for l in lines) + ' ET'
    objects = [
        b'<< /Type /Catalog /Pages 2 0 R >>',
        b'<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
        b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R '
        b'/Resources << /Font << /F1 5 0 R >> >> >>',
        b'<< /Length %d >>\nstream\n' % len(text) + text.encode('latin-1') + b'\nendstream',
        b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>',
    ]
    out = bytearray(b'%PDF-1.4\n')
    offsets = []
    for i, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += b'%d 0 obj\n' % i + body + b'\nendobj\n'
    xref = len(out)
    out += b'xref\n0 %d\n0000000000 65535 f \n' % (len(objects) + 1)
    out += b''.join(b'%010d 00000 n \n' % o for o in offsets)
    out += b'trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n' % (len(objects) + 1, xref)
    return bytes(out)


def write_documents(conn: psycopg.Connection) -> int:
    rows = conn.execute(
        'SELECT v.id, v.file_key, v.file_name, v.version_no, v.status, c.contract_code, c.title, s.name '
        'FROM contract_versions v JOIN contracts c ON c.id = v.contract_id JOIN suppliers s ON s.id = c.supplier_id'
    ).fetchall()
    for vid, file_key, file_name, version_no, status, code, title, supplier in rows:
        path = settings.storage_dir / file_key
        path.parent.mkdir(parents=True, exist_ok=True)
        data = _pdf_bytes([f'Northstar - {code}: {title}', f'Supplier: {supplier}',
                           f'Version {version_no} ({status})', f'File: {file_name}',
                           'SYNTHETIC DEMO DOCUMENT - NOT A REAL CONTRACT'])
        path.write_bytes(data)
        conn.execute('UPDATE contract_versions SET sha256 = %s WHERE id = %s', (hashlib.sha256(data).hexdigest(), vid))
    return len(rows)


def reset() -> None:
    ensure_database()
    with psycopg.connect(settings.database_url) as conn:      # one transaction: all or nothing
        conn.execute((DB_DIR / 'schema.sql').read_text(encoding='utf-8'))
        conn.execute((DB_DIR / 'seed.sql').read_text(encoding='utf-8'))
        conn.execute('SET search_path TO northstar')
        count = write_documents(conn)
    print(f'northstar schema rebuilt in {settings.database_name}; {count} documents in {settings.storage_dir}')


if __name__ == '__main__':
    reset()
