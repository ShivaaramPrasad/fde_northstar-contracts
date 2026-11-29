"""Authentication, users, roles, settings, audit history and the dashboard."""

from sqlalchemy import select

from app.db import SessionLocal
from app.models import AuditEvent, Role, User
from tests.conftest import PASSWORD


def login(api, username, password=PASSWORD):
    return api.client.post("/api/v1/auth/login", json={"username": username, "password": password})


# ---------------------------------------------------------------- sign-in


def test_login_returns_token_role_and_scope(api):
    r = login(api, "procurement01")
    body = r.json()
    assert r.status_code == 200 and body["token_type"] == "bearer" and body["expires_in"] == 1800
    assert body["user"]["role"] == "Procurement Officer" and body["user"]["access_scope"] == "OWN_ASSIGNED" and "CONTRACTS.INITIATE" in body["user"]["permissions"]


def test_login_failures_look_the_same_and_are_audited(api):
    wrong_pw, wrong_user = login(api, "procurement01", "nope"), login(api, "ghost")
    assert wrong_pw.status_code == wrong_user.status_code == 401 and wrong_pw.json() == wrong_user.json()
    assert "LOGIN_FAILED" in api.audit_actions(user="auditor01")


def test_account_not_yet_activated_cannot_sign_in(api):
    assert login(api, "legal03").status_code == 401


def test_every_route_needs_a_token(api):
    for path in ("/auth/me", "/dashboard/summary", "/suppliers", "/contracts", "/users", "/roles", "/audit", "/settings", "/notifications"):
        assert api.get(path).status_code == 401, path
    assert api.client.get("/api/v1/auth/me", headers={"Authorization": "Bearer garbage"}).status_code == 401


def test_role_comes_from_the_database_not_the_token(api):
    tok = api.token("procurement01")
    with SessionLocal() as db:
        u = db.scalar(select(User).where(User.username == "procurement01"))
        u.role_id = db.scalar(select(Role.id).where(Role.role_name == "Auditor"))
        db.commit()
    r = api.client.post("/api/v1/suppliers", headers={"Authorization": f"Bearer {tok}"}, json={})
    assert r.status_code == 403  # the old token does not keep the old permissions


# ---------------------------------------------------------------- users

NEW_USER = {
    "username": "ops01",
    "full_name": "Ops One",
    "email": "ops01@example.com",
    "mobile": "+91 90000 00009",
    "employee_id": "EMP-9",
    "department": "Procurement",
    "force_password_change": True,
}


def role_id(api, name):
    return next(r["id"] for r in api.get("/roles", "admin.maker").json()["items"] if r["role_name"] == name)


def test_create_user_is_inactive_until_credentials_and_activation(api):
    r = api.post("/users", "admin.maker", json={**NEW_USER, "role_id": role_id(api, "Procurement Officer")})
    assert r.status_code == 201 and r.json()["working_status"] == "INACTIVE" and r.json()["credential_setup"] == "PENDING"
    uid = r.json()["id"]
    assert api.post(f"/users/{uid}/activate", "admin.maker").status_code == 409  # no credential yet
    assert login(api, "ops01").status_code == 401


def test_user_with_temporary_password_can_be_activated_and_the_secret_is_never_audited(api):
    r = api.post("/users", "admin.maker", json={**NEW_USER, "role_id": role_id(api, "Procurement Officer"), "temporary_password": "Temp#Secret99"})
    uid = r.json()["id"]
    assert r.json()["credential_setup"] == "DONE"
    assert api.post(f"/users/{uid}/activate", "admin.maker").status_code == 200
    assert login(api, "ops01", "Temp#Secret99").status_code == 200
    with SessionLocal() as db:
        dump = " ".join(f"{e.details} {e.old_value} {e.new_value}" for e in db.scalars(select(AuditEvent)))
    assert "Temp#Secret99" not in dump and "scrypt$" not in dump


def test_user_validation_and_duplicates(api):
    rid = role_id(api, "Procurement Officer")
    assert api.post("/users", "admin.maker", json={**NEW_USER, "role_id": rid, "username": "procurement01"}).status_code == 409
    assert api.post("/users", "admin.maker", json={**NEW_USER, "role_id": rid, "email": "procurement01@northstar.example"}).status_code == 409
    assert api.post("/users", "admin.maker", json={**NEW_USER, "role_id": rid, "email": "bad"}).status_code == 422
    assert api.post("/users", "admin.maker", json={**NEW_USER, "role_id": 99999}).status_code == 422
    assert api.post("/users", "admin.maker", json={**NEW_USER, "role_id": rid, "temporary_password": "short"}).status_code == 422


