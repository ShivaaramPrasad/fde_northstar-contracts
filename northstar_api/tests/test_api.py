"""End-to-end API tests for the V0 design: auth, scope, renewals, review workflow, audit."""
import uuid

DRAFT = {'contract_id': 1, 'proposed_start': '2027-01-15', 'proposed_end': '2028-01-14',
         'proposed_value': 120000.00, 'currency': 'USD', 'reason': 'Continue managed IT support.'}


def key():
    return str(uuid.uuid4())


def create_and_submit(api, contract_id=1):
    r = api('kavya', 'post', '/renewals', json=DRAFT | {'contract_id': contract_id})
    assert r.status_code == 201, r.text
    rid = r.json()['id']
    r = api('kavya', 'post', f'/renewals/{rid}/submit', json={'expected_row_version': 1})
    assert r.status_code == 200, r.text
    tasks = {t['stage']: t['id'] for t in r.json()['tasks']}
    return rid, tasks, r.json()['row_version']


def decide(api, who, task_id, action, row_version, remarks=None, revision=1, idem=None):
    body = {'action': action, 'expected_revision': revision, 'expected_row_version': row_version,
            'idempotency_key': idem or key()}
    if remarks:
        body['remarks'] = remarks
    return api(who, 'post', f'/reviews/{task_id}/decision', json=body)


# ------------------------------------------------------------------ auth

def test_login_success_and_me(api, client):
    r = client.post('/api/v1/auth/login', json={'email': 'kavya.rao@northstar.test', 'password': 'Northstar@123'})
    assert r.status_code == 200
    assert r.json()['user'] == {'id': 2, 'full_name': 'Kavya Rao', 'role': 'PROCUREMENT'}
    assert api('kavya', 'get', '/auth/me').json()['role'] == 'PROCUREMENT'


def test_login_wrong_password_is_401(client):
    r = client.post('/api/v1/auth/login', json={'email': 'kavya.rao@northstar.test', 'password': 'nope'})
    assert r.status_code == 401
    assert r.json()['detail']['code'] == 'INVALID_CREDENTIALS'


def test_missing_and_bad_token_are_401(api, client):
    assert api(None, 'get', '/contracts').status_code == 401
    r = client.get('/api/v1/contracts', headers={'Authorization': 'Bearer not-a-jwt'})
    assert r.status_code == 401 and r.json()['detail']['code'] == 'INVALID_TOKEN'


# ------------------------------------------------------------------ scope and contracts

def test_due_list_only_shows_contracts_in_scope(api):
    items = api('kavya', 'get', '/contracts?due_within=30').json()['items']
    assert [(i['contract_code'], i['alert']) for i in items] == [('CLM-102', 'OVERDUE'), ('CLM-101', 'DUE')]
    rahul = {i['contract_code'] for i in api('rahul', 'get', '/contracts?due_within=30').json()['items']}
    assert rahul == {'CLM-103', 'CLM-105'}
    assert api('farah', 'get', '/contracts').json()['total'] == 0       # admin has no contract scope


def test_out_of_scope_contract_and_document_are_404(api):
    assert api('kavya', 'get', '/contracts/5').status_code == 404      # exists, but not Kavya's
    assert api('kavya', 'get', '/contracts/999').status_code == 404    # does not exist: same answer
    assert api('kavya', 'get', '/documents/50/content').status_code == 404


def test_contract_detail_and_pdf(api):
    d = api('kavya', 'get', '/contracts/1').json()
    assert d['approved_version']['version_no'] == 3 and len(d['versions']) == 3
    r = api('kavya', 'get', '/documents/12/content')
    assert r.status_code == 200 and r.headers['content-type'] == 'application/pdf'
    assert r.content.startswith(b'%PDF')


def test_dashboard_is_procurement_only(api):
    s = api('kavya', 'get', '/dashboard/summary?window_days=30').json()
    assert (s['due_within_window'], s['overdue_notice'], s['awaiting_decision']) == (1, 1, 0)
    assert api('priya', 'get', '/dashboard/summary').status_code == 403


