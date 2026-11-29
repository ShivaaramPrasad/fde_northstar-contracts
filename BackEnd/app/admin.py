"""Users, roles, permissions, general settings and the audit history. With administrative maker-checker (P1) off, a delegated admin writes directly and every change is audited."""

import json
import re

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import access, clock
from .audit import Refusal, record, refuse
from .models import ALL_RECORDS, OWN_ASSIGNED, OWN_RECORDS, AppSetting, AuditEvent, Contract, Permission, Role, RolePermission, User
from .security import hash_password

SCOPES = (ALL_RECORDS, OWN_RECORDS, OWN_ASSIGNED)
STAGES = (None, "FINANCE", "LEGAL", "FINAL")
MODULES = {
    "supplier": "Suppliers",
    "contract": "Contracts",
    "request": "Contracts",
    "task": "Contracts",
    "document": "Contracts",
    "user": "Users",
    "role": "Roles",
    "settings": "Settings",
    "delivery": "Audit History",
    "": "Access",
}


def _need(db: Session, user: User, code: str, what: str) -> None:
    if not user.can(code):
        refuse(db, user, 403, "FORBIDDEN", f"You do not have permission to {what}", details={"attempted": code})


def _stale(row, expected) -> None:
    if expected != row.row_version:
        raise Refusal(409, "STALE_VERSION", "Record changed; refresh.", {"current_row_version": row.row_version})


# ------------------------------------------------------------------ permissions and roles


def permission_catalog(db: Session, user: User) -> list[dict]:
    _need(db, user, "ROLES.VIEW", "view permissions")
    return [
        {"id": p.id, "module_code": p.module_code, "action_code": p.action_code, "code": p.code, "description": p.description}
        for p in db.scalars(select(Permission).order_by(Permission.module_code, Permission.action_code))
    ]


def role_view(r: Role, users: int = 0, with_permissions: bool = False) -> dict:
    out = {
        "id": r.id,
        "role_name": r.role_name,
        "description": r.description,
        "access_scope": r.access_scope,
        "review_stage": r.review_stage,
        "working_status": r.working_status,
        "record_status": r.record_status,
        "users": users,
        "row_version": r.row_version,
    }
    if with_permissions:
        out["permissions"] = sorted(r.permission_codes)
    return out


def list_roles(db: Session, user: User, search: str = "", scope: str = "", status: str = "") -> list[dict]:
    _need(db, user, "ROLES.VIEW", "view roles")
    out = []
    for r in db.scalars(select(Role).order_by(Role.role_name)):
        if search and search.lower() not in f"{r.role_name} {r.description}".lower() or scope and r.access_scope != scope or status and r.record_status != status:
            continue
        out.append(role_view(r, db.scalar(select(func.count()).select_from(User).where(User.role_id == r.id)) or 0))
    return out


def get_role(db: Session, user: User, role_id: int) -> Role:
    _need(db, user, "ROLES.VIEW", "view roles")
    r = db.get(Role, role_id)
    if r is None:
        raise Refusal(404, "NOT_FOUND", "Role not found")
    return r


def _set_permissions(db: Session, role: Role, codes: list[str]) -> None:
    catalog = {p.code: p for p in db.scalars(select(Permission))}
    unknown = [c for c in codes if c not in catalog]
    if unknown:
        raise Refusal(422, "VALIDATION_ERROR", f"Unsupported permission: {unknown[0]}")  # only the seeded allowlist can be granted
    role.grants = [RolePermission(role_id=role.id, permission=catalog[c], permission_id=catalog[c].id, granted_at=clock.now()) for c in sorted(set(codes))]


def _role_fields(data: dict) -> dict:
    name = (data.get("role_name") or "").strip()
    if not name:
        raise Refusal(422, "VALIDATION_ERROR", "Role name is required")
    if data.get("access_scope") not in SCOPES:
        raise Refusal(422, "VALIDATION_ERROR", "Access scope must be ALL_RECORDS, OWN_RECORDS or OWN_ASSIGNED")
    if data.get("review_stage") not in STAGES:
        raise Refusal(422, "VALIDATION_ERROR", "Review stage must be FINANCE, LEGAL, FINAL or empty")
    return {"role_name": name, "description": (data.get("description") or "").strip()[:500], "access_scope": data["access_scope"], "review_stage": data.get("review_stage")}