def test_deactivation_takes_effect_on_the_very_next_request(api):
    assert api.get("/auth/me", "finance01").status_code == 200
    assert api.post(f"/users/{api.uid('finance01')}/deactivate", "admin.maker").status_code == 200
    assert api.get("/auth/me", "finance01").status_code == 401  # same token, refused at once
    assert login(api, "finance01").status_code == 401
    assert api.post(f"/users/{api.uid('finance01')}/activate", "admin.maker").status_code == 200
    assert api.get("/auth/me", "finance01").status_code == 200


def test_admin_cannot_deactivate_or_re_role_themselves(api):
    me = api.uid("admin.maker")
    assert api.post(f"/users/{me}/deactivate", "admin.maker").status_code == 409
    cur = api.get(f"/users/{me}", "admin.maker").json()
    r = api.put(f"/users/{me}", "admin.maker", json={"expected_row_version": cur["row_version"], "role_id": role_id(api, "Auditor")})
    assert r.status_code == 409


def test_user_update_uses_row_version_and_audits_the_change(api):
    uid = api.uid("finance02")
    cur = api.get(f"/users/{uid}", "admin.maker").json()
    ok = api.put(f"/users/{uid}", "admin.maker", json={"expected_row_version": cur["row_version"], "department": "Treasury"})
    assert ok.status_code == 200 and ok.json()["department"] == "Treasury"
    assert api.put(f"/users/{uid}", "admin.maker", json={"expected_row_version": cur["row_version"], "department": "X"}).status_code == 409
    ev = api.get("/audit?action=USER_MODIFIED", "admin.maker").json()["items"][0]
    assert ev["old_value"] == {"department": "Finance"} and ev["new_value"] == {"department": "Treasury"}


def test_users_and_roles_screens_need_their_own_permissions(api):
    for user in ("procurement01", "finance01", "auditor01"):
        assert api.get("/users", user).status_code == 403 and api.get("/roles", user).status_code == 403
    assert api.get("/users?search=finance", "admin.maker").json()["items"]
    assert api.get("/users?working_status=INACTIVE", "admin.maker").json()["items"][0]["username"] == "legal03"


# ---------------------------------------------------------------- roles and permissions


def test_permission_catalog_and_role_detail(api):
    cat = api.get("/permissions", "admin.maker").json()["items"]
    assert {"CONTRACTS.AUTHORIZE", "SETTINGS.MODIFY", "NOTIFICATION_DELIVERY.RETRY"} <= {p["code"] for p in cat}
    r = api.get(f"/roles/{role_id(api, 'Procurement Officer')}", "admin.maker").json()
    assert r["access_scope"] == "OWN_ASSIGNED" and "CONTRACTS.RENEW" in r["permissions"] and "CONTRACTS.AUTHORIZE" not in r["permissions"]


def test_create_role_rejects_unsupported_permissions_and_duplicates(api):
    body = {"role_name": "Read Only", "description": "x", "access_scope": "OWN_RECORDS", "permissions": ["CONTRACTS.VIEW"]}
    assert api.post("/roles", "admin.maker", json=body).status_code == 201
    assert api.post("/roles", "admin.maker", json=body).status_code == 409
    assert api.post("/roles", "admin.maker", json={**body, "role_name": "Bad", "permissions": ["CONTRACTS.TELEPORT"]}).status_code == 422
    assert api.post("/roles", "admin.maker", json={**body, "role_name": "Bad2", "access_scope": "EVERYTHING"}).status_code == 422


def test_role_change_is_effective_immediately_and_audited(api):
    rid = role_id(api, "Auditor")
    cur = api.get(f"/roles/{rid}", "admin.maker").json()
    assert api.get("/audit", "auditor01").status_code == 200
    r = api.put(f"/roles/{rid}", "admin.maker", json={"expected_row_version": cur["row_version"], "permissions": [p for p in cur["permissions"] if p != "AUDIT_HISTORY.VIEW"]})
    assert r.status_code == 200 and "AUDIT_HISTORY.VIEW" not in r.json()["permissions"]
    assert api.get("/audit", "auditor01").status_code == 403  # removed grant, same session
    ev = api.get("/audit?action=ROLE_MODIFIED", "admin.maker").json()["items"][0]
    assert "AUDIT_HISTORY.VIEW" in ev["old_value"]["permissions"] and "AUDIT_HISTORY.VIEW" not in ev["new_value"]["permissions"]
    assert api.put(f"/roles/{rid}", "admin.maker", json={"expected_row_version": cur["row_version"]}).status_code == 409


