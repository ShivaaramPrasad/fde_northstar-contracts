"""
Contracts, documents, requests (NEW / CHANGE / REVISION / RENEWAL), review tasks and execution.

Rules the business asked for:
  - a proposal never overwrites the effective contract; effective terms change only at execution (or on authorization for a metadata-only CHANGE)
  - one open request per contract (service check + partial unique index)
  - Finance and Legal review in parallel, then a FINAL task; nobody approves their own work; decisions are bound to one frozen revision
  - authorization is not signing: a human records signed evidence in a separate gate
"""

import hashlib
import json
import re
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from . import access, clock, notify, storage
from .audit import Refusal, record, refuse
from .config import settings
from .models import (
    ACTIVE,
    APPROVED,
    AUTHORIZED,
    CANCELLED,
    CHANGE,
    DISCARDED,
    DRAFT,
    EXPIRED,
    FINAL,
    FINANCE,
    INITIATED,
    LEGAL,
    NEW,
    PENDING,
    PENDING_ACTIVATION,
    REJECTED,
    RENEWAL,
    RETURNED,
    REVISION,
    T_REJECTED,
    T_RETURNED,
    ApprovalTask,
    Contract,
    ContractDocument,
    ContractRequest,
    DocumentVersion,
    RequestRevision,
    Supplier,
    User,
)

OPTIONAL_TERMS = ("description",)  # free text, not required
TERM_FIELDS = ("title", "type", "reference", "owner_id", "start_date", "expiry_date", "value", "currency", "renewal_type", "notice_days")
CONTRACT_TYPES = ["MSA", "SLA", "NDA", "Licence", "Managed services", "Consulting", "Other"]
RENEWAL_TYPES = ["MANUAL", "RENEW_REVISED", "RENEW_SAME"]
# a CHANGE that touches only these fields can apply on authorization; anything else needs the execution gate
METADATA_ONLY = {"title", "reference", "owner_id", "description"}
REQUEST_PERMISSION = {NEW: "CONTRACTS.CREATE", CHANGE: "CONTRACTS.MODIFY", REVISION: "CONTRACTS.REVISE", RENEWAL: "CONTRACTS.RENEW"}


def _need(db: Session, user: User, code: str, what: str, contract: Contract | None = None) -> None:
    if not user.can(code):
        refuse(
            db,
            user,
            403,
            "FORBIDDEN",
            f"You do not have permission to {what}",
            contract=contract,
            entity_type="contract",
            entity_id=contract.id if contract else None,
            details={"attempted": code},
        )


def visible_contract(db: Session, user: User, contract_id: int, attempted: str = "VIEW") -> Contract:
    """Out-of-reach contracts answer 404 (their existence is not revealed) but the attempt is audited."""
    if not user.can("CONTRACTS.VIEW"):
        refuse(db, user, 403, "FORBIDDEN", "You do not have permission to view contracts", entity_type="contract", entity_id=contract_id, details={"attempted": attempted})
    c = db.get(Contract, contract_id)
    if c is None:
        raise Refusal(404, "NOT_FOUND", "Contract not found")
    if not access.can_view_contract(db, user, c):
        refuse(db, user, 404, "NOT_FOUND", "Contract not found", contract=c, entity_type="contract", entity_id=c.id, details={"attempted": attempted})
    return c


def _lock(db: Session, contract_id: int) -> Contract:
    """Lock order is always contract -> request -> task, so concurrent decisions cannot deadlock."""
    return db.execute(select(Contract).where(Contract.id == contract_id).with_for_update()).scalar_one()


# ------------------------------------------------------------------ terms (the snapshot of a proposal)


def _clean_terms(raw: dict, db: Session, need_document: bool = False, contract: Contract | None = None) -> dict:
    t = {k: raw.get(k) for k in TERM_FIELDS}
    missing = [k for k in TERM_FIELDS if t[k] in (None, "")]
    if missing:
        raise Refusal(422, "VALIDATION_ERROR", f"Required: {', '.join(missing)}", {"fields": missing})
    try:
        start, expiry = date.fromisoformat(str(t["start_date"])), date.fromisoformat(str(t["expiry_date"]))
    except ValueError:
        raise Refusal(422, "VALIDATION_ERROR", "Dates must be YYYY-MM-DD") from None
    if expiry <= start:
        raise Refusal(422, "VALIDATION_ERROR", "Expiry date must be after the start date")
    try:
        value = Decimal(str(t["value"]))
    except InvalidOperation:
        raise Refusal(422, "VALIDATION_ERROR", "Value must be a number") from None
    if value < 0:
        raise Refusal(422, "VALIDATION_ERROR", "Value cannot be negative")
    try:
        days = int(t["notice_days"])
    except (TypeError, ValueError):
        raise Refusal(422, "VALIDATION_ERROR", "Notice period must be a whole number of days") from None
    if days < 0 or days != float(t["notice_days"]):
        raise Refusal(422, "VALIDATION_ERROR", "Notice period must be a whole number of days, zero or more")
    if not re.fullmatch(r"[A-Z]{3}", str(t["currency"]).upper()):
        raise Refusal(422, "VALIDATION_ERROR", "Currency must be a 3-letter code")
    owner = db.get(User, t["owner_id"])
    if owner is None or not owner.active:
        raise Refusal(422, "VALIDATION_ERROR", "The contract owner must be an active user")
    terms = {
        "title": str(t["title"]).strip(),
        "type": str(t["type"]).strip(),
        "reference": str(t["reference"]).strip(),
        "owner_id": owner.id,
        "start_date": start.isoformat(),
        "expiry_date": expiry.isoformat(),
        "value": f"{value:.2f}",
        "currency": str(t["currency"]).upper(),
        "renewal_type": str(t["renewal_type"]),
        "notice_days": days,
    }
    description = str(raw.get("description") or "").strip()
    if len(description) > 1000:
        raise Refusal(422, "VALIDATION_ERROR", "Description can be at most 1000 characters")
    if description:
        terms["description"] = description
    version_id = raw.get("agreement_version_id")
    if version_id is not None:
        v = db.get(DocumentVersion, version_id)
        if v is None or (contract is not None and v.document.contract_id != contract.id):
            raise Refusal(422, "VALIDATION_ERROR", "The agreement document does not belong to this contract")
        terms["agreement_version_id"] = v.id
    elif need_document:
        raise Refusal(422, "VALIDATION_ERROR", "A contract document is required before initiating")
    return terms


