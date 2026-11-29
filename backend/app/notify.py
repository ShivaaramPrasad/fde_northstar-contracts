"""
Notifications: in-app + email (SMTP, local Mailpit). Scanning and delivery are separate steps:
  scan    -> decides who is told what and writes notification + delivery rows with a deterministic dedupe key (idempotent)
  deliver -> a worker claims queued deliveries with a lease, rechecks access, sends, and records SENT / RETRY / FAILED
No SMTP call ever happens inside a business transaction, and an SMTP failure never changes a decision.
"""

import json
import re
import smtplib
from datetime import date, datetime, timedelta
from email.message import EmailMessage
from zoneinfo import ZoneInfo

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from . import access, clock
from .audit import Refusal, record
from .config import settings
from .models import (
    ACTIVE,
    AUTHORIZED,
    INITIATED,
    PENDING,
    AppSetting,
    AuditEvent,
    Contract,
    ContractRequest,
    Notification,
    NotificationDelivery,
    NotificationSettings,
    ReminderRule,
    User,
)

DEFAULT_DAYS = (90, 60, 30, 15, 7, 1, 0)
TITLES = {
    "RENEWAL_REMINDER": "Renewal action required",
    "NOTICE_OVERDUE": "Notice deadline overdue",
    "REVIEW_DEADLINE_RISK": "Renewal review is close to the notice deadline",
    "REVIEW_OVERDUE": "Renewal review is past the notice deadline",
    "REVIEW_ASSIGNED": "Renewal awaiting your review",
    "REQUEST_SUBMITTED": "Request submitted for review",
    "REQUEST_RETURNED": "Request returned for correction",
    "REQUEST_REJECTED": "Request rejected",
    "REQUEST_AUTHORIZED": "Request authorized",
    "REQUEST_EXECUTED": "Agreement executed",
}


# ------------------------------------------------------------------ configuration


def get_settings(db: Session) -> NotificationSettings:
    s = db.get(NotificationSettings, 1)
    if s is None:
        s = NotificationSettings(id=1)
        s.rules = [ReminderRule(days_before_deadline=d, priority="HIGH" if d <= 15 else "NORMAL") for d in DEFAULT_DAYS]
        db.add(s)
        db.flush()
    return s


def settings_view(s: NotificationSettings) -> dict:
    return {
        "row_version": s.row_version,
        "enabled": s.enabled,
        "channels": {"in_app": s.in_app, "email": s.email},
        "reminder_days": [r.days_before_deadline for r in s.rules if r.active],
        "time": s.scheduler_time,
        "timezone": s.timezone,
        "owner_enabled": s.owner_enabled,
        "procurement_enabled": s.procurement_enabled,
        "escalation_enabled": s.escalation_enabled,
        "escalation_frequency": s.frequency,
        "escalation_user_id": s.escalation_user_id,
        "smtp_mode": f"{settings.smtp_host}:{settings.smtp_port}",
        "retries": len(settings.retry_backoff_minutes),
    }


def update_settings(db: Session, user: User, data: dict) -> dict:
    if not user.can("SETTINGS.MODIFY"):
        raise Refusal(403, "FORBIDDEN", "You do not have permission to change settings")
    s = get_settings(db)
    if data.get("expected_row_version") != s.row_version:
        raise Refusal(409, "STALE_VERSION", "Settings changed; refresh.", {"current_row_version": s.row_version})
    days = data.get("reminder_days")
    if not isinstance(days, list) or not days or any(not isinstance(d, int) or isinstance(d, bool) or d < 0 or d > 365 for d in days) or len(set(days)) != len(days):
        raise Refusal(422, "VALIDATION_ERROR", "Reminder thresholds must be unique whole numbers of days between 0 and 365")
    if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", str(data.get("time", ""))):
        raise Refusal(422, "VALIDATION_ERROR", "Schedule time must be HH:MM")
    try:
        ZoneInfo(str(data.get("timezone", "")))
    except Exception:
        raise Refusal(422, "VALIDATION_ERROR", "Unknown time zone") from None
    ch = data.get("channels") or {}
    if not isinstance(ch.get("in_app"), bool) or not isinstance(ch.get("email"), bool) or not (ch["in_app"] or ch["email"]):
        raise Refusal(422, "VALIDATION_ERROR", "Choose at least one valid channel")
    if data.get("escalation_frequency") not in ("DAILY", "WEEKLY"):
        raise Refusal(422, "VALIDATION_ERROR", "Escalation frequency must be DAILY or WEEKLY")
    esc = data.get("escalation_user_id")
    if esc is not None:
        u = db.get(User, esc)
        if u is None or not u.active:
            raise Refusal(422, "VALIDATION_ERROR", "The escalation recipient must be an active user")
    elif data.get("escalation_enabled"):
        raise Refusal(422, "VALIDATION_ERROR", "Choose an escalation recipient")
    before = settings_view(s)
    s.enabled, s.in_app, s.email = bool(data.get("enabled", True)), ch["in_app"], ch["email"]
    s.scheduler_time, s.timezone = data["time"], data["timezone"]
    s.owner_enabled, s.procurement_enabled = bool(data.get("owner_enabled", True)), bool(data.get("procurement_enabled", True))
    s.escalation_enabled, s.frequency, s.escalation_user_id = bool(data.get("escalation_enabled")), data["escalation_frequency"], esc
    keep = {r.days_before_deadline: r for r in s.rules}
    s.rules = [keep.get(d) or ReminderRule(days_before_deadline=d) for d in sorted(days, reverse=True)]
    for r in s.rules:
        r.active, r.priority = True, ("HIGH" if r.days_before_deadline <= 15 else "NORMAL")
    s.row_version += 1
    db.flush()
    record(db, user, "NOTIFICATION_SETTINGS_UPDATED", entity_type="settings", old=before, new=settings_view(s))
    db.commit()
    return {"row_version": s.row_version, "enabled": s.enabled, "saved": True}


