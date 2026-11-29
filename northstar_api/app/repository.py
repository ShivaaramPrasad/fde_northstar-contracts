"""Repository layer: the only module that runs SQL. Every contract-related read is scoped through contract_access."""
from psycopg import Connection

OPEN_STATUSES = ('DRAFT', 'IN_REVIEW', 'PENDING_DECISION', 'RETURNED')

# ------------------------------------------------------------------ users and scope

def get_user(conn: Connection, user_id: int) -> dict | None:
    return conn.execute('SELECT id, email, full_name, role, is_active FROM users WHERE id = %s', (user_id,)).fetchone()


def get_user_by_email(conn: Connection, email: str) -> dict | None:
    return conn.execute('SELECT * FROM users WHERE lower(email) = lower(%s)', (email,)).fetchone()


def has_access(conn: Connection, user_id: int, contract_id: int) -> bool:
    return conn.execute('SELECT 1 FROM contract_access WHERE user_id = %s AND contract_id = %s',
                        (user_id, contract_id)).fetchone() is not None


def today(conn: Connection):
    return conn.execute('SELECT CURRENT_DATE AS d').fetchone()['d']


# ------------------------------------------------------------------ dashboard and contracts

def dashboard_counts(conn: Connection, user_id: int, window_days: int) -> dict:
    return conn.execute('''
        SELECT
          count(*) FILTER (WHERE c.status = 'ACTIVE' AND c.notice_deadline BETWEEN CURRENT_DATE AND CURRENT_DATE + %(w)s)
              AS due_within_window,
          count(*) FILTER (WHERE c.status = 'ACTIVE' AND c.notice_deadline < CURRENT_DATE AND c.expiry_date >= CURRENT_DATE)
              AS overdue_notice,
          (SELECT count(*) FROM renewal_requests r JOIN contract_access a2 ON a2.contract_id = r.contract_id
            WHERE a2.user_id = %(u)s AND r.status IN ('IN_REVIEW', 'PENDING_DECISION')) AS awaiting_decision
        FROM contracts c JOIN contract_access a ON a.contract_id = c.id AND a.user_id = %(u)s
    ''', {'u': user_id, 'w': window_days}).fetchone()


_CONTRACT_COLUMNS = '''
    c.id, c.contract_code, c.title, c.category, c.status, c.effective_date, c.expiry_date, c.notice_deadline,
    c.approved_version_id, c.supplier_id, s.name AS supplier_name, c.owner_id, u.full_name AS owner_name,
    CASE WHEN c.notice_deadline < CURRENT_DATE THEN 'OVERDUE'
         WHEN c.notice_deadline <= CURRENT_DATE + %(w)s THEN 'DUE' END AS alert,
    (SELECT r.status FROM renewal_requests r
      WHERE r.contract_id = c.id AND r.status = ANY(%(open)s) LIMIT 1) AS open_renewal_status
'''


def list_contracts(conn: Connection, user_id: int, due_within: int | None, include_overdue: bool,
                   search: str | None, limit: int, offset: int) -> list[dict]:
    where, params = ['TRUE'], {'u': user_id, 'w': due_within or 30, 'open': list(OPEN_STATUSES),
                               'limit': limit, 'offset': offset}
    if due_within is not None:
        where.append("c.status = 'ACTIVE' AND c.notice_deadline <= CURRENT_DATE + %(w)s")
        where.append('(c.notice_deadline >= CURRENT_DATE OR c.expiry_date >= CURRENT_DATE)' if include_overdue
                     else 'c.notice_deadline >= CURRENT_DATE')
    if search:
        where.append('(c.contract_code ILIKE %(q)s OR c.title ILIKE %(q)s OR s.name ILIKE %(q)s)')
        params['q'] = f'%{search}%'
    return conn.execute(f'''
        SELECT {_CONTRACT_COLUMNS}, count(*) OVER () AS total
        FROM contracts c
        JOIN contract_access a ON a.contract_id = c.id AND a.user_id = %(u)s
        JOIN suppliers s ON s.id = c.supplier_id
        JOIN users u ON u.id = c.owner_id
        WHERE {' AND '.join(where)}
        ORDER BY c.notice_deadline, c.id
        LIMIT %(limit)s OFFSET %(offset)s
    ''', params).fetchall()


def get_contract(conn: Connection, user_id: int, contract_id: int, for_update: bool = False) -> dict | None:
    """Scoped: returns None when the contract does not exist OR the user has no access."""
    lock = 'FOR UPDATE OF c' if for_update else ''
    return conn.execute(f'''
        SELECT {_CONTRACT_COLUMNS}
        FROM contracts c
        JOIN contract_access a ON a.contract_id = c.id AND a.user_id = %(u)s
        JOIN suppliers s ON s.id = c.supplier_id
        JOIN users u ON u.id = c.owner_id
        WHERE c.id = %(id)s {lock}
    ''', {'u': user_id, 'id': contract_id, 'w': 30, 'open': list(OPEN_STATUSES)}).fetchone()