def _notice(terms: dict) -> str:
    return (date.fromisoformat(terms["expiry_date"]) - timedelta(days=int(terms["notice_days"]))).isoformat()


def _diff(old: dict | None, new: dict) -> list[dict]:
    old = old or {}
    return [
        {"field": k, "existing": old.get(k), "proposed": new.get(k)}
        for k in (*TERM_FIELDS, *OPTIONAL_TERMS, "agreement_version_id")
        if (old.get(k) or None) != (new.get(k) or None)
    ]


# ------------------------------------------------------------------ requests


def _code(db: Session, prefix: str, model) -> str:
    return f"{prefix}-{(db.scalar(select(func.max(model.id))) or 0) + 1:03d}"


def _new_request(db: Session, user: User, contract: Contract, type: str, terms: dict, reason: str) -> ContractRequest:
    now = clock.now()
    req = ContractRequest(
        request_code=_code(db, "REQ", ContractRequest),
        contract_id=contract.id,
        type=type,
        status=DRAFT,
        cycle_key=(contract.effective or {}).get("expiry_date", ""),
        created_by=user.id,
        created_at=now,
        updated_at=now,
    )
    db.add(req)
    db.flush()
    rev = RequestRevision(
        request_id=req.id,
        contract_id=contract.id,
        revision_no=1,
        base_revision_id=contract.effective_revision_id,
        agreement_version_id=terms.get("agreement_version_id"),
        snapshot=json.dumps(terms),
        reason=reason,
    )
    db.add(rev)
    db.flush()
    req.current_revision_id = rev.id
    req.current_revision = rev
    req.contract = contract
    req.creator = user
    return req


def create_contract(db: Session, user: User, data: dict) -> tuple[Contract, ContractRequest]:
    _need(db, user, "CONTRACTS.CREATE", "create contracts")
    s = db.get(Supplier, data.get("supplier_id"))
    if s is None or not access.can_view_supplier(db, user, s):
        raise Refusal(422, "VALIDATION_ERROR", "Choose an existing supplier")
    if s.working_status != "ACTIVE":
        raise Refusal(422, "VALIDATION_ERROR", "A new contract needs an active supplier")
    terms = _clean_terms(data, db)
    now = clock.now()
    c = Contract(contract_code=_code(db, "CTR", Contract), supplier_id=s.id, owner_id=terms["owner_id"], created_by=user.id, working_status=PENDING_ACTIVATION, created_at=now)
    db.add(c)
    db.flush()
    c.supplier, c.creator = s, user
    req = _new_request(db, user, c, NEW, terms, "New agreement")
    record(db, user, "CONTRACT_CREATED", contract=c, request_id=req.id, entity_type="contract", entity_id=c.id, new={"supplier": s.legal_name, "reference": terms["reference"]})
    db.commit()
    return c, req


def create_request(db: Session, user: User, contract_id: int, type: str, reason: str, proposal: dict) -> ContractRequest:
    if type not in (CHANGE, REVISION, RENEWAL):
        raise Refusal(422, "VALIDATION_ERROR", "Request type must be CHANGE, REVISION or RENEWAL")
    c = visible_contract(db, user, contract_id, f"CREATE_{type}")
    _need(db, user, REQUEST_PERMISSION[type], f"create a {type.lower()} request", c)
    c = _lock(db, contract_id)
    if c.open_request:
        raise Refusal(409, "DUPLICATE_OPEN_REQUEST", f"{c.open_request.request_code} is already open for this contract", {"request_id": c.open_request.id})
    if c.effective_revision is None or c.working_status not in (ACTIVE, EXPIRED):
        raise Refusal(409, "INVALID_STATE", "Only an effective (active or expired) contract can be changed, revised or renewed")
    if not (reason or "").strip():
        raise Refusal(422, "VALIDATION_ERROR", "A reason is required")
    terms = _clean_terms(proposal, db, contract=c)
    if type == RENEWAL and date.fromisoformat(terms["expiry_date"]) <= date.fromisoformat(c.effective["expiry_date"]):
        raise Refusal(422, "VALIDATION_ERROR", "A renewal must end after the current expiry date")
    req = _new_request(db, user, c, type, terms, reason.strip())
    record(db, user, f"{type}_DRAFT_CREATED", contract=c, request_id=req.id, revision_id=req.current_revision_id, entity_type="request", entity_id=req.id)
    try:
        db.commit()
    except IntegrityError:  # the partial unique index caught a race the check above could not
        db.rollback()
        raise Refusal(409, "DUPLICATE_OPEN_REQUEST", "Another request is already open for this contract") from None
    return req