def test_a_role_cannot_lock_itself_out_of_role_management(api):
    rid = role_id(api, "Administrator")
    cur = api.get(f"/roles/{rid}", "admin.maker").json()
    r = api.put(f"/roles/{rid}", "admin.maker", json={"expected_row_version": cur["row_version"], "permissions": ["DASHBOARD.VIEW"]})
    assert r.status_code == 409


def test_deactivating_a_role_blocks_its_users(api):
    api.token("legal01")  # signed in before the role is switched off
    rid = role_id(api, "Legal Reviewer")
    cur = api.get(f"/roles/{rid}", "admin.maker").json()
    assert api.put(f"/roles/{rid}", "admin.maker", json={"expected_row_version": cur["row_version"], "working_status": "INACTIVE"}).status_code == 200
    assert api.get("/auth/me", "legal01").status_code == 401 and login(api, "legal01").status_code == 401


def test_authorize_permission_alone_does_not_make_someone_a_reviewer(api, add_user):
    add_user("rogue01", "Rogue", ["CONTRACTS.VIEW", "CONTRACTS.AUTHORIZE"], stage=None)
    req = api.submit("CTR-004")
    fin = api.task(req, "FINANCE")
    assert api.decide(fin["id"], "rogue01").status_code in (403, 404)


# ---------------------------------------------------------------- audit history


def test_audit_history_is_scoped_by_permission_and_source_record(api):
    api.submit("CTR-004")
    assert api.get("/audit", "finance02").status_code == 403  # no AUDIT_HISTORY.VIEW grant
    admin_events = api.get("/audit?limit=500", "admin.maker").json()["items"]
    assert not any(e["contract"] for e in admin_events)  # the administrator has no contract access, so no contract events either
    auditor = api.get("/audit?limit=500", "auditor01").json()["items"]
    assert any(e["contract"] == "CTR-004" for e in auditor)


def test_audit_filters_and_secrets_stay_out(api):
    api.submit("CTR-004")
    only = api.get("/audit?module=Contracts&limit=200", "auditor01").json()["items"]
    assert only and all(e["module"] == "Contracts" for e in only)
    assert all(e["action"] == "LOGIN" for e in api.get("/audit?action=LOGIN", "auditor01").json()["items"])
    assert api.get("/audit?search=nobody-here", "auditor01").json()["items"] == []
    row = only[0]
    assert {"at", "actor", "module", "action", "old_value", "new_value", "correlation_id"} <= set(row)


def test_audit_events_are_append_only_through_the_api(api):
    for method in ("put", "delete", "post"):
        assert getattr(api, method)("/audit/1", "auditor01").status_code in (404, 405)


# ---------------------------------------------------------------- settings and dashboard


def test_settings_read_and_allowlisted_edit(api):
    s = api.get("/settings", "admin.maker").json()
    assert s["max_file_size_mb"] == 10 and s["self_approval"] == "Always denied" and s["business_timezone"] == "Asia/Kolkata"
    assert api.put("/settings", "admin.maker", json={"alert_window_days": 45}).json()["alert_window_days"] == 45
    assert api.put("/settings", "admin.maker", json={"self_approval": "Allowed"}).status_code == 422  # not an editable setting
    assert api.put("/settings", "admin.maker", json={"alert_window_days": 0}).status_code == 422
    assert api.put("/settings", "procurement01", json={"alert_window_days": 10}).status_code == 403
    assert api.get("/settings", "procurement01").status_code == 403


def test_dashboard_counts_are_scoped(api):
    d = api.get("/dashboard/summary?window_days=30", "procurement01").json()
    assert d["as_of"] == "2026-11-28" and d["active_contracts"] == 3 and d["due_renewals"] == 1 and d["overdue_notices"] == 1  # CTR-001 due, CTR-003 overdue
    assert [u["contract_code"] for u in d["upcoming"]] == ["CTR-003", "CTR-001"] and d["upcoming"][0]["indicator"] == "OVERDUE"
    all_ = api.get("/dashboard/summary", "auditor01").json()
    assert all_["active_contracts"] == 5 and all_["active_suppliers"] == 6 and all_["due_renewals"] == 2 and all_["overdue_notices"] == 1
    assert api.get("/dashboard/summary", "finance01").json()["active_contracts"] == 0  # nothing assigned yet


def test_lookups_expose_only_visible_suppliers(api):
    lk = api.get("/lookups", "procurement02").json()
    assert "Apex IT Services Pvt. Ltd." not in [s["legal_name"] for s in lk["suppliers"]] and "MSA" in lk["contract_types"]