# ------------------------------------------------------------------ creating notifications


def _recipient_ok(db: Session, user: User | None, contract: Contract | None) -> bool:
    if user is None or not user.active:
        return False
    return contract is None or access.can_view_contract(db, user, contract)


def emit(
    db: Session,
    *,
    recipient: User,
    contract: Contract | None,
    type: str,
    message: str,
    dedupe_key: str,
    title: str | None = None,
    request: ContractRequest | None = None,
    priority: str = "NORMAL",
    event_ref: str = "",
    cycle_key: str = "",
    in_app: bool = True,
) -> Notification | None:
    """One notification per dedupe key (+ one EMAIL delivery row when email is on). Skips a recipient who is inactive or cannot see the contract."""
    cfg = get_settings(db)
    if not _recipient_ok(db, recipient, contract):
        return None
    if db.scalar(select(Notification.id).where(Notification.dedupe_key == dedupe_key)):
        return None
    n = Notification(
        recipient_id=recipient.id,
        contract_id=contract.id if contract else None,
        request_id=request.id if request else None,
        type=type,
        priority=priority,
        title=title or TITLES.get(type, type),
        message=message,
        dedupe_key=dedupe_key,
        event_ref=event_ref,
        cycle_key=cycle_key,
        in_app_visible=in_app and cfg.in_app,
        created_at=clock.now(),
    )
    try:
        with db.begin_nested():  # a concurrent scan inserting the same key loses quietly
            db.add(n)
            db.flush()
            if cfg.email and recipient.email:
                db.add(
                    NotificationDelivery(
                        notification_id=n.id,
                        channel="EMAIL",
                        recipient_address=recipient.email,
                        status="QUEUED",
                        message_id=("<northstar-" + dedupe_key.replace(":", ".") + "@northstar.local>")[:120],
                    )
                )
                db.flush()
    except IntegrityError:
        return None
    return n


def workflow_notice(db: Session, request: ContractRequest, type: str, recipients: list[User], message: str, event_ref: str) -> None:
    c = request.contract
    seen = set()
    for u in recipients:
        if u.id in seen:
            continue
        seen.add(u.id)
        emit(db, recipient=u, contract=c, request=request, type=type, message=message, event_ref=event_ref, dedupe_key=f"{type}:{request.id}:{event_ref}:{u.id}")


# ------------------------------------------------------------------ the daily scan


def _facts(c: Contract) -> dict:
    e = c.effective
    return {"title": e["title"], "expiry": e["expiry_date"], "deadline": c.notice_deadline.isoformat()}


def _msg(c: Contract, days: int) -> str:
    f = _facts(c)
    when = f"in {days} day(s)" if days >= 0 else f"{-days} day(s) ago"
    return (
        f"{c.contract_code} {c.supplier.legal_name}: the notice deadline is {f['deadline']} ({when}) and the agreement expires {f['expiry']}. "
        "Open the authorized contract in Northstar CLM and initiate or review the renewal."
    )


