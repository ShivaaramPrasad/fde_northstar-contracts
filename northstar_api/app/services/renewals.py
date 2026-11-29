"""Renewal service: drafts, date/reason checks, duplicates, revisions and submit."""
import psycopg
from psycopg import Connection

from app import repository as repo
from app.deps import correlation_id
from app.errors import ApiError, forbidden, not_found, validation_error
from app.models import Proposal, RenewalCreate, RenewalUpdate

EDITABLE = ('DRAFT', 'RETURNED')
PROPOSAL_FIELDS = ('proposed_start', 'proposed_end', 'proposed_value', 'currency', 'reason')


# ------------------------------------------------------------------ helpers

def _proposal(body: Proposal) -> dict:
    p = body.model_dump(include=set(PROPOSAL_FIELDS))
    if p['reason'] is not None:
        p['reason'] = p['reason'].strip() or None
    return p


def _check_dates(p: dict) -> None:
    if p['proposed_start'] and p['proposed_end'] and p['proposed_end'] <= p['proposed_start']:
        raise validation_error({'proposed_end': 'Must be after start.'})


def _check_complete(rev: dict) -> None:
    errors = {}
    for field, msg in (('proposed_start', 'Required.'), ('proposed_end', 'Required.'),
                       ('proposed_value', 'Required.'), ('currency', 'Required.'), ('reason', 'Required.')):
        if rev[field] is None or (isinstance(rev[field], str) and not rev[field].strip()):
            errors[field] = msg
    if rev['proposed_start'] and rev['proposed_end'] and rev['proposed_end'] <= rev['proposed_start']:
        errors['proposed_end'] = 'Must be after start.'
    if errors:
        raise validation_error(errors)


def _revision_out(rev: dict | None) -> dict | None:
    if not rev:
        return None
    return {'id': rev['id'], 'revision_no': rev['revision_no'], 'contract_version_id': rev['contract_version_id'],
            **{k: rev[k] for k in PROPOSAL_FIELDS}, 'submitted_at': rev['submitted_at']}


def _task_out(t: dict) -> dict:
    return {'id': t['id'], 'stage': t['stage'], 'status': t['status'], 'assignee': t['assignee_name'],
            'decision_reason': t['decision_reason'], 'decided_at': t['decided_at']}


def _load_for_write(conn: Connection, user: dict, request_id: int, expected_row_version: int) -> dict:
    """Lock the request row and run the checks every write shares. Must run inside a transaction."""
    req = repo.get_request(conn, user['id'], request_id, for_update=True)
    if not req:
        raise not_found('renewal')
    if req['created_by'] != user['id']:
        raise forbidden('NOT_CREATOR', 'Only the person who created this renewal can change it.')
    if req['status'] not in EDITABLE:
        raise ApiError(409, 'INVALID_STATE', f"A {req['status']} renewal cannot be changed.", current_status=req['status'])
    if req['row_version'] != expected_row_version:
        raise ApiError(409, 'STALE_VERSION', 'Request changed since you opened it.',
                       current_row_version=req['row_version'], current_status=req['status'])
    return req


# ------------------------------------------------------------------ reads

def list_renewals(conn: Connection, user: dict, status: str | None, contract_id: int | None) -> list[dict]:
    return [{'id': r['id'], 'request_code': r['request_code'], 'contract_id': r['contract_id'],
             'contract_code': r['contract_code'], 'supplier_name': r['supplier_name'], 'cycle_key': r['cycle_key'],
             'status': r['status'], 'current_revision': r['current_revision'], 'row_version': r['row_version'],
             'created_by': r['created_by_name'], 'updated_at': r['updated_at']}
            for r in repo.list_requests(conn, user['id'], status, contract_id)]


def get_renewal(conn: Connection, user: dict, request_id: int) -> dict:
    req = repo.get_request(conn, user['id'], request_id)
    if not req:
        raise not_found('renewal')
    rev = repo.get_revision(conn, request_id, req['current_revision'])
    return {'id': req['id'], 'request_code': req['request_code'], 'contract_id': req['contract_id'],
            'contract_code': req['contract_code'], 'cycle_key': req['cycle_key'], 'status': req['status'],
            'current_revision': req['current_revision'], 'row_version': req['row_version'],
            'created_by': {'id': req['created_by'], 'name': req['created_by_name']},
            'created_at': req['created_at'], 'updated_at': req['updated_at'],
            'revision': _revision_out(rev),
            'tasks': [_task_out(t) for t in repo.tasks_for_revision(conn, rev['id'])] if rev else []}


def history(conn: Connection, user: dict, request_id: int) -> dict:
    req = repo.get_request(conn, user['id'], request_id)
    if not req:
        raise not_found('renewal')
    return {'request_code': req['request_code'], 'status': req['status'],
            'events': repo.request_history(conn, request_id)}


# ------------------------------------------------------------------ writes