def get_request(db: Session, user: User, request_id: int) -> ContractRequest:
    req = db.get(ContractRequest, request_id)
    if req is None:
        raise Refusal(404, "NOT_FOUND", "Request not found")
    visible_contract(db, user, req.contract_id, "OPEN_REQUEST")
    return req


def _stale(req: ContractRequest, expected) -> None:
    if expected != req.row_version:
        raise Refusal(409, "STALE_VERSION", "Record changed; refresh.", {"current_row_version": req.row_version})


def update_request(db: Session, user: User, request_id: int, data: dict) -> ContractRequest:
    req = get_request(db, user, request_id)
    c = _lock(db, req.contract_id)
    db.refresh(req)
    _need(db, user, REQUEST_PERMISSION[req.type], "edit this request", c)
    if req.created_by != user.id:
        refuse(db, user, 403, "FORBIDDEN", "Only the maker can edit this request", contract=c, entity_type="request", entity_id=req.id, details={"attempted": "EDIT_REQUEST"})
    if req.status not in (DRAFT, RETURNED):
        raise Refusal(409, "INVALID_STATE", f"A {req.status.lower()} request cannot be edited")
    _stale(req, data.get("expected_row_version"))
    terms = _clean_terms(data.get("proposal") or {}, db, contract=c)
    rev = req.current_revision
    if rev.submitted_at is not None:  # a returned revision is frozen: edit as a new revision, so earlier approvals are never reused
        rev = RequestRevision(request_id=req.id, contract_id=c.id, revision_no=rev.revision_no + 1, base_revision_id=rev.base_revision_id, snapshot="{}", reason="")
        db.add(rev)
        db.flush()
        req.current_revision_id = rev.id
        req.current_revision = rev
    rev.snapshot = json.dumps(terms)
    rev.agreement_version_id = terms.get("agreement_version_id")
    if data.get("reason") is not None:
        rev.reason = data["reason"].strip()
    req.row_version += 1
    req.updated_at = clock.now()
    record(db, user, "REQUEST_EDITED", contract=c, request_id=req.id, revision_id=rev.id, entity_type="request", entity_id=req.id, details={"revision_no": rev.revision_no})
    db.commit()
    return req


def discard_request(db: Session, user: User, request_id: int) -> None:
    req = get_request(db, user, request_id)
    c = _lock(db, req.contract_id)
    db.refresh(req)
    if req.created_by != user.id:
        refuse(db, user, 403, "FORBIDDEN", "Only the maker can discard this draft", contract=c, entity_type="request", entity_id=req.id, details={"attempted": "DISCARD"})
    if req.status != DRAFT or any(r.submitted_at for r in req.revisions):
        raise Refusal(409, "INVALID_STATE", "Only a never-submitted draft can be discarded")
    req.status = DISCARDED
    req.row_version += 1
    req.updated_at = clock.now()
    if c.effective_revision is None and not [r for r in c.requests if r.status != DISCARDED]:
        c.working_status = "INACTIVE"  # a shell whose only draft was discarded
    record(db, user, "REQUEST_DISCARDED", contract=c, request_id=req.id, entity_type="request", entity_id=req.id)
    db.commit()


# ------------------------------------------------------------------ documents


def upload_document(db: Session, user: User, contract_id: int, file_name: str, data: bytes, document_type: str, title: str, document_id: int | None) -> DocumentVersion:
    c = visible_contract(db, user, contract_id, "UPLOAD_DOCUMENT")
    if not any(user.can(p) for p in ("CONTRACTS.CREATE", "CONTRACTS.MODIFY", "CONTRACTS.RENEW", "CONTRACTS.REVISE", "CONTRACTS.EXECUTE")):
        refuse(
            db,
            user,
            403,
            "FORBIDDEN",
            "You do not have permission to upload documents",
            contract=c,
            entity_type="contract",
            entity_id=c.id,
            details={"attempted": "UPLOAD_DOCUMENT"},
        )
    if document_type not in ("AGREEMENT", "SUPPORTING", "SIGNED"):
        raise Refusal(422, "VALIDATION_ERROR", "Document type must be AGREEMENT, SUPPORTING or SIGNED")
    mime = storage.validate(file_name, data)
    c = _lock(db, contract_id)
    doc = db.get(ContractDocument, document_id) if document_id else None
    if document_id and (doc is None or doc.contract_id != c.id):
        raise Refusal(422, "VALIDATION_ERROR", "Unknown document group")
    if doc is None:
        doc = ContractDocument(contract_id=c.id, document_type=document_type, title=(title or file_name).strip(), created_at=clock.now())
        db.add(doc)
        db.flush()
    key, sha = storage.save(data)
    nxt = (db.scalar(select(func.max(DocumentVersion.version_no)).where(DocumentVersion.document_id == doc.id)) or 0) + 1
    v = DocumentVersion(
        document_id=doc.id, version_no=nxt, file_key=key, file_name=file_name, mime_type=mime, size_bytes=len(data), sha256=sha, uploaded_by=user.id, uploaded_at=clock.now()
    )
    db.add(v)
    db.flush()
    v.document, v.uploader = doc, user
    record(db, user, "DOCUMENT_UPLOADED", contract=c, entity_type="document", entity_id=v.id, new={"file": file_name, "version_no": nxt, "sha256": sha})
    db.commit()
    return v


