# Northstar CLM

Supplier and contract lifecycle management, built to **Solution Design V4** (`Northstar_CLM_FDE_Solution_Design_V4.pdf`): unique suppliers, contracts with immutable document versions, notice-aware renewal reminders (in-app and email), and a controlled request / review / execution workflow, with roles, permissions and an audit trail.

- **User manual** (step by step, every module and process, with screenshots): [docs/USER_MANUAL.md](docs/USER_MANUAL.md) and [docs/Northstar_User_Manual.pdf](docs/Northstar_User_Manual.pdf)
- What was built, what differs from V4, and how it is tested: [docs/MVP.md](docs/MVP.md)
- Architecture, data model, workflow, API as built: [docs/SOLUTION_DESIGN.md](docs/SOLUTION_DESIGN.md)

## Run it

Needs Python 3.12+, Node 18+, Docker (PostgreSQL and Mailpit), all on this machine:

```
docker run -d --name northstar-pg -p 5440:5432 -e POSTGRES_USER=northstar -e POSTGRES_PASSWORD=northstar -e POSTGRES_DB=northstar postgres:16
docker run -d --name northstar-mailpit -p 1025:1025 -p 8025:8025 axllent/mailpit
```

Backend API (http://localhost:8101, docs at `/docs`; tables and demo data are created on the first start):

```
cd backend
python -m venv .venv
.venv\Scripts\pip install -r requirements-dev.txt
.venv\Scripts\python -m uvicorn app.main:app --port 8101
```

Notification worker (a separate process: daily scan at the configured time with catch-up, and email delivery with retry):

```
cd backend
.venv\Scripts\python -m app.worker
```

UI (http://localhost:5190). Sent emails appear in Mailpit at http://localhost:8025:

```
cd ui
npm install
npm run dev
```

Settings are `NORTHSTAR_*` environment variables (or `backend/.env`, loaded by pydantic-settings): `NORTHSTAR_ENVIRONMENT` (`local` and `staging` serve `/docs`; anything else, for example `production`, hides it), `NORTHSTAR_DATABASE_URL`, `NORTHSTAR_JWT_SECRET` (change it outside a demo), `NORTHSTAR_SEED_PASSWORD`, `NORTHSTAR_TODAY` (pin "today" for a repeatable demo), `NORTHSTAR_STORAGE_DIR`, `NORTHSTAR_SMTP_HOST` / `_PORT` / `_USER` / `_PASSWORD`, `NORTHSTAR_EMBED_WORKER=true` (run the worker inside the API for a quick demo), `NORTHSTAR_SEED_WORKFLOW=false` (no in-flight demo requests).

## Demo users

Password for all: `Northstar#2026`

| User | Role | Scope |
|---|---|---|
| procurement01, procurement02 | Procurement Officer (maker) | own + assigned |
| finance01, finance02 | Finance Reviewer (step FINANCE) | own + assigned |
| legal01, legal02 | Legal Reviewer (step LEGAL) | own + assigned |
| business01 | Business Approver (step FINAL) | own + assigned |
| contracts01 | Contract Administrator (records signed execution) | all records |
| manager01 | Procurement Manager (overdue escalation, read only) | all records |
| auditor01 | Auditor | all records |
| admin.maker | Administrator (users, roles, settings, delivery logs; no contract access) | all records |
| legal03 | Legal Reviewer, created but not activated: cannot sign in | |

## Demo script

1. As **procurement01**: the dashboard shows CTR-001 due soon (notice in 3 days) and CTR-003 overdue. The bell shows the reminders; Mailpit holds the emails.
2. Suppliers → Add Supplier → type "APEX IT SERVICES": the duplicate is flagged live and saving is refused. A near match asks for confirmation.
3. Contracts → CTR-004 → Renew Contract: upload a PDF, add a justification, Initiate. The contract's Approvals tab shows Finance and Legal assigned.
4. Sign in as the assigned **Finance** and **Legal** reviewers: Contracts → My assigned reviews → Authorize (existing vs proposed). Then **business01** gives the final decision. The contract's effective terms are still unchanged.
5. As **contracts01**: Record execution (signed document, dates). Only now do the new terms become effective, and a new reminder cycle begins.
6. As the maker try to authorize your own request: refused and audited. Return a request with remarks: a new revision opens and earlier approvals are not reused.
7. As **admin.maker**: change a role's permissions (effective on the next request), deactivate a user (blocked at once), edit notification settings, open Audit History → Email delivery, retry a failed delivery.

## Code quality

Lint and format with Ruff (config in `backend/pyproject.toml`): `.venv\Scripts\ruff check app tests` and `.venv\Scripts\ruff format app tests`.

## Tests

The tests use a separate database `northstar_test` (create it once: `docker exec northstar-pg createdb -U northstar northstar_test`) and wipe it on every run. Override with `NORTHSTAR_TEST_DATABASE_URL`.

```
cd backend
.venv\Scripts\python -m pytest -q
```

117 tests. They need the PostgreSQL container but not Mailpit (SMTP is replaced by a test double).

