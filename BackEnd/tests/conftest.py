import os
import tempfile

# must be set before the app is imported: tests use their own database, storage and a fixed "today"
os.environ["NORTHSTAR_DATABASE_URL"] = os.getenv("NORTHSTAR_TEST_DATABASE_URL", "postgresql+pg8000://northstar:northstar@localhost:5440/northstar_test")
os.environ["NORTHSTAR_TODAY"] = "2026-11-28"
os.environ["NORTHSTAR_SEED_PASSWORD"] = "Test#Password1"
os.environ["NORTHSTAR_SEED_WORKFLOW"] = "false"
os.environ["NORTHSTAR_EMBED_WORKER"] = "false"
os.environ["NORTHSTAR_STORAGE_DIR"] = tempfile.mkdtemp(prefix="northstar-test-")

from datetime import date, timedelta  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.db import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Permission, Role, RolePermission, User  # noqa: E402
from app.security import hash_password  # noqa: E402
from app.seed import seed_if_empty  # noqa: E402

PASSWORD = "Test#Password1"
PDF = b"%PDF-1.4\n% test document\n%%EOF\n"
TODAY = date(2026, 11, 28)


class Api:
    """A signed-in-as-anyone test client. Tokens are fetched once per user per test."""

    def __init__(self, client: TestClient):
        self.client = client
        self._tokens: dict[str, str] = {}
        self._ids: dict[str, int] = {}

    def token(self, username: str) -> str:
        if username not in self._tokens:
            r = self.client.post("/api/v1/auth/login", json={"username": username, "password": PASSWORD})
            assert r.status_code == 200, r.text
            self._tokens[username] = r.json()["access_token"]
        return self._tokens[username]

    def call(self, method: str, path: str, user: str | None = None, **kw):
        headers = {"Authorization": f"Bearer {self.token(user)}"} if user else {}
        return self.client.request(method, "/api/v1" + path, headers=headers, **kw)

    def get(self, path, user=None, **kw):
        return self.call("GET", path, user, **kw)

    def post(self, path, user=None, **kw):
        return self.call("POST", path, user, **kw)

    def put(self, path, user=None, **kw):
        return self.call("PUT", path, user, **kw)

    def delete(self, path, user=None, **kw):
        return self.call("DELETE", path, user, **kw)

    # -- lookups
    def cid(self, code: str) -> int:
        if code not in self._ids:
            for c in self.get("/contracts?size=200", "auditor01").json()["items"]:
                self._ids[c["contract_code"]] = c["id"]
        return self._ids[code]

    def contract(self, code: str, user: str = "auditor01") -> dict:
        r = self.get(f"/contracts/{self.cid(code)}", user)
        assert r.status_code == 200, r.text
        return r.json()

    def uid(self, username: str) -> int:
        return next(u["id"] for u in self.get("/users", "admin.maker").json()["items"] if u["username"] == username)

    # -- documents and requests
    def upload(self, code: str, user: str = "procurement01", name: str = "agreement.pdf", doc_type: str = "AGREEMENT", content: bytes = PDF):
        return self.post(f"/contracts/{self.cid(code)}/documents", user, files={"file": (name, content, "application/pdf")}, data={"document_type": doc_type, "title": name})

    def renewal_proposal(self, code: str, **over) -> dict:
        e = self.contract(code)["effective"]
        exp = date.fromisoformat(e["expiry_date"])
        p = {k: e[k] for k in ("title", "type", "reference", "owner_id", "currency", "renewal_type", "notice_days")}
        p.update(start_date=(exp + timedelta(days=1)).isoformat(), expiry_date=(exp + timedelta(days=366)).isoformat(), value="2600000.00")
        p.update(over)
        return p

    def draft(self, code: str, user: str = "procurement01", type: str = "RENEWAL", with_document: bool = True, **over):
        """Creates a typed draft request on an effective contract. Returns the response."""
        if type == "RENEWAL":
            proposal = self.renewal_proposal(code, **over)
        else:
            e = self.contract(code)["effective"]
            proposal = {k: e[k] for k in ("title", "type", "reference", "owner_id", "start_date", "expiry_date", "value", "currency", "renewal_type", "notice_days")}
            proposal.update(over)
        if with_document:
            proposal["agreement_version_id"] = self.upload(code, user).json()["version_id"]
        return self.post(f"/contracts/{self.cid(code)}/requests", user, json={"type": type, "reason": "Test reason", "proposal": proposal})

    def submit(self, code: str, user: str = "procurement01", type: str = "RENEWAL", **over) -> dict:
        r = self.draft(code, user, type, **over)
        assert r.status_code == 201, r.text
        req = r.json()
        i = self.post(f"/contract-requests/{req['id']}/initiate", user, json={"expected_row_version": req["row_version"]})
        assert i.status_code == 200, i.text
        return self.request(req["id"])

    def request(self, request_id: int, user: str = "auditor01") -> dict:
        r = self.get(f"/contract-requests/{request_id}", user)
        assert r.status_code == 200, r.text
        return r.json()

    def task(self, req: dict, stage: str) -> dict:
        return next(t for t in req["revisions"][-1]["tasks"] if t["stage"] == stage)

    def decide(self, task_id: int, user: str, action: str = "APPROVE", remarks: str = "", **kw):
        return self.post(f"/approval-tasks/{task_id}/decision", user, json={"action": action, "remarks": remarks, **kw})

    def authorize(self, req: dict) -> dict:
        """Finance and Legal approve, then the final step: returns the request."""
        for stage in ("FINANCE", "LEGAL"):
            t = self.task(self.request(req["id"]), stage)
            r = self.decide(t["id"], t["assignee"])
            assert r.status_code == 200, r.text
        t = self.task(self.request(req["id"]), "FINAL")
        r = self.decide(t["id"], t["assignee"])
        assert r.status_code == 200, r.text
        return self.request(req["id"])

    def audit_actions(self, code: str | None = None, user: str = "auditor01") -> list[str]:
        suffix = f"&contract_id={self.cid(code)}" if code else ""
        r = self.get(f"/audit?limit=500{suffix}", user)
        assert r.status_code == 200, r.text
        return [e["action"] for e in r.json()["items"]]