def scan(db: Session, on: date | None = None) -> dict:
    """Safe to run any number of times. On a missed run it sends only the most urgent threshold reached, never a flood of old ones."""
    cfg = get_settings(db)
    out = {"created": 0, "exceptions": 0}
    if not cfg.enabled:
        return out
    today = on or clock.today(cfg.timezone)
    thresholds = sorted((r.days_before_deadline for r in cfg.rules if r.active), reverse=True)
    prio = {r.days_before_deadline: r.priority for r in cfg.rules}
    escalation = db.get(User, cfg.escalation_user_id) if cfg.escalation_user_id else None
    bucket = today.isoformat() if cfg.frequency == "DAILY" else f"{today.isocalendar().year}-W{today.isocalendar().week:02d}"
    before = db.scalar(select(func.count()).select_from(Notification)) or 0

    for c in db.scalars(select(Contract).where(Contract.working_status == ACTIVE)):
        if c.effective_revision is None:
            continue
        days = (c.notice_deadline - today).days
        cycle = c.effective["expiry_date"]  # a new cycle begins only when execution changes the effective expiry
        open_req = c.open_request
        submitted = open_req is not None and open_req.status in (INITIATED, AUTHORIZED)
        pending_assignees = (
            [t.assignee for t in open_req.current_revision.tasks if t.status == PENDING] if open_req and open_req.status == INITIATED and open_req.current_revision else []
        )
        if open_req is not None and open_req.status == AUTHORIZED:
            continue  # decided; waiting for execution, nothing to remind about
        team: list[User] = []
        if cfg.owner_enabled:
            team.append(c.owner)
        if cfg.procurement_enabled:
            team.append(c.creator)  # the assigned procurement user is the effective contract creator for the MVP
        for u in team:
            if not _recipient_ok(db, u, c):
                record(db, None, "NOTIFICATION_EXCEPTION", contract=c, details={"recipient": u.username, "reason": "inactive or no access", "cycle": cycle}, actor_name="Scheduler")
                out["exceptions"] += 1
        if days >= 0:
            reached = [t for t in thresholds if days <= t]
            if not reached:
                continue
            t = min(reached)
            if submitted:
                if t <= 7:
                    for u in pending_assignees:
                        emit(
                            db,
                            recipient=u,
                            contract=c,
                            request=open_req,
                            type="REVIEW_DEADLINE_RISK",
                            message=_msg(c, days),
                            priority="HIGH",
                            dedupe_key=f"REVIEW_DEADLINE_RISK:{c.id}:{cycle}:{t}:{u.id}",
                            event_ref=f"d{t}",
                            cycle_key=cycle,
                        )
                continue
            for u in team:
                emit(
                    db,
                    recipient=u,
                    contract=c,
                    type="RENEWAL_REMINDER",
                    message=_msg(c, days),
                    priority=prio.get(t, "NORMAL"),
                    dedupe_key=f"RENEWAL_REMINDER:{c.id}:{cycle}:{t}:{u.id}",
                    event_ref=f"d{t}",
                    cycle_key=cycle,
                )
        else:
            who = pending_assignees if submitted else team
            kind = "REVIEW_OVERDUE" if submitted else "NOTICE_OVERDUE"
            if cfg.escalation_enabled and escalation is not None:
                who = [*who, escalation]
            for u in who:
                emit(
                    db,
                    recipient=u,
                    contract=c,
                    request=open_req if submitted else None,
                    type=kind,
                    message=_msg(c, days),
                    priority="HIGH",
                    dedupe_key=f"{kind}:{c.id}:{cycle}:{bucket}:{u.id}",
                    event_ref=f"o{bucket}",
                    cycle_key=cycle,
                )
    after = db.scalar(select(func.count()).select_from(Notification)) or 0
    out["created"] = after - before
    record(db, None, "NOTIFICATION_SCAN", details=out, actor_name="Scheduler")
    db.commit()
    return out


def scheduled_scan(db: Session, now: datetime | None = None) -> dict | None:
    """Runs the scan once per business day, at or after the configured time; a missed run catches up on the next tick."""
    cfg = get_settings(db)
    local = (now or clock.now()).astimezone(ZoneInfo(cfg.timezone))
    last = db.get(AppSetting, "last_scan_date")
    if not cfg.enabled or local.strftime("%H:%M") < cfg.scheduler_time or (last and json.loads(last.value) == local.date().isoformat()):
        return None
    result = scan(db)
    if last is None:
        db.add(AppSetting(key="last_scan_date", value=json.dumps(local.date().isoformat())))
    else:
        last.value = json.dumps(local.date().isoformat())
    db.commit()
    return result