def list_versions(conn: Connection, contract_id: int) -> list[dict]:
    return conn.execute('''SELECT id, version_no, file_name, status, uploaded_at FROM contract_versions
                           WHERE contract_id = %s ORDER BY version_no DESC''', (contract_id,)).fetchall()


def get_version_scoped(conn: Connection, user_id: int, version_id: int) -> dict | None:
    return conn.execute('''
        SELECT v.* FROM contract_versions v
        JOIN contract_access a ON a.contract_id = v.contract_id AND a.user_id = %s
        WHERE v.id = %s''', (user_id, version_id)).fetchone()


def find_open_request(conn: Connection, contract_id: int, cycle_key: str | None = None) -> dict | None:
    sql = 'SELECT id, request_code, status FROM renewal_requests WHERE contract_id = %s AND status = ANY(%s)'
    params: list = [contract_id, list(OPEN_STATUSES)]
    if cycle_key is not None:
        sql += ' AND cycle_key = %s'
        params.append(cycle_key)
    return conn.execute(sql + ' ORDER BY id LIMIT 1', params).fetchone()


# ------------------------------------------------------------------ renewal requests and revisions

_REQUEST_SELECT = '''
    SELECT r.*, c.contract_code, c.approved_version_id, s.name AS supplier_name, u.full_name AS created_by_name
    FROM renewal_requests r
    JOIN contracts c ON c.id = r.contract_id
    JOIN contract_access a ON a.contract_id = r.contract_id AND a.user_id = %(u)s
    JOIN suppliers s ON s.id = c.supplier_id
    JOIN users u ON u.id = r.created_by
'''


def list_requests(conn: Connection, user_id: int, status: str | None, contract_id: int | None) -> list[dict]:
    where, params = ['TRUE'], {'u': user_id}
    if status:
        where.append('r.status = %(status)s')
        params['status'] = status
    if contract_id:
        where.append('r.contract_id = %(cid)s')
        params['cid'] = contract_id
    return conn.execute(_REQUEST_SELECT + f' WHERE {" AND ".join(where)} ORDER BY r.updated_at DESC, r.id DESC',
                        params).fetchall()


def get_request(conn: Connection, user_id: int, request_id: int, for_update: bool = False) -> dict | None:
    """Scoped: None when missing or outside the user's contract_access."""
    lock = ' FOR UPDATE OF r' if for_update else ''
    return conn.execute(_REQUEST_SELECT + ' WHERE r.id = %(id)s' + lock, {'u': user_id, 'id': request_id}).fetchone()


def insert_request(conn: Connection, contract_id: int, created_by: int, cycle_key: str) -> dict:
    row = conn.execute('''INSERT INTO renewal_requests (contract_id, created_by, cycle_key, status)
                          VALUES (%s, %s, %s, 'DRAFT') RETURNING id''', (contract_id, created_by, cycle_key)).fetchone()
    return conn.execute("UPDATE renewal_requests SET request_code = 'REN-' || lpad(id::text, 3, '0') "
                        'WHERE id = %s RETURNING *', (row['id'],)).fetchone()


_PROPOSAL = ('proposed_start', 'proposed_end', 'proposed_value', 'currency', 'reason')


def insert_revision(conn: Connection, request_id: int, revision_no: int, contract_version_id: int, proposal: dict) -> dict:
    return conn.execute('''
        INSERT INTO renewal_revisions (request_id, revision_no, contract_version_id,
                                       proposed_start, proposed_end, proposed_value, currency, reason)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING *''',
        (request_id, revision_no, contract_version_id, *[proposal.get(k) for k in _PROPOSAL])).fetchone()


def update_revision(conn: Connection, revision_id: int, proposal: dict) -> dict:
    return conn.execute('''
        UPDATE renewal_revisions SET proposed_start = %s, proposed_end = %s, proposed_value = %s, currency = %s, reason = %s
        WHERE id = %s RETURNING *''', (*[proposal.get(k) for k in _PROPOSAL], revision_id)).fetchone()


def get_revision(conn: Connection, request_id: int, revision_no: int) -> dict | None:
    return conn.execute('''
        SELECT rv.*, v.version_no AS contract_version_no FROM renewal_revisions rv
        JOIN contract_versions v ON v.id = rv.contract_version_id
        WHERE rv.request_id = %s AND rv.revision_no = %s''', (request_id, revision_no)).fetchone()


def mark_revision_submitted(conn: Connection, revision_id: int, user_id: int) -> None:
    conn.execute('UPDATE renewal_revisions SET submitted_at = now(), submitted_by = %s WHERE id = %s',
                 (user_id, revision_id))


