# Northstar Renewal MVP — API (design V0)

FastAPI + PostgreSQL implementation of `docs/Northstar_Renewal_Design_Artifacts_V0.pdf` (pages 1–8).
Base URL: `http://localhost:8000/api/v1`. Every route except login needs `Authorization: Bearer <token>`.

```
northstar_api/
  app/
    main.py            app, CORS, correlation-id middleware, routers
    config.py          reads ../.env (POSTGRES_SERVER_URL, DATABASE_NAME)
    db.py              one psycopg connection per request
    security.py        PBKDF2 password hashing, JWT (token holds only the user id)
    deps.py            get_current_user(), require_roles()
    errors.py          {"detail": {"code", "message", ...}} for every error
    models.py          Pydantic request models (unknown fields rejected)
    repository.py      all SQL; every contract read is scoped via contract_access
    services/          contracts.py, renewals.py, reviews.py (approval engine)
    routers/           auth, contracts (+ dashboard, documents), renewals, reviews
  db/schema.sql        9 tables in schema `northstar` + append-only / frozen-revision triggers
  db/seed.sql          synthetic users, suppliers, contracts, versions, access
  scripts/init_db.py   creates the DB if missing, runs schema + seed, writes the seeded PDFs
  storage/             generated PDFs (never served directly)
  tests/test_api.py    17 end-to-end tests
```

## 1. One-time setup

You need a running PostgreSQL (e.g. Docker, port 5432). Copy `.env.example` at the repo root to `.env` and fill in:
`POSTGRES_SERVER_URL` (admin login) and `DATABASE_NAME=contract_management`. All Northstar tables go in a separate
schema called `northstar`, so anything else in that database is untouched.

```powershell
cd <repo>
python -m venv .venv
.\.venv\Scripts\Activate.ps1
cd northstar_api
pip install -r requirements.txt
python -m scripts.init_db          # creates DB if needed, builds schema `northstar`, seeds data + PDFs
```

`init_db` **drops and rebuilds the `northstar` schema** every time — run it whenever you want clean demo data.
Seed dates are relative to today, so CLM-101 is always "due" and CLM-102 always "overdue".

Optional: add `JWT_SECRET=<long random string>` to `.env` (a dev default is used otherwise).

## 2. Run the API

```powershell
uvicorn app.main:app --reload --port 8000
```

Open **http://localhost:8000/docs** (Swagger UI).

## 3. Seed users (password for all: `Northstar@123`)

| User | Email | Role | Can see contracts |
|---|---|---|---|
| Kavya Rao | kavya.rao@northstar.test | PROCUREMENT | CLM-101 (due), CLM-102 (overdue), CLM-104 (not due) |
| Rahul Verma | rahul.verma@northstar.test | PROCUREMENT | CLM-103, CLM-105 |
| Priya Nair | priya.nair@northstar.test | FINANCE | all |
| Sanjay Mehta | sanjay.mehta@northstar.test | LEGAL | all |
| Anita Desai | anita.desai@northstar.test | APPROVER | all |
| Farah Khan | farah.khan@northstar.test | ADMIN | none |

Contract ids: CLM-101 = 1 … CLM-105 = 5. Document (version) ids: CLM-101 v1/v2/v3 = 10/11/12 (12 approved),
CLM-102 = 20, CLM-103 = 30, CLM-104 = 40, CLM-105 = 50.

## 4. Manual test in Swagger — the full happy path

Swagger holds one token at a time. To switch user: click **Authorize → Logout**, call `POST /auth/login` as the
next user, and paste the new token into **Authorize**.

| # | As | Call | Body / params | Expect |
|---|---|---|---|---|
| 1 | — | `POST /auth/login` | `{"email":"kavya.rao@northstar.test","password":"Northstar@123"}` | 200, copy `access_token` → **Authorize** |
| 2 | Kavya | `GET /dashboard/summary` | `window_days=30` | 200: due 1, overdue 1, awaiting 0 |
| 3 | Kavya | `GET /contracts` | `due_within=30` | CLM-102 OVERDUE, CLM-101 DUE |
| 4 | Kavya | `GET /contracts/1` | | approved_version id 12, 3 versions |
| 5 | Kavya | `GET /documents/12/content` | | PDF (Swagger shows "Download file") |
| 6 | Kavya | `POST /renewals` | `{"contract_id":1,"proposed_start":"2027-01-15","proposed_end":"2028-01-14","proposed_value":120000,"currency":"USD","reason":"Continue managed IT support."}` | 201, `status` DRAFT, `row_version` 1. Note the `id` (e.g. 1) |
| 7 | Kavya | `PUT /renewals/1` | same fields without `contract_id`, `"proposed_value":115000,"expected_row_version":1` | 200, `row_version` 2 |
| 8 | Kavya | `POST /renewals/1/submit` | `{"expected_row_version":2}` | 200, IN_REVIEW, `row_version` 3, FINANCE + LEGAL task ids |
| 9 | Priya | `GET /reviews/my` | | the FINANCE task, `row_version` 3 |
| 10 | Sanjay | `POST /reviews/{legal_task_id}/decision` | `{"action":"APPROVE","expected_revision":1,"expected_row_version":3,"idempotency_key":"legal-approve-0001"}` | request still IN_REVIEW, `row_version` 3 |
| 11 | Priya | `POST /reviews/{finance_task_id}/decision` | `{"action":"APPROVE","remarks":"Within budget.","expected_revision":1,"expected_row_version":3,"idempotency_key":"fin-approve-0001"}` | PENDING_DECISION, `row_version` 4, `next_task` FINAL → Anita |
| 12 | Priya | repeat step 11 exactly | | 200 with `"replayed": true` (idempotent, nothing changes) |
| 13 | Anita | `POST /reviews/{final_task_id}/decision` | `{"action":"APPROVE","expected_revision":1,"expected_row_version":4,"idempotency_key":"final-approve-0001"}` | APPROVED |
| 14 | Kavya | `GET /renewals/1/history` | | SUBMITTED → LEGAL_APPROVED → FINANCE_APPROVED → FINAL_APPROVED |

