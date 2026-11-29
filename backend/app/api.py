"""REST API under /api/v1. Every route except login needs a Bearer token; services re-check permission and record scope on every call."""
from typing import Any

from fastapi import APIRouter, Depends, File, Form, Query, Response, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import admin, contracts, notify, suppliers
from .audit import Refusal, record
from .config import settings
from .db import get_db
from .models import User
from .security import current_user, make_token, verify_password

router = APIRouter(prefix="/api/v1")


class Loose(BaseModel):
    """Bodies are validated field by field in the services (clear 422 messages), so the models only fix the shape."""
    model_config = {"extra": "allow"}


class LoginIn(BaseModel):
    username: str = Field(max_length=60)
    password: str = Field(max_length=200)


class DecisionIn(BaseModel):
    action: str = Field(max_length=10)
    remarks: str | None = Field(default=None, max_length=1000)
    expected_revision: int | None = None
    expected_row_version: int | None = None
    idempotency_key: str | None = Field(default=None, max_length=80)


class InitiateIn(BaseModel):
    expected_row_version: int


@router.get("/health")
def health():
    return {"status": "ok"}


# ---------------------------------------------------------------- auth

@router.post("/auth/login")
def login(body: LoginIn, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.username == body.username.strip().lower()))
    if user is None or not user.active or not verify_password(body.password, user.password_hash or ""):
        # same answer for a wrong user, a wrong password and an inactive account; the attempt stays in the audit trail
        record(db, None, "LOGIN_FAILED", details={"username": body.username[:60]}, actor_name=body.username[:60] or "anonymous")
        db.commit()
        raise Refusal(401, "UNAUTHENTICATED", "Invalid username or password")
    record(db, user, "LOGIN", entity_type="user", entity_id=user.id)
    db.commit()
    return {"access_token": make_token(user), "token_type": "bearer", "expires_in": settings.jwt_minutes * 60, "user": admin.user_view(user, True)}


@router.get("/auth/me")
def me(user: User = Depends(current_user)):
    return admin.user_view(user, True)


@router.get("/dashboard/summary")
def dashboard(window_days: int = Query(30, ge=1, le=365), db: Session = Depends(get_db), user: User = Depends(current_user)):
    if not user.can("DASHBOARD.VIEW"):
        raise Refusal(403, "FORBIDDEN", "You do not have permission to view the dashboard")
    return contracts.dashboard(db, user, window_days)


# ---------------------------------------------------------------- suppliers

@router.get("/suppliers")
def list_suppliers(search: str = Query("", max_length=100), category: str = "", status: str = "", page: int = Query(1, ge=1), size: int = Query(20, ge=1, le=100),
                   db: Session = Depends(get_db), user: User = Depends(current_user)):
    return suppliers.list_suppliers(db, user, search, category, status, page, size)


@router.post("/suppliers/check")
def check_supplier(body: Loose, db: Session = Depends(get_db), user: User = Depends(current_user)):
    d = body.model_dump()
    return suppliers.check(db, user, d, d.get("exclude_id"))


@router.post("/suppliers", status_code=201)
def create_supplier(body: Loose, db: Session = Depends(get_db), user: User = Depends(current_user)):
    d = body.model_dump()
    s, warnings = suppliers.create(db, user, d, bool(d.get("duplicate_warning_ack")))
    return {"id": s.id, "supplier_code": s.supplier_code, "working_status": s.working_status, "row_version": s.row_version, "warnings": warnings}