def create_draft(conn: Connection, user: dict, body: RenewalCreate) -> dict:
    p = _proposal(body)
    _check_dates(p)
    try:
        with conn.transaction():
            contract = repo.get_contract(conn, user['id'], body.contract_id, for_update=True)
            if not contract:
                raise not_found('contract')
            if contract['status'] != 'ACTIVE':
                raise ApiError(409, 'CONTRACT_NOT_ACTIVE', f"{contract['contract_code']} is {contract['status']}.")
            if not contract['approved_version_id']:
                raise ApiError(409, 'NO_APPROVED_VERSION', f"{contract['contract_code']} has no approved document.")
            cycle_key = str(contract['expiry_date'].year)
            existing = repo.find_open_request(conn, contract['id'], cycle_key)
            if existing:
                raise ApiError(409, 'DUPLICATE_OPEN_REQUEST',
                               f"{contract['contract_code']} already has an open renewal.",
                               existing_request_id=existing['id'])
            req = repo.insert_request(conn, contract['id'], user['id'], cycle_key)
            rev = repo.insert_revision(conn, req['id'], 1, contract['approved_version_id'], p)
    except psycopg.errors.UniqueViolation:          # two users created at the same moment
        raise ApiError(409, 'DUPLICATE_OPEN_REQUEST', 'This contract already has an open renewal.')
    return {'id': req['id'], 'request_code': req['request_code'], 'contract_id': req['contract_id'],
            'cycle_key': req['cycle_key'], 'status': req['status'], 'current_revision': req['current_revision'],
            'row_version': req['row_version'], 'revision': _revision_out(rev)}


def update_draft(conn: Connection, user: dict, request_id: int, body: RenewalUpdate) -> dict:
    p = _proposal(body)
    _check_dates(p)
    with conn.transaction():
        req = _load_for_write(conn, user, request_id, body.expected_row_version)
        rev = repo.get_revision(conn, request_id, req['current_revision'])
        if rev['submitted_at'] is None:
            rev = repo.update_revision(conn, rev['id'], p)
            req = repo.set_request_state(conn, request_id, req['status'])
        else:
            # Returned request: the submitted revision is frozen, so the edit becomes a new revision
            # against the contract's current approved version.
            new_no = req['current_revision'] + 1
            rev = repo.insert_revision(conn, request_id, new_no, req['approved_version_id'], p)
            req = repo.set_request_state(conn, request_id, req['status'], current_revision=new_no)
            repo.insert_audit(conn, user['id'], 'REVISION_CREATED', req['contract_id'], request_id, rev['id'],
                              req['status'], req['status'], correlation_id=correlation_id.get() or None)
    return {'id': req['id'], 'status': req['status'], 'current_revision': req['current_revision'],
            'row_version': req['row_version'], 'revision': _revision_out(rev)}


def discard_draft(conn: Connection, user: dict, request_id: int) -> None:
    with conn.transaction():
        req = repo.get_request(conn, user['id'], request_id, for_update=True)
        if not req:
            raise not_found('renewal')
        if req['created_by'] != user['id']:
            raise forbidden('NOT_CREATOR', 'Only the person who created this renewal can discard it.')
        if req['status'] != 'DRAFT':
            raise ApiError(409, 'INVALID_STATE', 'Only a never-submitted DRAFT can be discarded.',
                           current_status=req['status'])
        repo.delete_draft(conn, request_id)
        # request_id is left empty because the request row no longer exists; the code is kept in remarks.
        repo.insert_audit(conn, user['id'], 'DRAFT_DISCARDED', req['contract_id'], None, None, 'DRAFT', None,
                          remarks=req['request_code'], correlation_id=correlation_id.get() or None)


def submit(conn: Connection, user: dict, request_id: int, expected_row_version: int) -> dict:
    with conn.transaction():
        req = _load_for_write(conn, user, request_id, expected_row_version)
        rev = repo.get_revision(conn, request_id, req['current_revision'])
        if rev['submitted_at'] is not None:
            raise ApiError(409, 'NO_CHANGES', 'Edit the returned proposal (PUT) before resubmitting.')
        _check_complete(rev)
        if rev['contract_version_id'] != req['approved_version_id']:
            raise ApiError(409, 'CONTRACT_VERSION_CHANGED',
                           'The approved contract document changed. Re-open the contract and update the proposal.')
        assignees = {}
        for stage, role in (('FINANCE', 'FINANCE'), ('LEGAL', 'LEGAL')):
            reviewer = repo.find_reviewer(conn, role, req['contract_id'], exclude_user_id=user['id'])
            if not reviewer:
                raise ApiError(409, 'NO_ELIGIBLE_REVIEWER', f'No active {role} reviewer can see this contract.',
                               stage=stage)
            assignees[stage] = reviewer
        repo.mark_revision_submitted(conn, rev['id'], user['id'])
        tasks = [repo.insert_task(conn, rev['id'], stage, r['id']) | {'assignee': r['full_name']}
                 for stage, r in assignees.items()]
        old_status = req['status']
        req = repo.set_request_state(conn, request_id, 'IN_REVIEW')
        repo.insert_audit(conn, user['id'], 'SUBMITTED', req['contract_id'], request_id, rev['id'],
                          old_status, 'IN_REVIEW', correlation_id=correlation_id.get() or None)
    return {'id': req['id'], 'request_code': req['request_code'], 'status': req['status'],
            'current_revision': req['current_revision'], 'row_version': req['row_version'],
            'tasks': [{'id': t['id'], 'stage': t['stage'], 'assignee': t['assignee']} for t in tasks]}
