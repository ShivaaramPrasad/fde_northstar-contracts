"""Contract service: dashboard counts, due/overdue list, contract detail and document streaming."""
import hashlib

from psycopg import Connection

from app import repository as repo
from app.config import settings
from app.errors import ApiError, not_found


def dashboard_summary(conn: Connection, user: dict, window_days: int) -> dict:
    counts = repo.dashboard_counts(conn, user['id'], window_days)
    return {'as_of': repo.today(conn), 'window_days': window_days, **counts}


def _list_item(row: dict) -> dict:
    return {k: row[k] for k in ('id', 'contract_code', 'title', 'supplier_name', 'owner_name', 'notice_deadline',
                                'expiry_date', 'alert', 'open_renewal_status')}


def list_contracts(conn: Connection, user: dict, due_within: int | None, include_overdue: bool,
                   search: str | None, page: int, size: int) -> dict:
    rows = repo.list_contracts(conn, user['id'], due_within, include_overdue, search, size, (page - 1) * size)
    return {'as_of': repo.today(conn), 'window_days': due_within, 'total': rows[0]['total'] if rows else 0,
            'page': page, 'size': size, 'items': [_list_item(r) for r in rows]}


def contract_detail(conn: Connection, user: dict, contract_id: int) -> dict:
    c = repo.get_contract(conn, user['id'], contract_id)
    if not c:
        raise not_found('contract')
    versions = repo.list_versions(conn, contract_id)
    approved = next((v for v in versions if v['id'] == c['approved_version_id']), None)
    open_req = repo.find_open_request(conn, contract_id)
    return {
        'id': c['id'], 'contract_code': c['contract_code'], 'title': c['title'], 'category': c['category'],
        'status': c['status'], 'supplier': {'id': c['supplier_id'], 'name': c['supplier_name']},
        'owner': {'id': c['owner_id'], 'name': c['owner_name']},
        'effective_date': c['effective_date'], 'expiry_date': c['expiry_date'],
        'notice_deadline': c['notice_deadline'], 'alert': c['alert'],
        'approved_version': approved,
        'versions': [{'id': v['id'], 'version_no': v['version_no'], 'status': v['status']} for v in versions],
        'open_renewal': open_req,
    }


def document_content(conn: Connection, user: dict, version_id: int) -> tuple[bytes, str]:
    v = repo.get_version_scoped(conn, user['id'], version_id)
    if not v:
        raise not_found('document')      # same answer whether missing or out of scope
    path = (settings.storage_dir / v['file_key']).resolve()
    if settings.storage_dir.resolve() not in path.parents or not path.is_file():
        raise ApiError(500, 'DOCUMENT_MISSING', 'The stored file for this version is missing.')
    data = path.read_bytes()
    if v['sha256'] and hashlib.sha256(data).hexdigest() != v['sha256'].strip():
        raise ApiError(500, 'DOCUMENT_INTEGRITY_FAILED', 'The stored file does not match its recorded checksum.')
    return data, v['file_name']