def create_role(db: Session, user: User, data: dict) -> Role:
    _need(db, user, "ROLES.CREATE", "create roles")
    f = _role_fields(data)
    if db.scalar(select(Role.id).where(func.lower(Role.role_name) == f["role_name"].lower())):
        raise Refusal(409, "DUPLICATE_ROLE", "A role with this name already exists")
    r = Role(**f, working_status=data.get("working_status", "ACTIVE"), record_status="AUTHORIZED")
    db.add(r)
    db.flush()
    _set_permissions(db, r, data.get("permissions") or [])
    record(
        db, user, "ROLE_CREATED", entity_type="role", entity_id=r.id, new={"role_name": r.role_name, "scope": r.access_scope, "permissions": sorted(data.get("permissions") or [])}
    )
    db.commit()
    return r


def update_role(db: Session, user: User, role_id: int, data: dict) -> Role:
    r = get_role(db, user, role_id)
    _need(db, user, "ROLES.MODIFY", "modify roles")
    _stale(r, data.get("expected_row_version"))
    f = _role_fields({**{"role_name": r.role_name, "description": r.description, "access_scope": r.access_scope, "review_stage": r.review_stage}, **data})
    if user.role_id == r.id and "permissions" in data and not {"ROLES.MODIFY", "ROLES.VIEW"} <= set(data["permissions"]):
        raise Refusal(409, "INVALID_STATE", "You cannot remove your own role-management access")
    before = {"scope": r.access_scope, "permissions": sorted(r.permission_codes), "working_status": r.working_status}
    for k, v in f.items():
        setattr(r, k, v)
    if data.get("working_status"):
        r.working_status = data["working_status"]
    if "permissions" in data:
        _set_permissions(db, r, data["permissions"])
    r.row_version += 1
    db.flush()
    record(
        db,
        user,
        "ROLE_MODIFIED",
        entity_type="role",
        entity_id=r.id,
        old=before,
        new={"scope": r.access_scope, "permissions": sorted(r.permission_codes), "working_status": r.working_status},
    )
    db.commit()
    return r


# ------------------------------------------------------------------ users


def user_view(u: User, with_permissions: bool = False) -> dict:
    out = {
        "id": u.id,
        "username": u.username,
        "full_name": u.full_name,
        "email": u.email,
        "mobile": u.mobile,
        "employee_id": u.employee_id,
        "department": u.department,
        "role_id": u.role_id,
        "role": u.role.role_name,
        "access_scope": u.role.access_scope,
        "working_status": u.working_status,
        "record_status": u.record_status,
        "force_change": u.force_change,
        "credential_setup": "DONE" if u.password_hash else "PENDING",
        "row_version": u.row_version,
    }
    if with_permissions:
        out["permissions"] = sorted(u.permissions)
    return out


def list_users(db: Session, user: User, search: str = "", working_status: str = "", record_status: str = "") -> list[dict]:
    _need(db, user, "USERS.VIEW", "view users")
    out = []
    for u in db.scalars(select(User).order_by(User.username)):
        if (
            search
            and search.lower() not in f"{u.username} {u.full_name} {u.email}".lower()
            or working_status
            and u.working_status != working_status
            or record_status
            and u.record_status != record_status
        ):
            continue
        out.append(user_view(u))
    return out


def get_user(db: Session, user: User, user_id: int) -> User:
    _need(db, user, "USERS.VIEW", "view users")
    u = db.get(User, user_id)
    if u is None:
        raise Refusal(404, "NOT_FOUND", "User not found")
    return u