def document_view(v: DocumentVersion, c: Contract) -> dict:
    eff = c.effective or {}
    if v.id == eff.get("agreement_version_id"):
        status = "EFFECTIVE"
    elif v.document.document_type == "SIGNED":
        status = "SIGNED"
    elif v.document.document_type == "SUPPORTING":
        status = "SUPPORTING"
    else:
        pending = c.open_request.current_revision.agreement_version_id if c.open_request and c.open_request.current_revision else None
        status = "PROPOSED" if v.id == pending else "HISTORICAL"
    return {
        "version_id": v.id,
        "document_id": v.document_id,
        "version_no": v.version_no,
        "title": v.document.title,
        "document_type": v.document.document_type,
        "file_name": v.file_name,
        "mime_type": v.mime_type,
        "size_bytes": v.size_bytes,
        "sha256": v.sha256,
        "status": status,
        "uploaded_by": v.uploader.full_name,
        "uploaded_at": v.uploaded_at.isoformat(),
    }


def list_documents(db: Session, user: User, contract_id: int) -> list[dict]:
    c = visible_contract(db, user, contract_id, "LIST_DOCUMENTS")
    return [document_view(v, c) for d in c.documents for v in reversed(d.versions)]


def download(db: Session, user: User, version_id: int) -> tuple[DocumentVersion, bytes]:
    v = db.get(DocumentVersion, version_id)
    if v is None:
        raise Refusal(404, "NOT_FOUND", "Document not found")
    c = visible_contract(db, user, v.document.contract_id, "DOWNLOAD")
    _need(db, user, "CONTRACTS.DOWNLOAD", "download documents", c)
    data = storage.read(v.file_key)
    if hashlib.sha256(data).hexdigest() != v.sha256:
        raise Refusal(500, "INTEGRITY_ERROR", "The stored file does not match its recorded hash")
    record(db, user, "DOCUMENT_DOWNLOADED", contract=c, entity_type="document", entity_id=v.id)
    db.commit()
    return v, data


# ------------------------------------------------------------------ initiating a review


def _pick_reviewer(db: Session, stage: str, exclude: set[int]) -> User | None:
    """The least-loaded eligible reviewer for a stage. Authorize permission alone is not enough: the role must be routed to that stage."""
    best, load = None, 0
    for u in db.scalars(select(User).order_by(User.id)):
        if u.id in exclude or not u.active or u.role.review_stage != stage or not u.can("CONTRACTS.AUTHORIZE"):
            continue
        n = db.scalar(select(func.count()).select_from(ApprovalTask).where(ApprovalTask.assignee_id == u.id, ApprovalTask.status == PENDING)) or 0
        if best is None or n < load:
            best, load = u, n
    return best


def initiate(db: Session, user: User, request_id: int, expected: int) -> ContractRequest:
    req = get_request(db, user, request_id)
    c = _lock(db, req.contract_id)
    db.refresh(req)
    _need(db, user, "CONTRACTS.INITIATE", "initiate requests", c)
    if req.created_by != user.id:
        refuse(db, user, 403, "FORBIDDEN", "Only the maker can initiate this request", contract=c, entity_type="request", entity_id=req.id, details={"attempted": "INITIATE"})
    if req.status not in (DRAFT, RETURNED):
        raise Refusal(409, "INVALID_STATE", f"A {req.status.lower()} request cannot be initiated")
    _stale(req, expected)
    rev = req.current_revision
    terms = _clean_terms(rev.data, db, need_document=True, contract=c)
    if req.type == NEW and c.supplier.working_status != "ACTIVE":
        raise Refusal(409, "INVALID_STATE", "The supplier is no longer active")
    version = db.get(DocumentVersion, terms["agreement_version_id"])
    exclude = {user.id, version.uploaded_by}
    assignees = {}
    for stage in (FINANCE, LEGAL):
        u = _pick_reviewer(db, stage, exclude)
        if u is None:
            raise Refusal(409, "NO_REVIEWER", f"No eligible {stage.title()} reviewer is available (the maker and the document uploader cannot review)")
        assignees[stage] = u
    if _pick_reviewer(db, FINAL, exclude | {u.id for u in assignees.values()}) is None:
        raise Refusal(409, "NO_REVIEWER", "No eligible final approver is available")
    rev.submitted_by, rev.submitted_at = user.id, clock.now()  # frozen from here on
    rev.agreement_version_id = version.id
    for stage, u in assignees.items():
        db.add(ApprovalTask(revision_id=rev.id, assignee_id=u.id, stage=stage, status=PENDING))
    req.status = INITIATED
    req.row_version += 1
    req.updated_at = clock.now()
    db.flush()
    record(
        db,
        user,
        f"{req.type}_SUBMITTED",
        contract=c,
        request_id=req.id,
        revision_id=rev.id,
        entity_type="request",
        entity_id=req.id,
        details={"revision_no": rev.revision_no, "assignees": {k: v.username for k, v in assignees.items()}},
    )
    notify.workflow_notice(
        db,
        req,
        "REVIEW_ASSIGNED",
        list(assignees.values()),
        f"{c.contract_code} {c.supplier.legal_name}: a {req.type.lower()} request ({req.request_code}) needs your review.",
        f"r{rev.id}",
    )
    db.commit()
    return req


