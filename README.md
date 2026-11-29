# Northstar CLM

Supplier and contract lifecycle management, built to **Solution Design V4** (`Northstar_CLM_FDE_Solution_Design_V4.pdf`): unique suppliers, contracts with immutable document versions, notice-aware renewal reminders (in-app and email), and a controlled request / review / execution workflow, with roles, permissions and an audit trail.

## Documentation

| Document | What it covers |
|---|---|
| [docs/USER_MANUAL.md](docs/USER_MANUAL.md), [PDF](docs/Northstar_User_Manual.pdf) | Step by step guide to every module and process, with screenshots and a walkthrough per demo user. The PDF predates the contract Description field and the icon buttons; the Markdown is current. |
| [docs/MVP.md](docs/MVP.md) | What was built, how it differs from V4, how it is tested |
| [docs/SOLUTION_DESIGN.md](docs/SOLUTION_DESIGN.md) | Architecture, data model, workflow, notifications and API as built |

## What it does

- **Suppliers:** one master record per supplier, with live duplicate detection (same registration, same name, near matches need confirmation).
- **Contracts:** terms, an optional description (up to 1000 characters), owner, dates, value and notice period. Documents are immutable versions with a SHA-256 hash, kept in private storage.
- **Controlled changes:** a new contract, change, revision or renewal is a *request*. It never overwrites the effective record. Finance and Legal review in parallel, then a business approver gives the final decision. Nobody approves their own request.
- **Execution is separate from approval:** signed evidence and dates are recorded by a different person, and only then do the approved terms become effective.
- **Reminders:** a daily scan sends in-app and email notices at 90 / 60 / 30 / 15 / 7 / 1 / 0 days before the notice deadline, plus overdue escalation. Duplicates are impossible by design, and email delivery retries with backoff.
- **Administration:** users, roles with a permission matrix and record scope, settings, a full audit trail and an email delivery log.

## Tech stack

| Layer | Technology |
|---|---|
| API | Python 3.12+, FastAPI, SQLAlchemy 2, pg8000, pydantic-settings, JWT (PyJWT) |
| Database | PostgreSQL 16 (19 tables) |
| UI | React 18, Ant Design 4, Vite |
| Notifications | Separate worker process, SMTP (Mailpit locally) |
| Quality | pytest (117 tests), Ruff |

```
northstar-contracts/
├── backend/
│   ├── app/            api.py (routes), contracts.py, suppliers.py, notify.py, admin.py,
│   │                   access.py (permissions and record scope), models.py, seed.py, worker.py ...
│   ├── tests/          workflow, notifications, access and admin, suppliers
│   ├── pyproject.toml  Ruff and pytest settings
│   └── requirements*.txt
├── ui/                 React app (src/*.jsx, styles.css)
└── docs/               user manual, MVP notes, solution design, screenshots
```

## Run it

Needs Python 3.12+, Node 18+ and Docker (PostgreSQL and Mailpit), all on this machine.

**1. Database and mail catcher**

```
docker run -d --name northstar-pg -p 5440:5432 -e POSTGRES_USER=northstar -e POSTGRES_PASSWORD=northstar -e POSTGRES_DB=northstar postgres:16
docker run -d --name northstar-mailpit -p 1025:1025 -p 8025:8025 axllent/mailpit
```

**2. Backend API** (tables and demo data are created on the first start)

```
cd backend
python -m venv .venv
.venv\Scripts\pip install -r requirements-dev.txt
.venv\Scripts\python -m uvicorn app.main:app --port 8101
```

**3. Notification worker** (a separate process: daily scan at the configured time with catch-up, and email delivery with retry)

```
cd backend
.venv\Scripts\python -m app.worker
```

**4. UI**

```
cd ui
npm install
npm run dev
```