def _user_fields(db: Session, data: dict, existing: User | None = None) -> dict:
    f = {k: (data.get(k) if data.get(k) is not None else (getattr(existing, k) if existing else "")) for k in ("username", "full_name", "email", "mobile", "department")}
    f = {k: (v or "").strip() for k, v in f.items()}
    if not f["username"] or not f["full_name"] or not f["email"]:
        raise Refusal(422, "VALIDATION_ERROR", "Username, full name and email are required")
    if not re.fullmatch(r"[a-z0-9._-]{3,60}", f["username"].lower()):
        raise Refusal(422, "VALIDATION_ERROR", "Username may contain letters, digits, dot, dash and underscore")
    f["username"], f["email"] = f["username"].lower(), f["email"].lower()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", f["email"]):
        raise Refusal(422, "VALIDATION_ERROR", "Email is not valid")
    emp = (data.get("employee_id") if "employee_id" in data else (existing.employee_id if existing else None)) or None
    f["employee_id"] = emp.strip() if emp else None
    for field, value, label in (("username", f["username"], "username"), ("email", f["email"], "email"), ("employee_id", f["employee_id"], "employee ID")):
        if value is None:
            continue
        other = db.scalar(select(User).where(getattr(User, field) == value))
        if other is not None and (existing is None or other.id != existing.id):
            raise Refusal(409, "DUPLICATE_USER", f"This {label} is already in use")
    role = db.get(Role, data.get("role_id") or (existing.role_id if existing else None))
    if role is None or role.working_status != "ACTIVE":
        raise Refusal(422, "VALIDATION_ERROR", "Choose an active role")
    f["role_id"] = role.id
    return f


def create_user(db: Session, user: User, data: dict) -> User:
    _need(db, user, "USERS.CREATE", "create users")
    f = _user_fields(db, data)
    pw = data.get("temporary_password")
    if pw is not None and (not isinstance(pw, str) or len(pw) < 10):
        raise Refusal(422, "VALIDATION_ERROR", "A temporary password needs at least 10 characters")
    u = User(
        **f, password_hash=hash_password(pw) if pw else None, force_change=bool(data.get("force_password_change", True)), working_status="INACTIVE", record_status="AUTHORIZED"
    )
    db.add(u)
    db.flush()
    record(db, user, "USER_CREATED", entity_type="user", entity_id=u.id, new={**f, "credential_setup": "DONE" if pw else "PENDING"})  # the secret never reaches the audit trail
    db.commit()
    return u


def update_user(db: Session, user: User, user_id: int, data: dict) -> User:
    u = get_user(db, user, user_id)
    _need(db, user, "USERS.MODIFY", "modify users")
    _stale(u, data.get("expected_row_version"))
    f = _user_fields(db, data, u)
    if u.id == user.id and f["role_id"] != u.role_id:
        raise Refusal(409, "INVALID_STATE", "You cannot change your own role")
    before = {k: getattr(u, k) for k in f}
    for k, v in f.items():
        setattr(u, k, v)
    u.row_version += 1
    db.flush()
    changed = {k: v for k, v in f.items() if before[k] != v}
    record(db, user, "USER_MODIFIED", entity_type="user", entity_id=u.id, old={k: before[k] for k in changed}, new=changed)
    db.commit()
    return u


def set_user_status(db: Session, user: User, user_id: int, active: bool) -> User:
    u = get_user(db, user, user_id)
    _need(db, user, "USERS.MODIFY", "change user status")
    if u.id == user.id:
        raise Refusal(409, "INVALID_STATE", "You cannot deactivate your own account")
    if active:
        if u.password_hash is None:
            raise Refusal(409, "INVALID_STATE", "Credential setup is pending; the account cannot be activated yet")
        if u.role.working_status != "ACTIVE":
            raise Refusal(409, "INVALID_STATE", "The account's role is not active")
    u.working_status = "ACTIVE" if active else "INACTIVE"
    u.row_version += 1
    record(db, user, "USER_ACTIVATED" if active else "USER_DEACTIVATED", entity_type="user", entity_id=u.id)
    db.commit()  # the very next request from this user is refused: the token is re-checked against the database each time
    return u


# ------------------------------------------------------------------ general settings (allowlisted)

DEFAULTS = {
    "alert_window_days": 30,
    "business_timezone": "Asia/Kolkata",
    "default_renewal_type": "MANUAL",
    "allowed_file_types": ["PDF", "DOCX"],
    "max_file_size_mb": 10,
    "session_timeout_minutes": 30,
    "admin_maker_checker": "P1 (off)",
    "self_approval": "Always denied",
    "approval_routing": "Finance + Legal then final",
    "auto_renew_execution": "Disabled",
}
EDITABLE = {"alert_window_days", "default_renewal_type"}