# ------------------------------------------------------------------ drafts

def test_create_draft_and_duplicate(api):
    r = api('kavya', 'post', '/renewals', json=DRAFT)
    assert r.status_code == 201
    body = r.json()
    assert body['request_code'].startswith('REN-') and body['status'] == 'DRAFT'
    assert body['revision']['contract_version_id'] == 12                   # current approved version linked
    dup = api('kavya', 'post', '/renewals', json=DRAFT)
    assert dup.status_code == 409
    assert dup.json()['detail']['code'] == 'DUPLICATE_OPEN_REQUEST'
    assert dup.json()['detail']['existing_request_id'] == body['id']


def test_create_rules(api):
    assert api('priya', 'post', '/renewals', json=DRAFT).status_code == 403          # wrong role
    assert api('kavya', 'post', '/renewals', json=DRAFT | {'contract_id': 5}).status_code == 404   # out of scope
    bad = api('kavya', 'post', '/renewals', json=DRAFT | {'proposed_end': '2026-01-01'})
    assert bad.status_code == 422 and bad.json()['detail']['errors'] == {'proposed_end': 'Must be after start.'}
    neg = api('kavya', 'post', '/renewals', json=DRAFT | {'proposed_value': -1})
    assert neg.status_code == 422 and 'proposed_value' in neg.json()['detail']['errors']
    extra = api('kavya', 'post', '/renewals', json=DRAFT | {'created_by': 5})
    assert extra.status_code == 422                                                  # actor never from the body


def test_update_with_stale_row_version_is_409(api):
    rid = api('kavya', 'post', '/renewals', json=DRAFT).json()['id']
    upd = {k: v for k, v in DRAFT.items() if k != 'contract_id'} | {'proposed_value': 115000, 'expected_row_version': 1}
    r = api('kavya', 'put', f'/renewals/{rid}', json=upd)
    assert r.status_code == 200 and r.json()['row_version'] == 2
    stale = api('kavya', 'put', f'/renewals/{rid}', json=upd)
    assert stale.status_code == 409 and stale.json()['detail']['code'] == 'STALE_VERSION'


def test_submit_incomplete_draft_is_422(api):
    rid = api('kavya', 'post', '/renewals', json={'contract_id': 2}).json()['id']
    r = api('kavya', 'post', f'/renewals/{rid}/submit', json={'expected_row_version': 1})
    assert r.status_code == 422
    assert set(r.json()['detail']['errors']) == {'proposed_start', 'proposed_end', 'proposed_value', 'reason'}


def test_only_creator_can_submit(api):
    rid = api('kavya', 'post', '/renewals', json=DRAFT).json()['id']
    r = api('priya', 'post', f'/renewals/{rid}/submit', json={'expected_row_version': 1})
    assert r.status_code == 403 and r.json()['detail']['code'] == 'NOT_CREATOR'


def test_discard_draft_but_not_submitted(api):
    rid = api('kavya', 'post', '/renewals', json=DRAFT | {'contract_id': 4}).json()['id']
    assert api('kavya', 'delete', f'/renewals/{rid}').status_code == 204
    assert api('kavya', 'get', f'/renewals/{rid}').status_code == 404
    rid, _, _ = create_and_submit(api)
    r = api('kavya', 'delete', f'/renewals/{rid}')
    assert r.status_code == 409 and r.json()['detail']['code'] == 'INVALID_STATE'


# ------------------------------------------------------------------ review workflow

