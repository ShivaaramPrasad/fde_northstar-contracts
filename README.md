# fde_northstar-contracts

Northstar supplier contract **renewal MVP** (FDE Week 8): a Procurement officer finds contracts close to their
notice deadline, raises a renewal request, Finance and Legal review it in parallel, an approver makes the final
decision, and every step is audited. All data is synthetic.

| Folder | What it is |
|---|---|
| [`northstar_api/`](northstar_api) | FastAPI + PostgreSQL backend: 15 endpoints, scoped access, approval state machine, audit trail, 17 tests |
| [`northstar_ui/`](northstar_ui) | React + TypeScript (Vite) front end: due-renewals runway, contract detail, renewal form, reviews, history |
| [`docs/`](docs) | Design artifacts (V0 implemented, V1 adds department-based access), discovery notes |

## Quick start

Prerequisites: Python 3.12+, Node 20+, a running PostgreSQL (for example in Docker on port 5432).

```powershell
# 1. Configuration
copy .env.example .env          # then edit POSTGRES_SERVER_URL and JWT_SECRET

# 2. API (terminal 1)
python -m venv .venv
.\.venv\Scripts\Activate.ps1
cd northstar_api
pip install -r requirements.txt
python -m scripts.init_db       # creates the database, schema "northstar", seed data and demo PDFs
uvicorn app.main:app --reload --port 8000      # Swagger: http://localhost:8000/docs

# 3. UI (terminal 2)
cd northstar_ui
npm install
npm run dev                     # http://localhost:5173
```

Sign in with a demo account button (password for all synthetic users: `Northstar@123`).

## Tests

```powershell
cd northstar_api
python -m pytest                # resets the "northstar" schema before each test
```

## Design documents

- [`docs/Northstar_Renewal_Design_Artifacts_V0.pdf`](docs/Northstar_Renewal_Design_Artifacts_V0.pdf): architecture, ER diagram,
  API design. **This is the version the code implements.**
- [`docs/Northstar_Renewal_Design_Artifacts_V1.pdf`](docs/Northstar_Renewal_Design_Artifacts_V1.pdf): adds department-based
  access control (departments, access grants, `visible_contract_ids()`). Not implemented yet.
- [`docs/discovery/`](docs/discovery): discovery questions, current-state understanding and candidate MVP.

More detail, including a step-by-step manual test plan, is in each folder's README.