@router.get("/suppliers/{supplier_id}")
def get_supplier(supplier_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    s = suppliers.get_supplier(db, user, supplier_id)
    linked = suppliers.supplier_contracts(db, user, s)
    return {**suppliers.view(s, len(linked)), "contracts": [contracts.summary(db, user, c) for c in linked]}


@router.put("/suppliers/{supplier_id}")
def update_supplier(supplier_id: int, body: Loose, db: Session = Depends(get_db), user: User = Depends(current_user)):
    d = body.model_dump()
    s = suppliers.update(db, user, supplier_id, d, bool(d.get("duplicate_warning_ack")))
    return {"id": s.id, "row_version": s.row_version, "working_status": s.working_status}


@router.post("/suppliers/{supplier_id}/deactivate")
def deactivate_supplier(supplier_id: int, body: InitiateIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    s = suppliers.deactivate(db, user, supplier_id, body.expected_row_version)
    return {"id": s.id, "row_version": s.row_version, "working_status": s.working_status}


# ---------------------------------------------------------------- contracts, documents, requests

@router.get("/contracts")
def list_contracts(search: str = Query("", max_length=100), working_status: str = "", record_status: str = "", type: str = "", due: bool = False, my_reviews: bool = False,
                   supplier_id: int | None = None, page: int = Query(1, ge=1), size: int = Query(50, ge=1, le=200), db: Session = Depends(get_db), user: User = Depends(current_user)):
    return contracts.list_contracts(db, user, search, working_status, record_status, type, due, my_reviews, supplier_id, page, size)


@router.post("/contracts", status_code=201)
def create_contract(body: Loose, db: Session = Depends(get_db), user: User = Depends(current_user)):
    c, req = contracts.create_contract(db, user, body.model_dump())
    return {"id": c.id, "contract_code": c.contract_code, "working_status": c.working_status,
            "request": {"id": req.id, "type": req.type, "status": req.status, "row_version": req.row_version}}


@router.get("/contracts/{contract_id}")
def get_contract(contract_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return contracts.detail(db, user, contracts.visible_contract(db, user, contract_id))


@router.get("/contracts/{contract_id}/documents")
def list_documents(contract_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return {"items": contracts.list_documents(db, user, contract_id)}


@router.post("/contracts/{contract_id}/documents", status_code=201)
async def upload_document(contract_id: int, file: UploadFile = File(...), document_type: str = Form("AGREEMENT"), title: str = Form(""), document_id: int | None = Form(None),
                          db: Session = Depends(get_db), user: User = Depends(current_user)):
    data = await file.read(settings.max_upload_mb * 1024 * 1024 + 1)
    v = contracts.upload_document(db, user, contract_id, file.filename or "upload", data, document_type, title, document_id)
    return {"document_id": v.document_id, "version_id": v.id, "version_no": v.version_no, "file_name": v.file_name, "sha256": v.sha256}


@router.get("/documents/versions/{version_id}/content")
def download_document(version_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    v, data = contracts.download(db, user, version_id)
    return Response(content=data, media_type=v.mime_type, headers={"Content-Disposition": f'attachment; filename="{v.file_name}"', "X-Content-Type-Options": "nosniff"})


@router.get("/contracts/{contract_id}/requests")
def contract_requests(contract_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    c = contracts.visible_contract(db, user, contract_id)
    return {"items": [contracts.request_view(db, user, r) for r in reversed(c.requests) if r.status != "DISCARDED"]}


@router.post("/contracts/{contract_id}/requests", status_code=201)
def create_request(contract_id: int, body: Loose, db: Session = Depends(get_db), user: User = Depends(current_user)):
    d = body.model_dump()
    req = contracts.create_request(db, user, contract_id, str(d.get("type", "")).upper(), d.get("reason") or "", d.get("proposal") or {})
    return {"id": req.id, "request_code": req.request_code, "contract_id": contract_id, "type": req.type, "status": req.status, "current_revision": 1, "row_version": req.row_version}


@router.get("/contract-requests/{request_id}")
def get_request(request_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return contracts.request_view(db, user, contracts.get_request(db, user, request_id))


@router.put("/contract-requests/{request_id}")
def update_request(request_id: int, body: Loose, db: Session = Depends(get_db), user: User = Depends(current_user)):
    req = contracts.update_request(db, user, request_id, body.model_dump())
    return {"id": req.id, "status": req.status, "current_revision": req.current_revision.revision_no, "row_version": req.row_version}


@router.delete("/contract-requests/{request_id}", status_code=204)
def discard_request(request_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    contracts.discard_request(db, user, request_id)
    return Response(status_code=204)


@router.post("/contract-requests/{request_id}/initiate")
def initiate(request_id: int, body: InitiateIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    req = contracts.initiate(db, user, request_id, body.expected_row_version)
    return {"id": req.id, "status": req.status, "current_revision": req.current_revision.revision_no, "row_version": req.row_version,
            "tasks": [{"id": t.id, "stage": t.stage, "status": t.status} for t in req.current_revision.tasks]}


@router.post("/approval-tasks/{task_id}/decision")
def decision(task_id: int, body: DecisionIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return contracts.decide(db, user, task_id, body.action.upper(), body.remarks or "", body.expected_revision, body.expected_row_version, body.idempotency_key)


@router.post("/contract-requests/{request_id}/execution")
def execution(request_id: int, body: Loose, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return contracts.execute(db, user, request_id, body.model_dump())


@router.get("/contracts/{contract_id}/history")
def history(contract_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return {"items": contracts.contract_history(db, user, contract_id)}


# ---------------------------------------------------------------- users, roles, permissions

@router.get("/users")
def list_users(search: str = Query("", max_length=100), working_status: str = "", record_status: str = "", db: Session = Depends(get_db), user: User = Depends(current_user)):
    return {"items": admin.list_users(db, user, search, working_status, record_status)}


@router.post("/users", status_code=201)
def create_user(body: Loose, db: Session = Depends(get_db), user: User = Depends(current_user)):
    u = admin.create_user(db, user, body.model_dump())
    return {"id": u.id, "working_status": u.working_status, "record_status": u.record_status, "credential_setup": "DONE" if u.password_hash else "PENDING"}


@router.get("/users/{user_id}")
def get_user(user_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return admin.user_view(admin.get_user(db, user, user_id), True)


@router.put("/users/{user_id}")
def update_user(user_id: int, body: Loose, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return admin.user_view(admin.update_user(db, user, user_id, body.model_dump()))


@router.post("/users/{user_id}/deactivate")
def deactivate_user(user_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return admin.user_view(admin.set_user_status(db, user, user_id, False))


@router.post("/users/{user_id}/activate")
def activate_user(user_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return admin.user_view(admin.set_user_status(db, user, user_id, True))


@router.get("/roles")
def list_roles(search: str = "", access_scope: str = "", record_status: str = "", db: Session = Depends(get_db), user: User = Depends(current_user)):
    return {"items": admin.list_roles(db, user, search, access_scope, record_status)}


@router.post("/roles", status_code=201)
def create_role(body: Loose, db: Session = Depends(get_db), user: User = Depends(current_user)):
    r = admin.create_role(db, user, body.model_dump())
    return {"id": r.id, "record_status": r.record_status, "row_version": r.row_version}


@router.get("/roles/{role_id}")
def get_role(role_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return admin.role_view(admin.get_role(db, user, role_id), with_permissions=True)


@router.put("/roles/{role_id}")
def update_role(role_id: int, body: Loose, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return admin.role_view(admin.update_role(db, user, role_id, body.model_dump()), with_permissions=True)


@router.get("/permissions")
def permissions(db: Session = Depends(get_db), user: User = Depends(current_user)):
    return {"items": admin.permission_catalog(db, user)}


# ---------------------------------------------------------------- audit and settings

@router.get("/audit")
def audit(search: str = "", module: str = "", action: str = "", contract_id: int | None = None, limit: int = Query(100, ge=1, le=500), db: Session = Depends(get_db), user: User = Depends(current_user)):
    return {"items": admin.audit_events(db, user, search, module, action, contract_id, limit)}


@router.get("/settings")
def get_settings(db: Session = Depends(get_db), user: User = Depends(current_user)):
    return admin.get_settings(db, user)


@router.put("/settings")
def put_settings(body: Loose, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return admin.put_settings(db, user, body.model_dump())


# ---------------------------------------------------------------- notifications

@router.get("/notifications")
def list_notifications(unread: bool = False, page: int = Query(1, ge=1), size: int = Query(20, ge=1, le=100), type: str = "", search: str = "",
                       db: Session = Depends(get_db), user: User = Depends(current_user)):
    return notify.list_notifications(db, user, unread, page, size, type, search)


@router.get("/notifications/unread-count")
def unread_count(db: Session = Depends(get_db), user: User = Depends(current_user)):
    return {"count": notify.unread_count(db, user)}


@router.put("/notifications/read-all")
def read_all(db: Session = Depends(get_db), user: User = Depends(current_user)):
    return {"updated": notify.read_all(db, user)}


@router.get("/notifications/{notification_id}")
def get_notification(notification_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return notify.view(db, notify.get_notification(db, user, notification_id))


@router.put("/notifications/{notification_id}/read")
def read_notification(notification_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    n = notify.mark_read(db, user, notification_id)
    return {"id": n.id, "read_at": n.read_at.isoformat()}


@router.get("/settings/notifications")
def get_notification_settings(db: Session = Depends(get_db), user: User = Depends(current_user)):
    if not user.can("SETTINGS.VIEW"):
        raise Refusal(403, "FORBIDDEN", "You do not have permission to view settings")
    s = notify.get_settings(db)
    db.commit()
    return notify.settings_view(s)


@router.put("/settings/notifications")
def put_notification_settings(body: Loose, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return notify.update_settings(db, user, body.model_dump())


@router.post("/settings/notifications/test-email", status_code=202)
def test_email(db: Session = Depends(get_db), user: User = Depends(current_user)):
    return notify.test_email(db, user)


@router.get("/notification-deliveries")
def deliveries(status: str = "", search: str = "", db: Session = Depends(get_db), user: User = Depends(current_user)):
    return {"items": notify.list_deliveries(db, user, status, search)}


@router.post("/notification-deliveries/{delivery_id}/retry", status_code=202)
def retry_delivery(delivery_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return notify.retry_delivery(db, user, delivery_id)


@router.get("/lookups")
def lookups(db: Session = Depends(get_db), user: User = Depends(current_user)):
    """Small lists the forms need (owners, categories, types), limited to what the caller may already see."""
    owners = [{"id": u.id, "full_name": u.full_name, "username": u.username} for u in db.scalars(select(User).order_by(User.full_name)) if u.active]
    sup = [{"id": s.id, "legal_name": s.legal_name, "supplier_code": s.supplier_code} for s in db.scalars(select(suppliers.Supplier).where(suppliers.Supplier.working_status == "ACTIVE")) if user.can("SUPPLIERS.VIEW") and suppliers.access.can_view_supplier(db, user, s)]
    roles = [{"id": r.id, "role_name": r.role_name} for r in db.scalars(select(admin.Role).where(admin.Role.working_status == "ACTIVE"))] if user.can("ROLES.VIEW") or user.can("USERS.VIEW") else []
    return {"owners": owners, "suppliers": sup, "roles": roles, "categories": suppliers.CATEGORIES, "contract_types": contracts.CONTRACT_TYPES, "renewal_types": contracts.RENEWAL_TYPES}