# ------------------------------------------------------------------ delivery worker


class SmtpUnavailable(Exception):
    pass


def smtp_send(to: str, subject: str, body: str, message_id: str) -> None:
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"], msg["Message-ID"] = settings.mail_from, to, subject, message_id
    msg.set_content(body)
    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as s:
            if settings.smtp_user:
                s.starttls()
                s.login(settings.smtp_user, settings.smtp_password)
            s.send_message(msg)
    except (OSError, smtplib.SMTPException) as e:
        raise SmtpUnavailable(str(e)) from e


def deliver_due(db: Session, send=smtp_send, now: datetime | None = None, limit: int = 50) -> dict:
    """Claim queued/retry deliveries with a lease (row locks, skip locked), then send each one independently."""
    now = now or clock.now()
    stmt = (
        select(NotificationDelivery)
        .where(
            NotificationDelivery.status.in_(("QUEUED", "RETRY", "SENDING")),
            or_(NotificationDelivery.next_retry_at.is_(None), NotificationDelivery.next_retry_at <= now),
            or_(NotificationDelivery.lease_until.is_(None), NotificationDelivery.lease_until < now),
        )
        .order_by(NotificationDelivery.id)
        .limit(limit)
        .with_for_update(skip_locked=True)
    )
    claimed = list(db.scalars(stmt))
    for d in claimed:
        d.status, d.lease_until = "SENDING", now + timedelta(minutes=2)
    db.commit()
    sent = failed = retried = 0
    for d in claimed:
        n = d.notification
        user = n.recipient
        if not _recipient_ok(db, user, n.contract):  # the recipient may have been deactivated or lost access since it was queued
            d.status, d.error_code, d.lease_until = "FAILED", "ACCESS_REVOKED", None
            failed += 1
            continue
        d.attempts += 1
        d.last_attempt_at = now
        try:
            send(d.recipient_address, n.title + (f" - {n.contract.contract_code}" if n.contract else ""), n.message, d.message_id)
            d.status, d.sent_at, d.error_code, d.lease_until = "SENT", clock.now(), None, None
            sent += 1
        except SmtpUnavailable:
            d.error_code, d.lease_until = "SMTP_UNAVAILABLE", None
            if d.attempts > len(settings.retry_backoff_minutes):
                d.status = "FAILED"
                failed += 1
            else:
                d.status, d.next_retry_at = "RETRY", now + timedelta(minutes=settings.retry_backoff_minutes[d.attempts - 1])
                retried += 1
        db.commit()
    db.commit()
    return {"claimed": len(claimed), "sent": sent, "failed": failed, "retry": retried}


# ------------------------------------------------------------------ reading (always the recipient's own, still-authorized)


def _visible_stmt(user: User):
    return select(Notification).where(Notification.recipient_id == user.id, Notification.in_app_visible.is_(True))


def _can_read(db: Session, user: User, n: Notification) -> bool:
    return _recipient_ok(db, user, n.contract)


def view(db: Session, n: Notification) -> dict:
    mail = next((d.status for d in n.deliveries if d.channel == "EMAIL"), None)
    return {
        "id": n.id,
        "contract_id": n.contract_id,
        "contract_code": n.contract.contract_code if n.contract else None,
        "supplier": n.contract.supplier.legal_name if n.contract else None,
        "type": n.type,
        "title": n.title,
        "message": n.message,
        "priority": n.priority,
        "read_at": n.read_at.isoformat() if n.read_at else None,
        "created_at": n.created_at.isoformat(),
        "action_url": f"/contracts/{n.contract_id}" if n.contract_id else None,
        "email_delivery_status": mail,
    }


def list_notifications(db: Session, user: User, unread: bool, page: int, size: int, type: str = "", search: str = "") -> dict:
    rows = [n for n in db.scalars(_visible_stmt(user).order_by(Notification.id.desc())) if _can_read(db, user, n)]
    if unread:
        rows = [n for n in rows if n.read_at is None]
    if type:
        rows = [n for n in rows if n.type == type]
    q = search.strip().lower()
    if q:
        rows = [n for n in rows if q in f"{n.contract.contract_code if n.contract else ''} {n.contract.supplier.legal_name if n.contract else ''} {n.title}".lower()]
    return {"total": len(rows), "page": page, "size": size, "items": [view(db, n) for n in rows[(page - 1) * size : page * size]]}


def unread_count(db: Session, user: User) -> int:
    return sum(1 for n in db.scalars(_visible_stmt(user).where(Notification.read_at.is_(None))) if _can_read(db, user, n))