### Negative cases to try (one line each)

| As | Call | Expect |
|---|---|---|
| no token | `GET /contracts` | 401 `NOT_AUTHENTICATED` |
| Kavya | `GET /contracts/5` (Rahul's contract) | 404 — same answer as `GET /contracts/999`, so existence is hidden |
| Kavya | `GET /documents/50/content` | 404 |
| Priya | `POST /renewals` | 403 `ROLE_NOT_ALLOWED` |
| Kavya | `POST /renewals` for contract 1 again while one is open | 409 `DUPLICATE_OPEN_REQUEST` + `existing_request_id` |
| Kavya | `POST /renewals` with `proposed_end` before start | 422 `{"proposed_end": "Must be after start."}` |
| Kavya | `POST /renewals` with `"created_by": 5` | 422 (actor/role never come from the body) |
| Kavya | `PUT /renewals/{id}` with an old `expected_row_version` | 409 `STALE_VERSION` |
| Kavya | `POST /renewals` `{"contract_id":2}` then submit it | 422 listing the missing fields |
| Sanjay | decide Priya's FINANCE task | 403 `NOT_ASSIGNEE` |
| Priya | `RETURN` without `remarks` | 422 `{"remarks": "Required to return."}` |
| Priya | `RETURN` with remarks | request RETURNED; Legal's task becomes CANCELLED (deciding it → 409 `TASK_CANCELLED`) |
| Kavya | submit a RETURNED request without editing | 409 `NO_CHANGES`; `PUT` first → creates revision 2, then submit |
| Kavya | `DELETE /renewals/{id}` on a submitted request | 409 `INVALID_STATE` (only never-submitted drafts → 204) |

## 5. Same thing from PowerShell (no Swagger)

```powershell
$base = 'http://localhost:8000/api/v1'
function Login($email) {
  (Invoke-RestMethod -Method Post "$base/auth/login" -ContentType 'application/json' `
     -Body (@{email=$email; password='Northstar@123'} | ConvertTo-Json)).access_token
}
$kavya = @{Authorization = "Bearer $(Login 'kavya.rao@northstar.test')"}
$priya = @{Authorization = "Bearer $(Login 'priya.nair@northstar.test')"}

Invoke-RestMethod "$base/contracts?due_within=30" -Headers $kavya | ConvertTo-Json -Depth 5

$draft = @{contract_id=1; proposed_start='2027-01-15'; proposed_end='2028-01-14';
           proposed_value=120000; currency='USD'; reason='Continue managed IT support.'} | ConvertTo-Json
$r = Invoke-RestMethod -Method Post "$base/renewals" -Headers $kavya -ContentType 'application/json' -Body $draft
$s = Invoke-RestMethod -Method Post "$base/renewals/$($r.id)/submit" -Headers $kavya `
       -ContentType 'application/json' -Body (@{expected_row_version=$r.row_version} | ConvertTo-Json)
$s | ConvertTo-Json -Depth 5
Invoke-RestMethod "$base/reviews/my" -Headers $priya | ConvertTo-Json -Depth 5

# See an error body (PowerShell throws on 4xx):
try { Invoke-RestMethod "$base/contracts/5" -Headers $kavya } catch { $_.ErrorDetails.Message }
```

## 6. Automated tests

```powershell
cd <repo>\northstar_api
python -m pytest
```

17 tests against the real Docker database: auth, scope (404 for out-of-scope), role checks (403), draft
validation, duplicates, optimistic locking, submit, parallel Finance/Legal join gate, idempotent replay,
return → revision 2 → resubmit, reject, audit timeline, and the append-only audit trigger.
**Each test resets the `northstar` schema**, so do not run them while you are mid-way through a manual demo.

## Behaviour notes / decisions not spelled out in the design

- `row_version` changes only when the request's status or proposal changes. So when Legal approves first, Finance's
  copy (same `row_version`) is still valid — matches the example on page 8 of the design.
- Drafts may be incomplete; everything is required at **submit** (422 lists all missing fields).
- Reviewers are picked on the server: the first active user with the role who has `contract_access` to the contract and is
  not the requester. None found → 409 `NO_ELIGIBLE_REVIEWER`, nothing saved.
- Audit starts at SUBMITTED. Discarding a draft writes `DRAFT_DISCARDED` (request code in `remarks`); draft edits are not audited.
- Editing a RETURNED request creates a new revision (the submitted one is frozen by a DB trigger).
- Every response carries an `X-Correlation-ID` header, also stored on the audit events it produced.
- Documents are checked against their stored SHA-256 before streaming (500 `DOCUMENT_INTEGRITY_FAILED` on mismatch).
