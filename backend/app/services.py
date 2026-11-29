"""
The rules of the two MVP modules: supplier management and renewal management. Every state change goes through here,
checks who may do it, and writes the audit trail.

Gates the business asked for:
  - approval before a renewal is decided (no one decides alone: no self-approval, one person per task)
  - a human decides: the system only routes, reminds and records
  - a decision is bound to the version that was reviewed; earlier versions are kept
  - only authorized contracts and suppliers are visible, on every route (list, open, ask, search)
  - no duplicate suppliers
"""
import difflib
import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import access, clock
from .audit import Refusal, record, refuse
from .config import settings
from .models import (
    ACTIVE,
    APPROVED,
    BUSINESS_OWNER,
    FINANCE,
    LEGAL,
    NOT_RENEWING,
    OPEN,
    PENDING,
    PROCUREMENT,
    REJECTED,
    REJECTED_STATUS,
    RENEWAL_APPROVED,
    RENEWAL_REVIEW,
    STATUS_LABEL,
    V_APPROVED,
    V_DRAFT,
    VOID,
    ApprovalRequest,
    AuditEvent,
    Clause,
    Contract,
    ContractVersion,
    Reminder,
    ReviewTask,
    Supplier,
    User,
)
from .views import ALERT_STATUSES, REMINDER_STATUSES, contract_summary, days_to_notice, needs_attention, supplier_view

REMINDER_THRESHOLDS = (30, 14, 7, 0)  # days before the notice deadline; -1 = the deadline has been missed


# ================================================================ visibility and lists

def visible_contract(db: Session, user: User, contract_id: int, attempted: str = "VIEW") -> Contract:
    """Out-of-reach contracts answer 404 (their existence is not revealed) but the attempt is audited."""
    c = db.get(Contract, contract_id)
    if c is None:
        raise Refusal(404, "Contract not found")
    if not access.can_view(user, c):
        refuse(db, user, "ACCESS_DENIED", 404, "Contract not found", contract=c, entity_type="contract", entity_id=c.id, details={"attempted": attempted})
    return c


def list_contracts(db: Session, user: User, query: str = "", status: str = "", owner_id: int | None = None, supplier_id: int | None = None,
                   attention: bool = False) -> list[Contract]:
    stmt = select(Contract).where(access.visible_filter(user)).order_by(Contract.expiry_date)
    if owner_id:
        stmt = stmt.where(Contract.owner_id == owner_id)
    if supplier_id:
        stmt = stmt.where(Contract.supplier_id == supplier_id)
    contracts = list(db.scalars(stmt))
    if status:
        contracts = [c for c in contracts if c.status == status]
    q = query.strip().lower()
    if q:
        contracts = [c for c in contracts if q in f"{c.ref} {c.title} {c.supplier.name} {c.owner.full_name}".lower()]
    if attention:
        contracts = [c for c in contracts if needs_attention(contract_summary(c))]
    return contracts


# ================================================================ supplier management: register, maintain, avoid duplicates

_SUFFIXES = {"ltd", "limited", "llc", "inc", "incorporated", "plc", "gmbh", "co", "corp", "corporation", "company", "pty", "sa", "bv", "ag", "llp", "lp"}


def name_key(name: str) -> str:
    """'Apex IT Services Ltd.' and 'APEX I.T. SERVICES' are the same supplier: lower case, no punctuation, no company suffix."""
    words = [w for w in re.findall(r"[a-z0-9]+", name.lower().replace("&", " and ")) if w not in _SUFFIXES]
    return "".join(words)


def _clean(value: str | None) -> str:
    return (value or "").strip()


def _validate_supplier_fields(name: str, email: str) -> None:
    if not name_key(name):
        raise Refusal(422, "Supplier name is required")
    if email and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise Refusal(422, "Contact email is not valid")


