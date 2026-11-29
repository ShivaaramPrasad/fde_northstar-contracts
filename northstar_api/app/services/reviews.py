"""Approval engine: review queue and decisions (state machine, join gate, no self-approval, idempotency)."""
from psycopg import Connection

from app import repository as repo
from app.deps import correlation_id
from app.errors import ApiError, forbidden, not_found, validation_error
from app.models import DecisionIn

TASK_RESULT = {'APPROVE': 'APPROVED', 'RETURN': 'RETURNED', 'REJECT': 'REJECTED'}
EXPECTED_REQUEST_STATUS = {'FINANCE': 'IN_REVIEW', 'LEGAL': 'IN_REVIEW', 'FINAL': 'PENDING_DECISION'}
PARALLEL = {'FINANCE': 'LEGAL', 'LEGAL': 'FINANCE'}


def my_queue(conn: Connection, user: dict, status: str | None) -> list[dict]:
    return [{'task_id': t['id'], 'stage': t['stage'], 'status': t['status'], 'request_id': t['request_id'],
             'request_code': t['request_code'], 'request_status': t['request_status'],
             'contract_code': t['contract_code'], 'supplier_name': t['supplier_name'],
             'revision_no': t['revision_no'], 'contract_version': t['contract_version'],
             'proposed_start': t['proposed_start'], 'proposed_end': t['proposed_end'],
             'proposed_value': t['proposed_value'], 'currency': t['currency'], 'row_version': t['row_version']}
            for t in repo.my_tasks(conn, user['id'], status)]


def _result(conn: Connection, task_id: int, replayed: bool = False) -> dict:
    task = repo.get_task(conn, task_id)
    next_task = None
    if task['stage'] != 'FINAL' and task['status'] == 'APPROVED':
        final = next((t for t in repo.tasks_for_revision(conn, task['revision_id']) if t['stage'] == 'FINAL'), None)
        if final:
            next_task = {'id': final['id'], 'stage': 'FINAL', 'assignee': final['assignee_name']}
    out = {'task_id': task['id'], 'task_status': task['status'], 'request_status': task['request_status'],
           'row_version': task['row_version'], 'next_task': next_task}
    if replayed:
        out['replayed'] = True
    return out


def decide(conn: Connection, user: dict, task_id: int, body: DecisionIn) -> dict:
    remarks = (body.remarks or '').strip() or None
    if body.action in ('RETURN', 'REJECT') and not remarks:
        raise validation_error({'remarks': f'Required to {body.action.lower()}.'})

    with conn.transaction():
        # Idempotency: the same key on the same task returns the stored outcome instead of deciding twice.
        seen = repo.get_task_by_idempotency_key(conn, body.idempotency_key)
        if seen:
            if seen['id'] != task_id:
                raise ApiError(409, 'IDEMPOTENCY_KEY_REUSED', 'This idempotency_key was used for another task.')
            if repo.get_task(conn, task_id)['assignee_id'] != user['id']:
                raise forbidden('NOT_ASSIGNEE', 'This review task is assigned to someone else.')
            return _result(conn, task_id, replayed=True)

        task = repo.get_task(conn, task_id)
        if not task or not repo.has_access(conn, user['id'], task['contract_id']):
            raise not_found('task')
        if task['assignee_id'] != user['id']:
            raise forbidden('NOT_ASSIGNEE', 'This review task is assigned to someone else.')

        req = repo.get_request(conn, user['id'], task['request_id'], for_update=True)   # serialises decisions
        if req['created_by'] == user['id']:
            raise forbidden('SELF_APPROVAL', 'You cannot review your own renewal request.')
        task = repo.get_task(conn, task_id)              # re-read after the lock
        if task['status'] != 'PENDING':
            code = 'TASK_CANCELLED' if task['status'] == 'CANCELLED' else 'TASK_ALREADY_DECIDED'
            raise ApiError(409, code, f"This task is already {task['status']}.", current_status=req['status'])
        if body.expected_revision != req['current_revision'] or task['revision_no'] != req['current_revision']:
            raise ApiError(409, 'STALE_REVISION', 'A newer revision of this request exists.',
                           current_revision=req['current_revision'])
        if body.expected_row_version != req['row_version']:
            raise ApiError(409, 'STALE_VERSION', 'Request changed since you opened it.',
                           current_row_version=req['row_version'], current_status=req['status'])
        if req['status'] != EXPECTED_REQUEST_STATUS[task['stage']]:
            raise ApiError(409, 'INVALID_STATE', f"Request is {req['status']}.", current_status=req['status'])

        stage, old_status = task['stage'], req['status']
        repo.decide_task(conn, task_id, TASK_RESULT[body.action], remarks, body.idempotency_key)

        if body.action == 'APPROVE' and stage in PARALLEL:
            other = next(t for t in repo.tasks_for_revision(conn, task['revision_id']) if t['stage'] == PARALLEL[stage])
            if other['status'] == 'APPROVED':           # join gate: both parallel reviews approved
                approver = repo.find_reviewer(conn, 'APPROVER', req['contract_id'], exclude_user_id=req['created_by'])
                if not approver:
                    raise ApiError(409, 'NO_ELIGIBLE_REVIEWER', 'No active APPROVER can see this contract.',
                                   stage='FINAL')
                repo.insert_task(conn, task['revision_id'], 'FINAL', approver['id'])
                new_status = 'PENDING_DECISION'
            else:
                new_status = old_status                 # still waiting for the other reviewer
        elif body.action == 'APPROVE':                  # FINAL approve
            new_status = 'APPROVED'
        else:                                           # RETURN or REJECT at any stage
            repo.cancel_pending_tasks(conn, task['revision_id'])
            new_status = TASK_RESULT[body.action]

        # row_version only moves when the request's status changes, so parallel reviewers don't block each other.
        repo.set_request_state(conn, req['id'], new_status, bump_version=new_status != old_status)
        repo.insert_audit(conn, user['id'], f'{stage}_{TASK_RESULT[body.action]}', req['contract_id'], req['id'],
                          task['revision_id'], old_status, new_status, remarks,
                          correlation_id=correlation_id.get() or None)
        return _result(conn, task_id)