# ------------------------------------------------------------------ deciding a task


def _self_reason(db: Session, user: User, task: ApprovalTask) -> str | None:
    rev, req = task.revision, task.revision.request
    if user.id == req.created_by:
        return "No self-approval: you created this request"
    if rev.agreement_version and user.id == rev.agreement_version.uploaded_by:
        return "No self-approval: you uploaded the reviewed document"
    if any(t.assignee_id == user.id and t.id != task.id and t.status in (APPROVED,) for t in rev.tasks):
        return "Each review step needs a different person: you already decided another step of this review"
    return None


def can_decide(db: Session, user: User, task: ApprovalTask) -> bool:
    req = task.revision.request
    return (
        task.status == PENDING
        and req.status == INITIATED
        and req.current_revision_id == task.revision_id
        and task.assignee_id == user.id
        and user.can("CONTRACTS.AUTHORIZE")
        and user.role.review_stage == task.stage
        and _self_reason(db, user, task) is None
    )


def _fingerprint(action: str, remarks: str, expected_revision, expected_row_version) -> str:
    return hashlib.sha256(json.dumps([action, remarks, expected_revision, expected_row_version]).encode()).hexdigest()


def decide(db: Session, user: User, task_id: int, action: str, remarks: str, expected_revision, expected_row_version, idem: str | None) -> dict:
    t = db.get(ApprovalTask, task_id)
    if t is None:
        raise Refusal(404, "NOT_FOUND", "Task not found")
    rev = t.revision
    c0 = visible_contract(db, user, rev.contract_id, "DECIDE_TASK")
    ctx = dict(contract=c0, entity_type="task", entity_id=t.id)
    remarks = (remarks or "").strip()
    fp = _fingerprint(action, remarks, expected_revision, expected_row_version)
    if idem:
        prior = db.scalar(select(ApprovalTask).where(ApprovalTask.idempotency_key == idem))
        if prior is not None:
            if prior.id == t.id and prior.request_fingerprint == fp and prior.assignee_id == user.id:
                return json.loads(prior.result)  # a replay of the same call returns the same answer
            raise Refusal(409, "IDEMPOTENCY_CONFLICT", "This idempotency key was already used for a different request")
    c = _lock(db, rev.contract_id)
    db.refresh(t)
    req = rev.request
    db.refresh(req)
    # who may decide comes first, then whether the request is valid, then whether the task is still open
    if not user.can("CONTRACTS.AUTHORIZE") or user.role.review_stage != t.stage or t.assignee_id != user.id:
        refuse(db, user, 403, "FORBIDDEN", "This review step is not assigned to you", details={"attempted": action, "stage": t.stage}, **ctx)
    blocked = _self_reason(db, user, t)
    if blocked:
        refuse(db, user, 403, "FORBIDDEN", blocked, details={"attempted": action, "stage": t.stage}, **ctx)
    if action not in ("APPROVE", "REJECT", "RETURN"):
        raise Refusal(422, "VALIDATION_ERROR", "Action must be APPROVE, REJECT or RETURN")
    if action in ("REJECT", "RETURN") and not remarks:
        raise Refusal(422, "VALIDATION_ERROR", "Remarks are required to reject or return")
    if t.status != PENDING or req.status != INITIATED or req.current_revision_id != t.revision_id:
        raise Refusal(409, "INVALID_STATE", "This task is no longer open")
    if expected_revision is not None and expected_revision != rev.revision_no or expected_row_version is not None and expected_row_version != req.row_version:
        raise Refusal(409, "STALE_VERSION", "Record changed; refresh.", {"current_row_version": req.row_version, "current_revision": rev.revision_no})

    now = clock.now()
    t.decided_at, t.remarks = now, remarks
    maker = req.creator
    pending_stages: list[str] = []
    next_task = None
    if action == "APPROVE":
        t.status = APPROVED
        record(
            db,
            user,
            f"{t.stage}_APPROVED",
            contract=c,
            request_id=req.id,
            revision_id=rev.id,
            entity_type="task",
            entity_id=t.id,
            details={"remarks": remarks, "revision_no": rev.revision_no},
        )
        first = [x for x in rev.tasks if x.stage in (FINANCE, LEGAL)]
        if t.stage in (FINANCE, LEGAL):
            if all(x.status == APPROVED for x in first):  # the join: both parallel reviews approved -> the FINAL task
                u = _pick_reviewer(db, FINAL, {req.created_by, rev.agreement_version.uploaded_by if rev.agreement_version else 0, *(x.assignee_id for x in first)})
                if u is None:
                    raise Refusal(409, "NO_REVIEWER", "No eligible final approver is available")
                ft = ApprovalTask(revision_id=rev.id, assignee_id=u.id, stage=FINAL, status=PENDING)
                db.add(ft)
                db.flush()
                next_task = {"id": ft.id, "stage": FINAL, "status": PENDING}
                notify.workflow_notice(
                    db,
                    req,
                    "REVIEW_ASSIGNED",
                    [u],
                    f"{c.contract_code} {c.supplier.legal_name}: Finance and Legal approved {req.request_code}; your final decision is needed.",
                    f"final{rev.id}",
                )
            else:
                pending_stages = [x.stage for x in first if x.status == PENDING]
        else:
            req.status = AUTHORIZED
            c.authorized_revision_id = rev.id
            record(db, user, f"{req.type}_AUTHORIZED", contract=c, request_id=req.id, revision_id=rev.id, entity_type="request", entity_id=req.id)
            if req.type == CHANGE and {d["field"] for d in _diff(c.effective, rev.data)} <= METADATA_ONLY:
                _apply(db, user, c, req, rev, executed=False)
            notify.workflow_notice(
                db,
                req,
                "REQUEST_AUTHORIZED",
                [maker, c.owner],
                f"{c.contract_code}: {req.request_code} was authorized. Authorization is not signing; record execution separately.",
                f"auth{rev.id}",
            )
    else:
        t.status = T_RETURNED if action == "RETURN" else T_REJECTED
        for x in rev.tasks:
            if x.id != t.id and x.status == PENDING:
                x.status = CANCELLED
        req.status = RETURNED if action == "RETURN" else REJECTED
        kind = "REQUEST_RETURNED" if action == "RETURN" else "REQUEST_REJECTED"
        record(
            db,
            user,
            f"{t.stage}_{action}ED" if action == "RETURN" else f"{t.stage}_REJECTED",
            contract=c,
            request_id=req.id,
            revision_id=rev.id,
            entity_type="task",
            entity_id=t.id,
            details={"remarks": remarks},
        )
        record(db, user, f"{req.type}_{req.status}", contract=c, request_id=req.id, revision_id=rev.id, entity_type="request", entity_id=req.id)
        notify.workflow_notice(
            db, req, kind, [maker], f"{c.contract_code}: {req.request_code} was {req.status.lower()} at the {t.stage.title()} step. Remarks: {remarks}", f"{action.lower()}{t.id}"
        )
    req.row_version += 1
    req.updated_at = now
    result = {"task_id": t.id, "task_status": t.status, "request_status": req.status, "row_version": req.row_version, "next_task": next_task, "pending_stages": pending_stages}
    if idem:
        t.idempotency_key, t.request_fingerprint, t.result = idem, fp, json.dumps(result)
    db.commit()
    return result