def find_supplier_duplicates(db: Session, name: str, registration_no: str = "", erp_ref: str = "", exclude_id: int | None = None) -> dict:
    """Exact duplicates block registration. Similar names are only a warning, because 'Apex Systems' may be a different company."""
    key = name_key(name)
    exact, similar = [], []
    for s in db.scalars(select(Supplier)):
        if s.id == exclude_id:
            continue
        reasons = []
        if key and s.name_key == key:
            reasons.append("same name")
        if registration_no and s.registration_no and s.registration_no.lower() == registration_no.lower():
            reasons.append("same registration number")
        if erp_ref and s.erp_ref and s.erp_ref.lower() == erp_ref.lower():
            reasons.append("same ERP reference")
        if reasons:
            exact.append((s, reasons))
        elif key and difflib.SequenceMatcher(None, key, s.name_key).ratio() >= 0.82:
            similar.append(s)
    return {"exact": exact, "similar": similar}


def _supplier_contracts(db: Session, user: User, s: Supplier) -> list[Contract]:
    return list(db.scalars(select(Contract).where(Contract.supplier_id == s.id, access.visible_filter(user)).order_by(Contract.expiry_date)))


def supplier_visible(db: Session, user: User, s: Supplier) -> bool:
    """A supplier name can reveal a restricted contract, so non-control roles see a supplier only through contracts they may see."""
    return access.is_control_function(user) or bool(_supplier_contracts(db, user, s))


def list_suppliers(db: Session, user: User, query: str = "", active: bool | None = None) -> list[dict]:
    q = query.strip().lower()
    out = []
    for s in db.scalars(select(Supplier).order_by(Supplier.name)):
        if active is not None and s.active != active:
            continue
        if q and q not in f"{s.name} {s.registration_no or ''} {s.erp_ref or ''} {s.category} {s.contact_name}".lower():
            continue
        if not supplier_visible(db, user, s):
            continue
        out.append(supplier_view(s, len(_supplier_contracts(db, user, s))))
    return out


def get_supplier(db: Session, user: User, supplier_id: int) -> Supplier:
    s = db.get(Supplier, supplier_id)
    if s is None or not supplier_visible(db, user, s):
        raise Refusal(404, "Supplier not found")
    return s


def check_supplier(db: Session, user: User, name: str, registration_no: str = "", erp_ref: str = "", exclude_id: int | None = None) -> dict:
    """What the form asks while someone types: would this be a duplicate, and is there anything similar?"""
    found = find_supplier_duplicates(db, name, _clean(registration_no), _clean(erp_ref), exclude_id)

    def show(s: Supplier, reasons: list[str] | None = None) -> dict:
        visible = supplier_visible(db, user, s)
        # a supplier the user may not see is still a duplicate, but its details stay hidden
        return {"id": s.id if visible else None, "name": s.name if visible else "an existing supplier", "reasons": reasons or ["similar name"]}

    return {"duplicates": [show(s, r) for s, r in found["exact"]], "similar": [show(s) for s in found["similar"]]}


def register_supplier(db: Session, user: User, data: dict) -> Supplier:
    if not access.can_manage_suppliers(user):
        refuse(db, user, "ACTION_DENIED", 403, "Only Procurement can register suppliers", entity_type="supplier", details={"attempted": "REGISTER_SUPPLIER"})
    name, reg, erp, email = _clean(data["name"]), _clean(data.get("registrationNo")), _clean(data.get("erpRef")), _clean(data.get("contactEmail"))
    _validate_supplier_fields(name, email)
    found = find_supplier_duplicates(db, name, reg, erp)
    if found["exact"]:
        s, reasons = found["exact"][0]
        record(db, user, "SUPPLIER_DUPLICATE_BLOCKED", entity_type="supplier", entity_id=s.id, details={"attempted": name, "matches": s.name, "reasons": reasons})
        db.commit()
        shown = s.name if supplier_visible(db, user, s) else "an existing supplier"
        raise Refusal(409, f"This looks like a duplicate of '{shown}' ({', '.join(reasons)}). Use the existing supplier instead.",
                      {"duplicateOf": s.id if shown != "an existing supplier" else None, "reasons": reasons})
    now = clock.now()
    s = Supplier(
        name=name, name_key=name_key(name), registration_no=reg or None, erp_ref=erp or None, category=_clean(data.get("category")),
        country=_clean(data.get("country")), contact_name=_clean(data.get("contactName")), contact_email=email, active=True,
        created_by=user.id, created_at=now, updated_at=now,
    )
    db.add(s)
    db.flush()
    record(db, user, "SUPPLIER_REGISTERED", entity_type="supplier", entity_id=s.id, details={"name": name})
    db.commit()
    return s