def set_request_state(conn: Connection, request_id: int, status: str, bump_version: bool = True,
                      current_revision: int | None = None) -> dict:
    return conn.execute('''
        UPDATE renewal_requests
           SET status = %s,
               row_version = row_version + %s,
               current_revision = COALESCE(%s, current_revision),
               updated_at = now()
         WHERE id = %s RETURNING *''', (status, 1 if bump_version else 0, current_revision, request_id)).fetchone()


def delete_draft(conn: Connection, request_id: int) -> None:
    conn.execute('DELETE FROM renewal_revisions WHERE request_id = %s', (request_id,))
    conn.execute('DELETE FROM renewal_requests WHERE id = %s', (request_id,))


# ------------------------------------------------------------------ review tasks

def find_reviewer(conn: Connection, role: str, contract_id: int, exclude_user_id: int) -> dict | None:
    """First active user with the role who can see the contract and is not the requester."""
    return conn.execute('''
        SELECT u.id, u.full_name FROM users u
        JOIN contract_access a ON a.user_id = u.id AND a.contract_id = %s
        WHERE u.role = %s AND u.is_active AND u.id <> %s
        ORDER BY u.id LIMIT 1''', (contract_id, role, exclude_user_id)).fetchone()


def insert_task(conn: Connection, revision_id: int, stage: str, assignee_id: int) -> dict:
    return conn.execute('''INSERT INTO review_tasks (revision_id, stage, assignee_id)
                           VALUES (%s, %s, %s) RETURNING *''', (revision_id, stage, assignee_id)).fetchone()


_TASK_SELECT = '''
    SELECT t.*, u.full_name AS assignee_name, rv.revision_no, rv.request_id,
           rv.proposed_start, rv.proposed_end, rv.proposed_value, rv.currency,
           r.request_code, r.status AS request_status, r.row_version, r.contract_id, r.current_revision,
           c.contract_code, s.name AS supplier_name, v.version_no AS contract_version
    FROM review_tasks t
    JOIN users u ON u.id = t.assignee_id
    JOIN renewal_revisions rv ON rv.id = t.revision_id
    JOIN renewal_requests r ON r.id = rv.request_id
    JOIN contracts c ON c.id = r.contract_id
    JOIN suppliers s ON s.id = c.supplier_id
    JOIN contract_versions v ON v.id = rv.contract_version_id
'''


def tasks_for_revision(conn: Connection, revision_id: int) -> list[dict]:
    return conn.execute(_TASK_SELECT + ' WHERE t.revision_id = %s ORDER BY t.id', (revision_id,)).fetchall()


def get_task(conn: Connection, task_id: int) -> dict | None:
    return conn.execute(_TASK_SELECT + ' WHERE t.id = %s', (task_id,)).fetchone()


def get_task_by_idempotency_key(conn: Connection, key: str) -> dict | None:
    return conn.execute('SELECT id FROM review_tasks WHERE idempotency_key = %s', (key,)).fetchone()


def my_tasks(conn: Connection, user_id: int, status: str | None) -> list[dict]:
    sql = _TASK_SELECT + ''' JOIN contract_access a ON a.contract_id = r.contract_id AND a.user_id = t.assignee_id
                             WHERE t.assignee_id = %s'''
    params: list = [user_id]
    if status:
        sql += ' AND t.status = %s'
        params.append(status)
    return conn.execute(sql + ' ORDER BY t.created_at, t.id', params).fetchall()


def decide_task(conn: Connection, task_id: int, status: str, remarks: str | None, idempotency_key: str) -> None:
    conn.execute('''UPDATE review_tasks SET status = %s, decision_reason = %s, decided_at = now(), idempotency_key = %s
                    WHERE id = %s''', (status, remarks, idempotency_key, task_id))


def cancel_pending_tasks(conn: Connection, revision_id: int) -> None:
    conn.execute("UPDATE review_tasks SET status = 'CANCELLED', decided_at = now() "
                 "WHERE revision_id = %s AND status = 'PENDING'", (revision_id,))


# ------------------------------------------------------------------ audit

def insert_audit(conn: Connection, actor_id: int, action: str, contract_id: int | None, request_id: int | None = None,
                 revision_id: int | None = None, old_status: str | None = None, new_status: str | None = None,
                 remarks: str | None = None, correlation_id: str | None = None) -> None:
    conn.execute('''
        INSERT INTO audit_events (actor_id, contract_id, request_id, revision_id, action,
                                  old_status, new_status, remarks, correlation_id)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)''',
        (actor_id, contract_id, request_id, revision_id, action, old_status, new_status, remarks, correlation_id))


def request_history(conn: Connection, request_id: int) -> list[dict]:
    return conn.execute('''
        SELECT e.created_at AS at, u.full_name AS actor, e.action, rv.revision_no,
               e.old_status, e.new_status, e.remarks, e.correlation_id
        FROM audit_events e
        JOIN users u ON u.id = e.actor_id
        LEFT JOIN renewal_revisions rv ON rv.id = e.revision_id
        WHERE e.request_id = %s ORDER BY e.created_at, e.id''', (request_id,)).fetchall()