# ------------------------------------------------------------------ execution: the separate gate


def _apply(db: Session, user: User, c: Contract, req: ContractRequest, rev: RequestRevision, executed: bool) -> None:
    """Make the approved snapshot the effective record. Done in the same transaction as the state change and the audit event."""
    old = c.effective
    c.effective_revision_id, c.effective_revision = rev.id, rev
    c.owner_id = rev.data["owner_id"]
    c.owner = db.get(User, c.owner_id)
    c.working_status = ACTIVE
    c.row_version += 1
    req.applied_at = clock.now()
    record(
        db,
        user,
        "TERMS_APPLIED",
        contract=c,
        request_id=req.id,
        revision_id=rev.id,
        entity_type="contract",
        entity_id=c.id,
        old={k: (old or {}).get(k) for k in (*TERM_FIELDS, *OPTIONAL_TERMS)},
        new={k: rev.data.get(k) for k in (*TERM_FIELDS, *OPTIONAL_TERMS)},
    )
    if executed:
        notify.workflow_notice(
            db, req, "REQUEST_EXECUTED", [req.creator, c.owner], f"{c.contract_code}: {req.request_code} is now effective from {req.effective_from}.", f"exec{rev.id}"
        )


def execute(db: Session, user: User, request_id: int, data: dict) -> dict:
    req = get_request(db, user, request_id)
    c = _lock(db, req.contract_id)
    db.refresh(req)
    _need(db, user, "CONTRACTS.EXECUTE", "record execution", c)
    if req.created_by == user.id:
        refuse(
            db, user, 403, "FORBIDDEN", "Execution needs a different person from the maker", contract=c, entity_type="request", entity_id=req.id, details={"attempted": "EXECUTE"}
        )
    if req.status != AUTHORIZED or req.applied_at is not None:
        raise Refusal(409, "INVALID_STATE", "Only an authorized, not yet applied request can be executed")
    _stale(req, data.get("expected_row_version"))
    signed = db.get(DocumentVersion, data.get("signed_document_version_id"))
    if signed is None or signed.document.contract_id != c.id or signed.document.document_type != "SIGNED":
        raise Refusal(422, "VALIDATION_ERROR", "Signed evidence must be an uploaded SIGNED document of this contract")
    try:
        executed_on, effective_from = date.fromisoformat(data["executed_on"]), date.fromisoformat(data["effective_from"])
    except (KeyError, ValueError, TypeError):
        raise Refusal(422, "VALIDATION_ERROR", "executed_on and effective_from must be YYYY-MM-DD") from None
    if executed_on > clock.today():
        raise Refusal(422, "VALIDATION_ERROR", "The execution date cannot be in the future")
    rev = req.current_revision
    req.signed_document_version_id, req.executed_on, req.effective_from, req.execution_actor_id = signed.id, executed_on, effective_from, user.id
    req.row_version += 1
    req.updated_at = clock.now()
    record(
        db,
        user,
        "EXECUTION_RECORDED",
        contract=c,
        request_id=req.id,
        revision_id=rev.id,
        entity_type="request",
        entity_id=req.id,
        details={"executed_on": executed_on, "effective_from": effective_from},
    )
    scheduled = effective_from > clock.today()
    if not scheduled:  # on or after the effective date: apply the approved snapshot atomically
        _apply(db, user, c, req, rev, executed=True)
    db.commit()
    return {
        "id": req.id,
        "status": req.status,
        "execution_status": "SCHEDULED" if scheduled else "APPLIED",
        "effective_from": effective_from.isoformat(),
        "current_contract_unchanged": scheduled,
        "row_version": req.row_version,
    }