def update_supplier(db: Session, user: User, supplier_id: int, data: dict) -> Supplier:
    s = get_supplier(db, user, supplier_id)
    if not access.can_manage_suppliers(user):
        refuse(db, user, "ACTION_DENIED", 403, "Only Procurement can maintain suppliers", entity_type="supplier", entity_id=s.id, details={"attempted": "UPDATE_SUPPLIER"})
    name = _clean(data.get("name", s.name))
    reg = _clean(data["registrationNo"]) if "registrationNo" in data else (s.registration_no or "")
    erp = _clean(data["erpRef"]) if "erpRef" in data else (s.erp_ref or "")
    email = _clean(data["contactEmail"]) if "contactEmail" in data else s.contact_email
    _validate_supplier_fields(name, email)
    found = find_supplier_duplicates(db, name, reg, erp, exclude_id=s.id)
    if found["exact"]:
        other, reasons = found["exact"][0]
        record(db, user, "SUPPLIER_DUPLICATE_BLOCKED", entity_type="supplier", entity_id=s.id, details={"attempted": name, "matches": other.name, "reasons": reasons})
        db.commit()
        raise Refusal(409, f"These details would duplicate '{other.name}' ({', '.join(reasons)}).", {"duplicateOf": other.id, "reasons": reasons})
    if data.get("active") is False and s.active:
        running = [c for c in _supplier_contracts(db, user, s) if c.status != NOT_RENEWING]
        if running:
            raise Refusal(409, f"{len(running)} contract(s) with this supplier are still running, so it cannot be deactivated")
    changes = {}
    for field, new in (("name", name), ("registration_no", reg or None), ("erp_ref", erp or None), ("contact_email", email),
                       ("category", _clean(data.get("category", s.category))), ("country", _clean(data.get("country", s.country))),
                       ("contact_name", _clean(data.get("contactName", s.contact_name))), ("active", data.get("active", s.active))):
        old = getattr(s, field)
        if old != new:
            changes[field] = {"from": old, "to": new}
            setattr(s, field, new)
    if changes:
        s.name_key = name_key(s.name)
        s.updated_at = clock.now()
        record(db, user, "SUPPLIER_UPDATED", entity_type="supplier", entity_id=s.id, details=changes)
    db.commit()
    return s


# ================================================================ contract owners

def owners(db: Session, user: User) -> list[User]:
    if not access.can_start_review(user):
        raise Refusal(403, "Only Procurement can choose contract owners")
    return [u for u in db.scalars(select(User).where(User.active.is_(True)).order_by(User.full_name)) if BUSINESS_OWNER in u.role_set()]


def reassign_owner(db: Session, user: User, contract_id: int, owner_id: int) -> Contract:
    """The owner is who is accountable for the renewal and who gets the reminders."""
    c = visible_contract(db, user, contract_id, "REASSIGN_OWNER")
    if not access.can_start_review(user):
        refuse(db, user, "ACTION_DENIED", 403, "Only Procurement can assign contract owners", contract=c, entity_type="contract", entity_id=c.id, details={"attempted": "REASSIGN_OWNER"})
    owner = db.get(User, owner_id)
    if owner is None or not owner.active or BUSINESS_OWNER not in owner.role_set():
        raise Refusal(422, "The owner must be an active business owner")
    if owner.id != c.owner_id:
        old = c.owner.full_name
        c.owner = owner
        record(db, user, "OWNER_CHANGED", contract=c, entity_type="contract", entity_id=c.id, details={"from": old, "to": owner.full_name})
    db.commit()
    return c


# ================================================================ versions (the evidence a renewal decision is bound to)