def get_settings(db: Session, user: User) -> dict:
    _need(db, user, "SETTINGS.VIEW", "view settings")
    stored = {s.key: json.loads(s.value) for s in db.scalars(select(AppSetting))}
    return {**DEFAULTS, **{k: v for k, v in stored.items() if k in DEFAULTS}, "editable": sorted(EDITABLE)}


def put_settings(db: Session, user: User, data: dict) -> dict:
    _need(db, user, "SETTINGS.MODIFY", "change settings")
    bad = [k for k in data if k not in EDITABLE and k != "expected_row_version"]
    if bad:
        raise Refusal(422, "VALIDATION_ERROR", f"Setting '{bad[0]}' is not editable")
    if "alert_window_days" in data and (not isinstance(data["alert_window_days"], int) or not 1 <= data["alert_window_days"] <= 365):
        raise Refusal(422, "VALIDATION_ERROR", "Alert window must be 1 to 365 days")
    if "default_renewal_type" in data and data["default_renewal_type"] not in ("MANUAL", "RENEW_REVISED", "RENEW_SAME"):
        raise Refusal(422, "VALIDATION_ERROR", "Unknown renewal type")
    before = get_settings(db, user)
    for k in EDITABLE & set(data):
        row = db.get(AppSetting, k)
        if row is None:
            db.add(AppSetting(key=k, value=json.dumps(data[k]), updated_by=user.id, updated_at=clock.now()))
        else:
            row.value, row.updated_by, row.updated_at, row.row_version = json.dumps(data[k]), user.id, clock.now(), row.row_version + 1
    db.flush()
    record(db, user, "SETTINGS_UPDATED", entity_type="settings", old={k: before[k] for k in data if k in before}, new={k: data[k] for k in data if k in EDITABLE})
    db.commit()
    return get_settings(db, user)


# ------------------------------------------------------------------ audit history


def audit_view(e: AuditEvent, ref: str | None, with_values: bool = True) -> dict:
    out = {
        "id": e.id,
        "at": e.at.isoformat(),
        "actor": e.actor_name,
        "module": MODULES.get(e.entity_type, "Access"),
        "entity_type": e.entity_type,
        "entity_id": e.entity_id,
        "contract": ref,
        "request_id": e.request_id,
        "action": e.action,
        "correlation_id": e.correlation_id,
        "details": json.loads(e.details or "{}"),
    }
    if with_values:
        out["old_value"] = json.loads(e.old_value) if e.old_value else None
        out["new_value"] = json.loads(e.new_value) if e.new_value else None
    return out


def audit_events(db: Session, user: User, search: str = "", module: str = "", action: str = "", contract_id: int | None = None, limit: int = 100) -> list[dict]:
    """Scoped to source records: contract events only for contracts the reader may see; other events only for an all-records reader."""
    _need(db, user, "AUDIT_HISTORY.VIEW", "read the audit history")
    stmt = select(AuditEvent, Contract.contract_code).join(Contract, AuditEvent.contract_id == Contract.id, isouter=True).order_by(AuditEvent.id.desc())
    if contract_id is not None:
        stmt = stmt.where(AuditEvent.contract_id == contract_id)
    if action:
        stmt = stmt.where(AuditEvent.action == action)
    out = []
    q = search.strip().lower()
    for e, ref in db.execute(stmt.limit(limit * 6)):
        if MODULES.get(e.entity_type, "Access") != module and module:
            continue
        if q and q not in f"{e.actor_name} {ref or ''} {e.entity_id or ''} {e.action}".lower():
            continue
        if e.contract_id is not None:
            if not user.can("CONTRACTS.VIEW") or not access.can_view_contract(db, user, db.get(Contract, e.contract_id)):
                continue
        elif access.scope(user) != ALL_RECORDS:
            continue
        out.append(audit_view(e, ref))
        if len(out) >= limit:
            break
    return out