# ------------------------------------------------------------------ reading: lists, detail, dashboard


def record_status(c: Contract) -> str:
    if c.open_request:
        return c.open_request.status
    last = [r for r in c.requests if r.status != DISCARDED]
    return last[-1].status if last else AUTHORIZED


def _indicator(c: Contract) -> str | None:
    d = c.notice_deadline
    if d is None or c.working_status != ACTIVE:
        return None
    days = (d - clock.today()).days
    return "OVERDUE" if days < 0 else ("DUE_SOON" if days <= settings.notice_window_days else None)


def allowed_actions(db: Session, user: User, c: Contract) -> list[str]:
    acts = ["VIEW", "HISTORY"]
    if user.can("CONTRACTS.DOWNLOAD"):
        acts.append("DOWNLOAD")
    req = c.open_request
    if req is None:
        if c.effective_revision and c.working_status in (ACTIVE, EXPIRED):
            for code, a in (("CONTRACTS.MODIFY", "MODIFY"), ("CONTRACTS.RENEW", "RENEW"), ("CONTRACTS.REVISE", "REVISE")):
                if user.can(code):
                    acts.append(a)
        return acts
    mine = req.created_by == user.id
    if req.status in (DRAFT, RETURNED) and mine and user.can(REQUEST_PERMISSION[req.type]):
        acts.append("EDIT_REQUEST")
        if user.can("CONTRACTS.INITIATE"):
            acts.append("INITIATE")
        if req.status == DRAFT and not any(r.submitted_at for r in req.revisions) and user.can("CONTRACTS.DELETE"):
            acts.append("DISCARD")
    if req.status == INITIATED and req.current_revision and any(can_decide(db, user, t) for t in req.current_revision.tasks):
        acts.append("AUTHORIZE")
    if req.status == AUTHORIZED and not mine and user.can("CONTRACTS.EXECUTE"):
        acts.append("EXECUTE")
    return acts


def summary(db: Session, user: User, c: Contract) -> dict:
    e, req = c.effective, c.open_request
    shown = e or (req.current_revision.data if req and req.current_revision else {})
    deadline = c.notice_deadline
    task = None
    if req and req.status == INITIATED and req.current_revision:
        task = next((t for t in req.current_revision.tasks if can_decide(db, user, t)), None)
    return {
        "id": c.id,
        "contract_code": c.contract_code,
        "supplier_id": c.supplier_id,
        "supplier": c.supplier.legal_name,
        "supplier_code": c.supplier.supplier_code,
        "title": shown.get("title"),
        "description": shown.get("description") or "",
        "reference": shown.get("reference"),
        "type": shown.get("type"),
        "expiry_date": shown.get("expiry_date"),
        "notice_deadline": deadline.isoformat() if deadline else None,
        "owner_id": c.owner_id,
        "owner_name": c.owner.full_name,
        "working_status": c.working_status,
        "record_status": record_status(c),
        "request_type": req.type if req else None,
        "request_id": req.id if req else None,
        "my_task_id": task.id if task else None,
        "indicator": _indicator(c),
        "allowed_actions": allowed_actions(db, user, c),
        "row_version": c.row_version,
    }


def list_contracts(
    db: Session, user: User, search="", working_status="", record_status_f="", request_type="", due=False, my_reviews=False, supplier_id=None, page=1, size=50
) -> dict:
    if not user.can("CONTRACTS.VIEW"):
        raise Refusal(403, "FORBIDDEN", "You do not have permission to view contracts")
    stmt = select(Contract).where(access.visible_contracts_filter(user)).order_by(Contract.contract_code)
    if working_status:
        stmt = stmt.where(Contract.working_status == working_status)
    if supplier_id:
        stmt = stmt.where(Contract.supplier_id == supplier_id)
    rows = []
    q = search.strip().lower()
    for c in db.scalars(stmt):
        s = summary(db, user, c)
        if q and q not in f"{s['contract_code']} {s['supplier']} {s['title'] or ''} {s['reference'] or ''}".lower():
            continue
        if record_status_f and s["record_status"] != record_status_f:
            continue
        if request_type and s["request_type"] != request_type:
            continue
        if due and s["indicator"] is None:
            continue
        if my_reviews and s["my_task_id"] is None:
            continue
        rows.append(s)
    return {"total": len(rows), "page": page, "size": size, "items": rows[(page - 1) * size : page * size]}