def upload_version(db: Session, user: User, contract_id: int, summary: str, clauses: list[dict]) -> ContractVersion:
    c = visible_contract(db, user, contract_id, "UPLOAD_VERSION")
    if not access.can_upload_version(user):
        refuse(db, user, "ACTION_DENIED", 403, "Only Procurement can upload a contract version", contract=c, entity_type="contract", entity_id=c.id, details={"attempted": "UPLOAD_VERSION"})
    if c.status == NOT_RENEWING:
        raise Refusal(409, "This contract is not being renewed, so no new version can be added")
    latest = c.current_version
    number = (latest.version_no if latest else 0) + 1
    version = ContractVersion(
        contract=c, version_no=number, file_name=f"{c.ref}_v{number}.pdf",  # synthetic: the MVP stores text, not files
        summary=summary.strip(), status=V_DRAFT, uploaded_by=user.id, uploaded_at=clock.now(),
    )
    version.clauses = [Clause(position=i, section=x["section"].strip(), heading=x["heading"].strip(), text=x["text"].strip()) for i, x in enumerate(clauses, 1)]
    db.add(version)
    db.flush()
    record(db, user, "VERSION_UPLOADED", contract=c, entity_type="version", entity_id=version.id, details={"versionNo": number})

    # a review that is still open was for an older version: it can no longer be decided
    for req in c.requests:
        if req.status == OPEN:
            _void_request(req, f"Version v{number} was uploaded after this review started")
            record(db, user, "REVIEW_VOIDED", contract=c, entity_type="review", entity_id=req.id, details={"reason": req.closed_reason})
    if c.status == RENEWAL_REVIEW:
        c.status = ACTIVE
    elif c.status == RENEWAL_APPROVED:
        c.status = ACTIVE  # the approval covered an older version, so it no longer covers this contract
        record(db, user, "RENEWAL_DECISION_INVALIDATED", contract=c, entity_type="contract", entity_id=c.id, details={"reason": f"v{number} uploaded after approval"})
    db.commit()
    return version


def approve_version(db: Session, user: User, version_id: int) -> ContractVersion:
    v = db.get(ContractVersion, version_id)
    if v is None:
        raise Refusal(404, "Version not found")
    c = visible_contract(db, user, v.contract_id, "APPROVE_VERSION")
    ctx = dict(contract=c, entity_type="version", entity_id=v.id)
    if not access.can_approve_version(user):
        refuse(db, user, "ACTION_DENIED", 403, "Only Legal can approve a contract version", details={"attempted": "APPROVE_VERSION"}, **ctx)
    if v.uploaded_by == user.id:
        refuse(db, user, "ACTION_DENIED", 403, "No self-approval: you uploaded this version", details={"attempted": "APPROVE_VERSION"}, **ctx)
    if v.id != c.current_version.id:
        raise Refusal(409, f"v{v.version_no} is not the current version; only the latest version can be approved")
    if v.status == V_APPROVED:
        raise Refusal(409, f"v{v.version_no} is already approved")
    v.status = V_APPROVED
    v.approved_by = user.id
    v.approved_at = clock.now()
    record(db, user, "VERSION_APPROVED", contract=c, entity_type="version", entity_id=v.id, details={"versionNo": v.version_no})
    db.commit()
    return v


def get_version(db: Session, user: User, version_id: int) -> ContractVersion:
    v = db.get(ContractVersion, version_id)
    if v is None:
        raise Refusal(404, "Version not found")
    visible_contract(db, user, v.contract_id, "OPEN_VERSION")
    return v


# ================================================================ renewal decisions: review, approve, reject, or do not renew

def _open_request(c: Contract) -> ApprovalRequest | None:
    return next((r for r in c.requests if r.status == OPEN), None)


