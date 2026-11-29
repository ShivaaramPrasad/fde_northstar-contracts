# Northstar CLM

Supplier and contract lifecycle management, built to **Solution Design V4** (`Resources/Northstar_CLM_FDE_Solution_Design_V4.pdf`): unique suppliers, contracts with immutable document versions, notice-aware renewal reminders (in-app and email), and a controlled request / review / execution workflow, with roles, permissions and an audit trail.

## Documentation

| Document | What it covers |
|---|---|
| [Resources/docs/USER_MANUAL.md](Resources/docs/USER_MANUAL.md), [PDF](Resources/docs/Northstar_User_Manual.pdf) | Step by step guide to every module and process, with screenshots and a walkthrough per demo user. The PDF predates the contract Description field and the icon buttons; the Markdown is current. |
| [Resources/docs/MVP.md](Resources/docs/MVP.md) | What was built, how it differs from V4, how it is tested |
| [Resources/docs/SOLUTION_DESIGN.md](Resources/docs/SOLUTION_DESIGN.md) | Architecture, data model, workflow, notifications and API as built |

## What it does

- **Suppliers:** one master record per supplier, with live duplicate detection (same registration, same name, near matches need confirmation).
- **Contracts:** terms, an optional description (up to 1000 characters), owner, dates, value and notice period. Documents are immutable versions with a SHA-256 hash, kept in private storage.
- **Controlled changes:** a new contract, change, revision or renewal is a *request*. It never overwrites the effective record. Finance and Legal review in parallel, then a business approver gives the final decision. Nobody approves their own request.
- **Execution is separate from approval:** signed evidence and dates are recorded by a different person, and only then do the approved terms become effective.
- **Reminders:** a daily scan sends in-app and email notices at 90 / 60 / 30 / 15 / 7 / 1 / 0 days before the notice deadline, plus overdue escalation. Duplicates are impossible by design, and email delivery retries with backoff.
- **Administration:** users, roles with a permission matrix and record scope, settings, a full audit trail and an email delivery log.

## How a change flows

```
Maker drafts a request (new, change, revision, renewal)  ->  Initiate (revision is frozen)
   -> Finance review and Legal review (in parallel, each approve / reject / return)
   -> Business approver gives the final decision  ->  AUTHORIZED
   -> Contract Administrator records signed execution  ->  terms become effective, contract ACTIVE
```

A *return* sends the request back to the maker, who edits it as a new revision and re-initiates; earlier approvals are never reused. A *reject* closes it. Metadata-only changes (title, reference, owner, description) take effect on final authorization.

## Roles and permissions

Access has two layers, both checked on the server for every call: a **permission** on the role (for example `CONTRACTS.INITIATE`) and a **record scope** (all records, own records, or own plus assigned). The role screen is a permission matrix of menus against actions:

| Action | Meaning |
|---|---|
| Create, View, Modify | Add, read and change records of that menu |
| Initiate | Submit a draft request for review (maker) |
| Authorize | Approve, reject or return, only on an assigned review task and never on your own request |
| Delete | Controlled deactivation; history is never removed |
| Renew, Revise | Raise a renewal or a revision of an effective contract |
| Download | Download contract documents, or export audit records |
| Execute | Record signed execution (separate from Authorize) |
| Retry | Re-send a failed notification email |

In the lists, row operations are icon buttons: eye = View, clock = History, pencil = Modify or Edit, circular arrow = Renew, file with arrows = Revise, paper plane = Initiate, checklist = Authorize, file with check = Execute. Hover for the name.

## Tech stack

| Layer | Technology |
|---|---|
| API | Python 3.12+, FastAPI, SQLAlchemy 2, pg8000, pydantic-settings, JWT (PyJWT) |
| Database | PostgreSQL 16 (18 tables) |
| UI | React 18, Ant Design 4, Vite |
| Notifications | Separate worker process, SMTP (Mailpit locally) |
| Quality | pytest (117 tests), Ruff |

```
northstar-contracts/
├── BackEnd/                FastAPI service
│   ├── app/                api.py (routes), contracts.py, suppliers.py, notify.py, admin.py,
│   │                       access.py (permissions and record scope), models.py, seed.py, worker.py ...
│   ├── tests/              workflow, notifications, access and admin, suppliers
│   ├── tools_export.py     regenerates Database/ SQL and the OpenAPI JSON
│   ├── pyproject.toml      Ruff and pytest settings
│   ├── requirements*.txt
│   └── .env.example
├── Database/
│   └── createTableStructure.sql   table structure (generated from the models)
├── FrontEnd/               React app
│   ├── src/
│   │   ├── api/            HTTP client and session handling
│   │   ├── components/     layout shell, shared widgets (pills, page card, row icons)
│   │   ├── hooks/          useLoad
│   │   ├── pages/          Login, Dashboard, Suppliers, Contracts, Admin (users, roles),
│   │   │                   Settings and Audit, Notifications
│   │   ├── App.jsx         routes
│   │   └── styles.css
│   └── .env.example
├── Resources/              design PDF (V4) and documentation
│   └── docs/               user manual (MD and PDF), MVP notes, solution design, screenshots
├── northstar-contracts-openapi.json   API contract, generated
└── README.md
```