def request_view(db: Session, user: User, req: ContractRequest) -> dict:
    c = req.contract
    rev = req.current_revision
    revisions = [
        {
            "revision_no": r.revision_no,
            "reason": r.reason,
            "submitted_at": r.submitted_at.isoformat() if r.submitted_at else None,
            "snapshot": r.data,
            "tasks": [
                {
                    "id": t.id,
                    "stage": t.stage,
                    "status": t.status,
                    "assignee": t.assignee.username,
                    "assignee_name": t.assignee.full_name,
                    "remarks": t.remarks,
                    "decided_at": t.decided_at.isoformat() if t.decided_at else None,
                    "can_decide": can_decide(db, user, t),
                }
                for t in r.tasks
            ],
        }
        for r in req.revisions
    ]
    return {
        "id": req.id,
        "request_code": req.request_code,
        "contract_id": c.id,
        "type": req.type,
        "status": req.status,
        "row_version": req.row_version,
        "current_revision": rev.revision_no if rev else None,
        "created_by": req.creator.full_name,
        "created_by_username": req.creator.username,
        "created_at": req.created_at.isoformat(),
        "applied_at": req.applied_at.isoformat() if req.applied_at else None,
        "executed_on": req.executed_on.isoformat() if req.executed_on else None,
        "effective_from": req.effective_from.isoformat() if req.effective_from else None,
        "reason": rev.reason if rev else "",
        "proposal": rev.data if rev else {},
        "base": c.effective,
        "changes": _diff(c.effective, rev.data) if rev else [],
        "revisions": revisions,
    }


def detail(db: Session, user: User, c: Contract) -> dict:
    e, req = c.effective, c.open_request
    return {
        **summary(db, user, c),
        "effective": ({**e, "notice_deadline": c.notice_deadline.isoformat()} if e else None),
        "pending_request": request_view(db, user, req) if req else None,
        "next_action": next_action(c),
        "requests": [request_view(db, user, r) for r in reversed(c.requests) if r.status != DISCARDED],
    }


def next_action(c: Contract) -> str:
    req = c.open_request
    if req:
        return {
            DRAFT: "Draft request: complete and initiate it",
            INITIATED: "Awaiting review decisions",
            RETURNED: "Returned: correct and re-initiate",
            AUTHORIZED: "Authorized: record signed execution",
        }[req.status]
    d = c.notice_deadline
    if d is None:
        return "No effective agreement yet"
    days = (d - clock.today()).days
    return f"Notice overdue since {d.isoformat()}" if days < 0 else f"Notice due {d.isoformat()} ({days} days)"


def contract_history(db: Session, user: User, contract_id: int) -> list[dict]:
    from .models import AuditEvent

    c = visible_contract(db, user, contract_id, "HISTORY")
    rows = db.scalars(select(AuditEvent).where(AuditEvent.contract_id == c.id).order_by(AuditEvent.id.desc()).limit(200))
    return [
        {"action": e.action, "actor": e.actor_name, "request_id": e.request_id, "revision_id": e.revision_id, "at": e.at.isoformat(), "details": json.loads(e.details or "{}")}
        for e in rows
    ]


def dashboard(db: Session, user: User, window: int) -> dict:
    today = clock.today()
    contracts = [c for c in db.scalars(select(Contract).where(access.visible_contracts_filter(user)))]
    active = [c for c in contracts if c.working_status == ACTIVE]
    upcoming = []
    due = overdue = 0
    for c in active:
        d = c.notice_deadline
        if d is None:
            continue
        days = (d - today).days
        if days < 0:
            overdue += 1
        elif days <= window:
            due += 1
        if days <= window:
            upcoming.append({**summary(db, user, c), "days": days})
    upcoming.sort(key=lambda x: x["days"])
    pending = db.scalar(select(func.count()).select_from(ApprovalTask).where(ApprovalTask.assignee_id == user.id, ApprovalTask.status == PENDING)) or 0
    returned = [r for c in contracts for r in c.requests if r.status == RETURNED and r.created_by == user.id]
    suppliers = db.scalar(select(func.count()).select_from(Supplier).where(Supplier.working_status == "ACTIVE", access.visible_suppliers_filter(user)))
    return {
        "as_of": today.isoformat(),
        "window_days": window,
        "active_suppliers": suppliers,
        "active_contracts": len(active),
        "due_renewals": due,
        "overdue_notices": overdue,
        "my_pending_reviews": pending,
        "my_returned_requests": len(returned),
        "my_open_requests": sum(1 for c in contracts for r in c.requests if r.created_by == user.id and r.status in (DRAFT, INITIATED, RETURNED)),
        "upcoming": upcoming[:10],
    }