def start_review(db: Session, user: User, contract_id: int) -> ApprovalRequest:
    """Route the current approved version to Finance and Legal for the renewal decision."""
    c = visible_contract(db, user, contract_id, "START_REVIEW")
    ctx = dict(contract=c, entity_type="contract", entity_id=c.id)
    if not access.can_start_review(user):
        refuse(db, user, "ACTION_DENIED", 403, "Only Procurement can start a renewal review", details={"attempted": "START_REVIEW"}, **ctx)
    if _open_request(c):
        raise Refusal(409, "A renewal review is already open for this contract")
    if c.status not in ALERT_STATUSES:
        raise Refusal(409, f"The contract is '{STATUS_LABEL[c.status]}', so a renewal review cannot be started")
    v = c.current_version
    if v is None or v.status != V_APPROVED:
        label = f"v{v.version_no} is not approved yet" if v else "it has no version"
        refuse(db, user, "REVIEW_BLOCKED", 409, f"A renewal review needs an approved current version: {label}. Legal must approve the latest version first.", details={"attempted": "START_REVIEW"}, **ctx)
    req = ApprovalRequest(contract=c, version=v, initiated_by=user.id, status=OPEN, created_at=clock.now())
    req.tasks = [ReviewTask(role=FINANCE), ReviewTask(role=LEGAL)]
    c.status = RENEWAL_REVIEW
    db.add(req)
    db.flush()
    record(db, user, "REVIEW_STARTED", contract=c, entity_type="review", entity_id=req.id, details={"versionNo": v.version_no, "tasks": [FINANCE, LEGAL]})
    db.commit()
    return req


def record_no_renewal(db: Session, user: User, contract_id: int, reason: str) -> Contract:
    """The 'exit' half of the human renew-or-exit decision: Procurement records that the contract will not be renewed."""
    c = visible_contract(db, user, contract_id, "NO_RENEWAL")
    ctx = dict(contract=c, entity_type="contract", entity_id=c.id)
    if not access.can_start_review(user):
        refuse(db, user, "ACTION_DENIED", 403, "Only Procurement can record a renewal decision", details={"attempted": "NO_RENEWAL"}, **ctx)
    if not (reason or "").strip():
        raise Refusal(422, "A reason is required when a contract will not be renewed")
    if _open_request(c) or c.status not in ALERT_STATUSES:
        raise Refusal(409, f"The contract is '{STATUS_LABEL[c.status]}', so this decision cannot be recorded now")
    c.status = NOT_RENEWING
    c.decision_note = reason.strip()
    record(db, user, "RENEWAL_DECLINED", details={"reason": reason.strip()}, **ctx)
    db.commit()
    return c


def _self_approval_reason(user: User, task: ReviewTask) -> str | None:
    req = task.request
    if user.id == req.initiated_by:
        return "No self-approval: you started this review"
    if user.id == req.version.uploaded_by:
        return "No self-approval: you uploaded this version"
    if any(t.decided_by == user.id for t in req.tasks if t.id != task.id):
        return "Each review task needs a different person: you already decided another task of this review"
    return None


def can_decide(user: User, task: ReviewTask) -> bool:
    """Would the server accept a decision from this user on this task right now? (the UI uses it to show or hide buttons)"""
    return task.status == PENDING and task.request.status == OPEN and task.role in user.role_set() and _self_approval_reason(user, task) is None


def decidable_tasks(db: Session, user: User) -> list[ReviewTask]:
    roles = user.role_set()
    stmt = select(ReviewTask).join(ApprovalRequest).where(ReviewTask.status == PENDING, ApprovalRequest.status == OPEN, ReviewTask.role.in_(roles or {""}))
    return [t for t in db.scalars(stmt) if access.can_view(user, t.request.contract) and _self_approval_reason(user, t) is None]