def scan(on: date | None = None) -> dict:
    from app import notify

    with SessionLocal() as db:
        return notify.scan(db, on)


def deliver(sender, now=None) -> dict:
    from app import notify

    with SessionLocal() as db:
        return notify.deliver_due(db, sender, now)


@pytest.fixture()
def api():
    with engine.begin() as conn:  # a clean slate even if an older schema left tables behind
        conn.execute(text("DROP SCHEMA public CASCADE"))
        conn.execute(text("CREATE SCHEMA public"))
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        seed_if_empty(db, workflow=False)
    with TestClient(app) as client:
        yield Api(client)


@pytest.fixture()
def add_user():
    """Adds a user directly in the database with a new role holding the given permissions."""

    def _add(username: str, role_name: str, perms: list[str], scope: str = "ALL_RECORDS", stage: str | None = None) -> None:
        with SessionLocal() as db:
            role = Role(role_name=role_name, access_scope=scope, review_stage=stage)
            db.add(role)
            db.flush()
            from sqlalchemy import select

            for code in perms:
                m, a = code.split(".")
                p = db.scalar(select(Permission).where(Permission.module_code == m, Permission.action_code == a))
                db.add(RolePermission(role_id=role.id, permission_id=p.id, granted_at=app_now()))
            db.add(
                User(
                    username=username,
                    full_name=username.title(),
                    email=f"{username}@northstar.example",
                    role_id=role.id,
                    password_hash=hash_password(PASSWORD),
                    working_status="ACTIVE",
                )
            )
            db.commit()

    return _add


def app_now():
    from app import clock

    return clock.now()