def test_happy_path_to_approved_with_audit(api):
    rid, tasks, rv = create_and_submit(api)
    assert rv == 2
    assert api('rahul', 'get', f'/renewals/{rid}').status_code == 404            # not in Rahul's scope

    queue = api('priya', 'get', '/reviews/my').json()
    assert [q['task_id'] for q in queue] == [tasks['FINANCE']]

    r = decide(api, 'sanjay', tasks['LEGAL'], 'APPROVE', rv)
    assert r.json()['request_status'] == 'IN_REVIEW' and r.json()['row_version'] == rv   # parallel: no bump
    idem = key()
    r = decide(api, 'priya', tasks['FINANCE'], 'APPROVE', rv, idem=idem)
    body = r.json()
    assert body['request_status'] == 'PENDING_DECISION' and body['next_task']['assignee'] == 'Anita Desai'
    replay = decide(api, 'priya', tasks['FINANCE'], 'APPROVE', rv, idem=idem)
    assert replay.status_code == 200 and replay.json()['replayed'] is True

    r = decide(api, 'anita', body['next_task']['id'], 'APPROVE', body['row_version'], remarks='Go ahead.')
    assert r.json()['request_status'] == 'APPROVED'

    events = api('kavya', 'get', f'/renewals/{rid}/history').json()['events']
    assert [e['action'] for e in events] == ['SUBMITTED', 'LEGAL_APPROVED', 'FINANCE_APPROVED', 'FINAL_APPROVED']
    assert api('kavya', 'get', '/renewals?status=APPROVED').json()[0]['id'] == rid


def test_return_then_resubmit_creates_revision_2(api):
    rid, tasks, rv = create_and_submit(api, contract_id=2)
    no_remarks = decide(api, 'priya', tasks['FINANCE'], 'RETURN', rv)
    assert no_remarks.status_code == 422 and 'remarks' in no_remarks.json()['detail']['errors']

    r = decide(api, 'priya', tasks['FINANCE'], 'RETURN', rv, remarks='Value too high.')
    assert r.json()['request_status'] == 'RETURNED'
    legal = decide(api, 'sanjay', tasks['LEGAL'], 'APPROVE', r.json()['row_version'])
    assert legal.status_code == 409 and legal.json()['detail']['code'] == 'TASK_CANCELLED'

    no_change = api('kavya', 'post', f'/renewals/{rid}/submit', json={'expected_row_version': r.json()['row_version']})
    assert no_change.status_code == 409 and no_change.json()['detail']['code'] == 'NO_CHANGES'

    upd = {k: v for k, v in DRAFT.items() if k != 'contract_id'} | {'proposed_value': 90000,
                                                                     'expected_row_version': r.json()['row_version']}
    edited = api('kavya', 'put', f'/renewals/{rid}', json=upd).json()
    assert edited['current_revision'] == 2 and edited['status'] == 'RETURNED'
    sub = api('kavya', 'post', f'/renewals/{rid}/submit', json={'expected_row_version': edited['row_version']}).json()
    assert sub['status'] == 'IN_REVIEW' and sub['current_revision'] == 2 and len(sub['tasks']) == 2


def test_decision_guards(api):
    rid, tasks, rv = create_and_submit(api)
    wrong = decide(api, 'sanjay', tasks['FINANCE'], 'APPROVE', rv)                 # not the assignee
    assert wrong.status_code == 403 and wrong.json()['detail']['code'] == 'NOT_ASSIGNEE'
    assert api('kavya', 'get', '/reviews/my').status_code == 403                  # procurement is not a reviewer
    stale = decide(api, 'priya', tasks['FINANCE'], 'APPROVE', rv - 1)
    assert stale.status_code == 409 and stale.json()['detail']['code'] == 'STALE_VERSION'
    old_rev = decide(api, 'priya', tasks['FINANCE'], 'APPROVE', rv, revision=2)
    assert old_rev.status_code == 409 and old_rev.json()['detail']['code'] == 'STALE_REVISION'

    r = decide(api, 'sanjay', tasks['LEGAL'], 'REJECT', rv, remarks='Clause 9 unacceptable.')
    assert r.json()['request_status'] == 'REJECTED'
    # a rejected request is closed: a new draft for the same contract is allowed again
    assert api('kavya', 'post', '/renewals', json=DRAFT).status_code == 201


def test_audit_table_is_append_only():
    import psycopg
    from app.db import connect
    with connect() as conn:
        try:
            conn.execute("INSERT INTO audit_events (actor_id, action) VALUES (1, 'TEST')")
            conn.execute('DELETE FROM audit_events')
            raise AssertionError('delete should have failed')
        except psycopg.errors.RaiseException as exc:
            assert 'append-only' in str(exc)