def decide_task(db: Session, user: User, task_id: int, decision: str, comment: str | None) -> ReviewTask:
    t = db.get(ReviewTask, task_id)
    if t is None:
        raise Refusal(404, "Task not found")
    req = t.request
    c = visible_contract(db, user, req.contract_id, "DECIDE_TASK")
    ctx = dict(contract=c, entity_type="task", entity_id=t.id)
    comment = (comment or "").strip()
    # who may decide comes first, then whether the request is valid, then whether the task is still open
    if t.role not in user.role_set():
        refuse(db, user, "ACTION_DENIED", 403, f"This task needs the {t.role.title()} role", details={"attempted": decision, "role": t.role}, **ctx)
    blocked = _self_approval_reason(user, t)
    if blocked:
        refuse(db, user, "ACTION_DENIED", 403, blocked, details={"attempted": decision, "role": t.role}, **ctx)
    if decision == "REJECT" and not comment:
        raise Refusal(422, "A reason is required when rejecting")
    if t.status != PENDING or req.status != OPEN:
        raise Refusal(409, "This task is no longer open")
    if req.version_id != c.current_version.id:
        # normally uploading a version voids the review already; this guards any path that missed it
        _void_request(req, "The reviewed version is no longer the current version")
        record(db, user, "REVIEW_VOIDED", contract=c, entity_type="review", entity_id=req.id, details={"reason": req.closed_reason})
        db.commit()
        raise Refusal(409, "This review was for an older version and is no longer valid. Start a new review on the current version.")

    v = req.version
    t.decided_by = user.id
    t.decided_at = clock.now()
    t.comment = comment
    if decision == "APPROVE":
        t.status = APPROVED
        record(db, user, "TASK_APPROVED", contract=c, entity_type="task", entity_id=t.id, details={"role": t.role, "versionNo": v.version_no, "comment": comment})
        if all(x.status == APPROVED for x in req.tasks):
            req.status = APPROVED
            req.closed_at = clock.now()
            req.closed_reason = "Approved by Finance and Legal"
            c.status = RENEWAL_APPROVED
            record(db, user, "RENEWAL_APPROVED", contract=c, entity_type="review", entity_id=req.id, details={"versionNo": v.version_no})
    else:
        t.status = REJECTED_STATUS
        record(db, user, "TASK_REJECTED", contract=c, entity_type="task", entity_id=t.id, details={"role": t.role, "versionNo": v.version_no, "comment": comment})
        for other in req.tasks:
            if other.id != t.id and other.status == PENDING:
                other.status = VOID
        req.status = REJECTED_STATUS
        req.closed_at = clock.now()
        req.closed_reason = f"Rejected by {t.role.title()}: {comment}"
        c.status = REJECTED
        record(db, user, "RENEWAL_REJECTED", contract=c, entity_type="review", entity_id=req.id, details={"by": t.role})
    db.commit()
    return t


def _void_request(req: ApprovalRequest, reason: str) -> None:
    req.status = VOID
    req.closed_at = clock.now()
    req.closed_reason = reason
    for t in req.tasks:
        if t.status == PENDING:
            t.status = VOID


def list_requests(db: Session, user: User, status: str = "", limit: int = 100) -> list[ApprovalRequest]:
    """Decision tracking: every renewal review on contracts this user may see."""
    stmt = select(ApprovalRequest).join(Contract).where(access.visible_filter(user)).order_by(ApprovalRequest.id.desc())
    if status:
        stmt = stmt.where(ApprovalRequest.status == status)
    return list(db.scalars(stmt.limit(limit)))


# ================================================================ renewal tracking: expiry dates and reminders

def _bucket(days: int) -> str:
    if days < 0:
        return "MISSED"
    if days <= settings.at_risk_days:
        return "WITHIN_7"
    if days <= 30:
        return "WITHIN_30"
    if days <= 60:
        return "WITHIN_60"
    return "WITHIN_90"


def renewals(db: Session, user: User, horizon_days: int = 90) -> list[dict]:
    """Contracts whose notice deadline is within the horizon (or already missed), with their reminders and decision state."""
    out = []
    for c in list_contracts(db, user):
        days = days_to_notice(c)
        if days > horizon_days:
            continue
        reminders = list(db.scalars(select(Reminder).where(Reminder.contract_id == c.id).order_by(Reminder.id.desc())))
        decision = {RENEWAL_APPROVED: "Renewal approved", NOT_RENEWING: "Not renewing", RENEWAL_REVIEW: "Renewal in review", REJECTED: "Renewal rejected"}.get(c.status, "Decision pending")
        out.append({**contract_summary(c), "bucket": _bucket(days), "decision": decision, "reminderCount": len({r.threshold for r in reminders}),
                    "lastReminderAt": reminders[0].created_at.isoformat() if reminders else None})
    return sorted(out, key=lambda r: r["noticeDeadline"])