## Run it

Needs Python 3.12+, Node 18+ and Docker (PostgreSQL and Mailpit), all on this machine.

**1. Database and mail catcher** (the table structure is also in `Database/createTableStructure.sql`)

```
docker run -d --name northstar-pg -p 5440:5432 -e POSTGRES_USER=northstar -e POSTGRES_PASSWORD=northstar -e POSTGRES_DB=northstar postgres:16
docker run -d --name northstar-mailpit -p 1025:1025 -p 8025:8025 axllent/mailpit
```

**2. Backend API** (tables and demo data are created on the first start)

```
cd BackEnd
python -m venv .venv
.venv\Scripts\pip install -r requirements-dev.txt
.venv\Scripts\python -m uvicorn app.main:app --port 8101
```

**3. Notification worker** (a separate process: daily scan at the configured time with catch-up, and email delivery with retry)

```
cd BackEnd
.venv\Scripts\python -m app.worker
```

**4. UI**

```
cd FrontEnd
npm install
npm run dev
```

| Part | Address |
|---|---|
| UI | http://localhost:5190 |
| API and interactive docs | http://localhost:8101 and http://localhost:8101/docs |
| Sent emails (Mailpit) | http://localhost:8025 |
| PostgreSQL | localhost:5440, database `northstar`, user and password `northstar` (demo values) |

**Mailpit** is a local mail catcher. The worker sends reminder and review emails to it on port 1025 and nothing leaves your machine; open http://localhost:8025 to read them. In a real deployment, point the `NORTHSTAR_SMTP_*` settings at your own mail server instead.

Quick check that everything is up: `curl http://localhost:8101/api/v1/health` returns `{"status":"ok"}`, and the UI loads at http://localhost:5190. Sign in with a demo user below.

### Settings

All settings are `NORTHSTAR_*` environment variables, or entries in `BackEnd/.env` (read by pydantic-settings).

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

The UI reads one setting, `VITE_API_URL` (default `http://localhost:8101`), from `FrontEnd/.env`. Copy `FrontEnd/.env.example` and `BackEnd/.env.example` to `.env` to change anything.

Never commit real credentials. The defaults above are throwaway demo values.

### Reset the demo data

Stop the API and the worker, then:

```
docker exec northstar-pg psql -U northstar -d northstar -c "DROP SCHEMA public CASCADE; CREATE SCHEMA public;"
```

Delete `BackEnd/storage/`, optionally clear Mailpit, and start the API again. It recreates the tables and the demo data.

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
cd BackEnd
.venv\Scripts\python -m pytest -q
.venv\Scripts\ruff check app tests
.venv\Scripts\ruff format app tests
```

117 tests. They need the PostgreSQL container but not Mailpit (SMTP is replaced by a test double). A full run takes a few minutes.

## Regenerating the exports

After changing the models or the routes, rerun the exporter from `BackEnd`; it rewrites `Database/createTableStructure.sql` and `northstar-contracts-openapi.json`:

```
.venv\Scripts\python tools_export.py
```

## Troubleshooting

| Symptom | Likely cause and fix |
|---|---|
| UI shows a network error or cannot sign in | The API is not running on port 8101, or `VITE_API_URL` points elsewhere. Check the health URL above. |
| `npm run dev` says port 5190 is in use | Another copy of the UI is running. The port is fixed on purpose; stop the other one. |
| API fails to start with a connection error | The `northstar-pg` container is not running (`docker start northstar-pg`) or the port or password differs from `NORTHSTAR_DATABASE_URL`. |
| No emails in Mailpit | The worker is not running, or the contract is not yet inside a reminder threshold. The in-app bell still works without it. |
| Old data or a schema error after pulling changes | Tables are only created, never altered. Reset the demo data (above). |
| A user cannot see a contract that others can | Record scope: the user neither owns, created, nor is assigned to it. This is intended. |
| `/docs` returns 404 | `NORTHSTAR_ENVIRONMENT` is not `local` or `staging`. |

## Known limits

No reviewer reassignment or delegation, no maker-checker on administration changes, no screen to grant access to a single contract, no login rate limit or password-change flow, no automatic job to apply a future-dated execution, no virus scanning of uploads, and no database migrations (tables are created on startup). The full list and the reasons are in [Resources/docs/MVP.md](Resources/docs/MVP.md) and [Resources/docs/SOLUTION_DESIGN.md](Resources/docs/SOLUTION_DESIGN.md).