| Part | Address |
|---|---|
| UI | http://localhost:5190 |
| API and interactive docs | http://localhost:8101 and http://localhost:8101/docs |
| Sent emails (Mailpit) | http://localhost:8025 |
| PostgreSQL | localhost:5440, database `northstar`, user and password `northstar` (demo values) |

### Settings

All settings are `NORTHSTAR_*` environment variables, or entries in `backend/.env` (read by pydantic-settings).

| Variable | Purpose |
|---|---|
| `NORTHSTAR_ENVIRONMENT` | `local` (default) and `staging` serve `/docs`; anything else, for example `production`, hides it |
| `NORTHSTAR_DATABASE_URL` | SQLAlchemy URL, default `postgresql+pg8000://northstar:northstar@localhost:5440/northstar` |
| `NORTHSTAR_JWT_SECRET` | Token signing secret. The default only suits a local demo; change it anywhere else |
| `NORTHSTAR_SEED_PASSWORD` | Password given to the demo users |
| `NORTHSTAR_TODAY` | Pin "today" (ISO date) for a repeatable demo |
| `NORTHSTAR_STORAGE_DIR` | Where uploaded documents are stored |
| `NORTHSTAR_SMTP_HOST`, `_PORT`, `_USER`, `_PASSWORD` | Mail server (Mailpit by default) |
| `NORTHSTAR_EMBED_WORKER=true` | Run the worker inside the API for a quick demo |
| `NORTHSTAR_SEED_WORKFLOW=false` | Start without in-flight demo requests |

Never commit real credentials. The defaults above are throwaway demo values.

### Reset the demo data

Stop the API and the worker, then:

```
docker exec northstar-pg psql -U northstar -d northstar -c "DROP SCHEMA public CASCADE; CREATE SCHEMA public;"
```

Delete `backend/storage/`, optionally clear Mailpit, and start the API again. It recreates the tables and the demo data.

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

"Own + assigned" means contracts the user owns or created, plus those with an assigned review task. Anything outside a user's scope answers 404 and is audited.

## Demo script

1. As **procurement01**: the dashboard shows CTR-001 due soon and CTR-003 overdue. The bell shows the reminders; Mailpit holds the emails.
2. Suppliers → Add Supplier → type "APEX IT SERVICES": the duplicate is flagged live and saving is refused. A near match asks for confirmation.
3. Contracts → CTR-004 → Renew Contract: upload a PDF, add a justification, Initiate. The contract's Approvals tab shows Finance and Legal assigned.
4. Sign in as the assigned **Finance** and **Legal** reviewers: Contracts → My assigned reviews → Authorize (existing vs proposed). Then **business01** gives the final decision. The contract's effective terms are still unchanged.
5. As **contracts01**: Record execution (signed document, dates). Only now do the new terms become effective, and a new reminder cycle begins.
6. As the maker try to authorize your own request: refused and audited. Return a request with remarks: a new revision opens and earlier approvals are not reused.
7. As **admin.maker**: change a role's permissions (effective on the next request), deactivate a user (blocked at once), edit notification settings, open Audit History → Email delivery, retry a failed delivery.

## Tests and code quality

The tests use a separate database `northstar_test` (create it once: `docker exec northstar-pg createdb -U northstar northstar_test`) and wipe it on every run. Override with `NORTHSTAR_TEST_DATABASE_URL`.

```
cd backend
.venv\Scripts\python -m pytest -q
.venv\Scripts\ruff check app tests
.venv\Scripts\ruff format app tests
```

117 tests. They need the PostgreSQL container but not Mailpit (SMTP is replaced by a test double). A full run takes a few minutes.

## Known limits

No reviewer reassignment or delegation, no maker-checker on administration changes, no screen to grant access to a single contract, no login rate limit or password-change flow, no automatic job to apply a future-dated execution, no virus scanning of uploads, and no database migrations (tables are created on startup). The full list and the reasons are in [docs/MVP.md](docs/MVP.md) and [docs/SOLUTION_DESIGN.md](docs/SOLUTION_DESIGN.md).