def _reminder_threshold(days: int) -> int | None:
    """The one reminder that applies now: the tightest threshold already crossed (so a first run does not send three at once)."""
    if days < 0:
        return -1
    crossed = [t for t in REMINDER_THRESHOLDS if days <= t]
    return min(crossed) if crossed else None


def run_reminders(db: Session, actor: User | None) -> int:
    """Create the reminders that are due. Safe to run any number of times: one reminder per contract, person and threshold."""
    procurement = [u for u in db.scalars(select(User).where(User.active.is_(True))) if PROCUREMENT in u.role_set()]
    created = 0
    for c in db.scalars(select(Contract)):
        if c.status not in REMINDER_STATUSES:
            continue
        days = days_to_notice(c)
        threshold = _reminder_threshold(days)
        if threshold is None:
            continue
        when = f"in {days} day(s)" if days >= 0 else f"{-days} day(s) ago"
        subject = f"[Missed] Notice deadline passed for {c.ref}" if days < 0 else f"Notice deadline for {c.ref} is {when}"
        body = (f"{c.title} ({c.supplier.name}), owner {c.owner.full_name}. Notice deadline {c.notice_deadline.isoformat()} ({when}); "
                f"the contract expires {c.expiry_date.isoformat()}. Status: {STATUS_LABEL[c.status]}. Decide whether to renew before the notice deadline.")
        recipients = {c.owner_id: c.owner, **{u.id: u for u in procurement}}
        for uid, u in recipients.items():
            if db.scalar(select(Reminder.id).where(Reminder.contract_id == c.id, Reminder.user_id == uid, Reminder.threshold == threshold)):
                continue
            db.add(Reminder(contract=c, user=u, threshold=threshold, subject=subject, body=body, created_at=clock.now()))
            created += 1
    record(db, actor, "REMINDERS_RUN", details={"created": created}, actor_name="Scheduler")
    db.commit()
    return created


def my_reminders(db: Session, user: User, everyone: bool = False) -> list[Reminder]:
    stmt = select(Reminder).order_by(Reminder.id.desc()).limit(200)
    if not (everyone and access.is_control_function(user)):
        stmt = stmt.where(Reminder.user_id == user.id)
    return [r for r in db.scalars(stmt) if access.can_view(user, r.contract)]


def mark_reminder_read(db: Session, user: User, reminder_id: int) -> Reminder:
    r = db.get(Reminder, reminder_id)
    if r is None or r.user_id != user.id:
        raise Refusal(404, "Reminder not found")
    r.read = True
    db.commit()
    return r


# ================================================================ dashboard

def due_contracts(db: Session, user: User) -> list[Contract]:
    """Contracts whose notice deadline is within the window (or already missed) and still need a renewal decision."""
    rows = [c for c in list_contracts(db, user) if c.status in ALERT_STATUSES]
    return sorted((c for c in rows if days_to_notice(c) <= settings.notice_window_days), key=lambda c: c.notice_deadline)


def dashboard(db: Session, user: User) -> dict:
    summaries = [contract_summary(c) for c in due_contracts(db, user)]
    by_status: dict[str, int] = {}
    for c in list_contracts(db, user):
        by_status[c.status] = by_status.get(c.status, 0) + 1
    return {
        "dueSoon": sum(1 for s in summaries if s["dueSoon"]),
        "awaitingMe": len(decidable_tasks(db, user)),
        "atRisk": sum(1 for s in summaries if s["atRisk"]),
        "windowDays": settings.notice_window_days,
        "dueList": summaries,
        "byStatus": by_status,
        "unreadReminders": sum(1 for r in my_reminders(db, user) if not r.read),
    }


# ================================================================ finding clauses (cited, permission-filtered)