def get_notification(db: Session, user: User, nid: int) -> Notification:
    n = db.get(Notification, nid)
    if n is None or n.recipient_id != user.id or not n.in_app_visible or not _can_read(db, user, n):
        raise Refusal(404, "NOT_FOUND", "Notification not found")
    return n


def mark_read(db: Session, user: User, nid: int) -> Notification:
    n = get_notification(db, user, nid)
    if n.read_at is None:
        n.read_at = clock.now()
        db.commit()
    return n


def read_all(db: Session, user: User) -> int:
    count = 0
    for n in db.scalars(_visible_stmt(user).where(Notification.read_at.is_(None))):
        if _can_read(db, user, n):
            n.read_at = clock.now()
            count += 1
    db.commit()
    return count


# ------------------------------------------------------------------ delivery history, retry, test email (admin)


def delivery_view(d: NotificationDelivery) -> dict:
    n = d.notification
    return {
        "id": d.id,
        "notification_id": n.id,
        "contract_code": n.contract.contract_code if n.contract else None,
        "event": n.type,
        "channel": d.channel,
        "recipient": d.recipient_address,
        "status": d.status,
        "attempts": d.attempts,
        "error_code": d.error_code,
        "message_id": d.message_id,
        "last_attempt_at": d.last_attempt_at.isoformat() if d.last_attempt_at else None,
        "next_retry_at": d.next_retry_at.isoformat() if d.next_retry_at else None,
    }


def list_deliveries(db: Session, user: User, status: str = "", search: str = "") -> list[dict]:
    if not (user.can("AUDIT_HISTORY.VIEW") and user.can("NOTIFICATION_DELIVERY.VIEW")):
        raise Refusal(403, "FORBIDDEN", "You do not have permission to view delivery logs")
    stmt = select(NotificationDelivery).order_by(NotificationDelivery.id.desc()).limit(200)
    if status:
        stmt = stmt.where(NotificationDelivery.status == status)
    out = []
    for d in db.scalars(stmt):
        c = d.notification.contract
        if c is not None and not access.can_view_contract(db, user, c):
            continue
        row = delivery_view(d)
        if search and search.lower() not in f"{row['contract_code']} {row['notification_id']} {row['recipient']}".lower():
            continue
        out.append(row)
    return out


def retry_delivery(db: Session, user: User, did: int) -> dict:
    if not user.can("NOTIFICATION_DELIVERY.RETRY"):
        raise Refusal(403, "FORBIDDEN", "You do not have permission to retry deliveries")
    d = db.get(NotificationDelivery, did)
    if d is None or (d.notification.contract and not access.can_view_contract(db, user, d.notification.contract)):
        raise Refusal(404, "NOT_FOUND", "Delivery not found")
    if d.status != "FAILED":
        raise Refusal(409, "INVALID_STATE", "Only a failed delivery can be retried")
    record(db, user, "DELIVERY_RETRY", entity_type="delivery", entity_id=d.id, details={"previous_attempts": d.attempts, "error": d.error_code})
    d.status, d.attempts, d.next_retry_at, d.lease_until, d.error_code = "QUEUED", 0, None, None, None
    db.commit()
    return {"status": "QUEUED"}


def test_email(db: Session, user: User) -> dict:
    """Queues a synthetic message to the signed-in admin's own address (never an address supplied by the browser), at most one a minute."""
    if not user.can("SETTINGS.MODIFY"):
        raise Refusal(403, "FORBIDDEN", "You do not have permission to send a test email")
    since = clock.now() - timedelta(seconds=60)
    if db.scalar(select(AuditEvent.id).where(AuditEvent.action == "TEST_EMAIL", AuditEvent.actor_id == user.id, AuditEvent.at > since)):
        raise Refusal(429, "RATE_LIMITED", "A test email was just sent; wait a minute")
    n = Notification(
        recipient_id=user.id,
        contract_id=None,
        type="TEST_EMAIL",
        title="Northstar CLM test email",
        message="This is a synthetic test message from Northstar CLM.",
        dedupe_key=f"TEST:{user.id}:{clock.now().isoformat()}",
        in_app_visible=False,
        created_at=clock.now(),
    )
    db.add(n)
    db.flush()
    db.add(NotificationDelivery(notification_id=n.id, channel="EMAIL", recipient_address=user.email, status="QUEUED", message_id=f"<northstar-test-{n.id}@northstar.local>"))
    record(db, user, "TEST_EMAIL", entity_type="settings")
    db.commit()
    return {"status": "QUEUED"}