_STOP = set("the what is are of and for a an to in on this that does do how when who which be it by with from can i we you my our their".split())


def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", text.lower()) if len(w) > 2 and w not in _STOP}


def _stem(w: str) -> str:
    for suffix in ("ing", "ed", "es", "s"):
        if w.endswith(suffix) and len(w) - len(suffix) >= 4:
            return w[: -len(suffix)]
    return w


def _score(question_words: set[str], clause: Clause) -> int:
    q = {_stem(w) for w in question_words}
    heading = {_stem(w) for w in _words(clause.heading)}
    body = {_stem(w) for w in _words(clause.text)}
    return 3 * len(q & heading) + len(q & body)


def _approved(c: Contract) -> ContractVersion | None:
    """The newest approved version. Draft text is never used to answer questions."""
    approved = [v for v in c.versions if v.status == V_APPROVED]
    return approved[-1] if approved else None


def _citation(c: Contract, v: ContractVersion, clause: Clause) -> dict:
    return {"contractId": c.id, "contractRef": c.ref, "versionNo": v.version_no, "section": clause.section, "heading": clause.heading,
            "label": f"{c.ref} · v{v.version_no} · {clause.section} {clause.heading}"}


def ask(db: Session, user: User, contract_id: int, question: str) -> dict:
    c = visible_contract(db, user, contract_id, "ASK")
    qwords = _words(question)
    v = _approved(c)
    if v is None:
        return {"answer": None, "citation": None, "message": "This contract has no approved version to answer from."}
    ranked = sorted(((_score(qwords, cl), cl) for cl in v.clauses), key=lambda x: -x[0])
    if not qwords or not ranked or ranked[0][0] == 0:
        return {"answer": None, "citation": None, "message": f"No supporting clause found in the approved version (v{v.version_no}). Nothing was inferred."}
    best = ranked[0][1]
    record(db, user, "CONTRACT_QUESTION", contract=c, entity_type="contract", entity_id=c.id, details={"question": question[:200], "cited": _citation(c, v, best)["label"]})
    db.commit()
    return {"answer": best.text, "citation": _citation(c, v, best), "message": None}


def search_clauses(db: Session, user: User, query: str, limit: int = 10) -> list[dict]:
    qwords = _words(query)
    if not qwords:
        return []
    hits = []
    for c in list_contracts(db, user):  # only contracts this user may see
        v = _approved(c)
        if v is None:
            continue
        for cl in v.clauses:
            s = _score(qwords, cl)
            if s:
                hits.append((s, {**_citation(c, v, cl), "text": cl.text, "contractTitle": c.title, "supplier": c.supplier.name}))
    hits.sort(key=lambda h: -h[0])
    return [h[1] for h in hits[:limit]]


# ================================================================ audit

def audit_events(db: Session, user: User, contract_id: int | None = None, limit: int = 100) -> list[tuple[AuditEvent, str | None]]:
    if not access.can_read_audit(user):
        raise Refusal(403, "Your role cannot read the audit trail")
    stmt = select(AuditEvent, Contract.ref).join(Contract, AuditEvent.contract_id == Contract.id, isouter=True).order_by(AuditEvent.id.desc())
    if contract_id is not None:
        visible_contract(db, user, contract_id, "READ_AUDIT")
        stmt = stmt.where(AuditEvent.contract_id == contract_id)
    rows = db.execute(stmt.limit(limit * 3)).all()
    out = []
    for e, ref in rows:
        if e.contract_id is not None:
            c = db.get(Contract, e.contract_id)
            if not access.can_view(user, c):
                continue
        elif not access.is_control_function(user):
            continue  # sign-in, supplier and scheduler events are only for Procurement and Legal
        out.append((e, ref))
        if len(out) >= limit:
            break
    return out


def contract_events(db: Session, contract: Contract, limit: int = 60) -> list[AuditEvent]:
    stmt = select(AuditEvent).where(AuditEvent.contract_id == contract.id).order_by(AuditEvent.id.desc()).limit(limit)
    return list(db.scalars(stmt))
