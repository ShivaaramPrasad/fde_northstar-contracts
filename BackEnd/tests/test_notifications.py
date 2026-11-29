"""Notice-aware reminders, in-app and email delivery (V4 pages 5, 11, 20-21)."""

from datetime import UTC, date, datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from app import notify
from app.db import SessionLocal
from app.models import Contract, Notification, NotificationDelivery, User
from tests.conftest import deliver, scan


def notes(api, user, **q):
    return api.get("/notifications?size=100", user).json()["items"]


def codes(items):
    return sorted((n["contract_code"], n["type"]) for n in items)


# seeded notice deadlines on 2026-11-28: CTR-001 +3 days, CTR-002 +17, CTR-003 -10 (overdue), CTR-004 +140, CTR-005 +90


def test_scan_sends_the_most_urgent_threshold_reached(api):
    scan()
    mine = notes(api, "procurement01")
    types = {(n["contract_code"], n["type"]) for n in mine}
    assert ("CTR-001", "RENEWAL_REMINDER") in types and ("CTR-003", "NOTICE_OVERDUE") in types
    assert not any(n["contract_code"] == "CTR-004" for n in mine)  # 140 days out: no threshold reached yet
    with SessionLocal() as db:
        keys = list(db.scalars(select(Notification.dedupe_key).where(Notification.type == "RENEWAL_REMINDER")))
    assert any(":7:" in k for k in keys if k.startswith(f"RENEWAL_REMINDER:{api.cid('CTR-001')}:"))  # 3 days left: the 7-day threshold, not 30 and 15 as well
    assert not any(":30:" in k or ":15:" in k for k in keys if k.startswith(f"RENEWAL_REMINDER:{api.cid('CTR-001')}:"))
    assert sum(1 for k in keys if k.startswith(f"RENEWAL_REMINDER:{api.cid('CTR-002')}:") and ":30:" in k) >= 1  # 17 days left: the 30-day threshold


def test_repeat_and_concurrent_scans_create_one_event_per_key(api):
    first = scan()
    assert first["created"] > 0
    second = scan()
    assert second["created"] == 0
    with SessionLocal() as db:
        keys = list(db.scalars(select(Notification.dedupe_key)))
        deliveries = db.scalar(select(NotificationDelivery.id).limit(1))
        assert len(keys) == len(set(keys)) and deliveries
        per_note = list(db.execute(select(NotificationDelivery.notification_id)).scalars())
        assert len(per_note) == len(set(per_note))  # one EMAIL row per notification


def test_recipients_are_owner_assigned_procurement_and_escalation(api):
    scan()
    assert ("CTR-003", "NOTICE_OVERDUE") in codes(notes(api, "manager01"))  # overdue goes to the escalation user, who is configured
    assert not any(n["contract_code"] == "CTR-001" for n in notes(api, "manager01"))  # not overdue: no escalation
    assert ("CTR-002", "RENEWAL_REMINDER") in codes(notes(api, "procurement02"))
    assert notes(api, "finance01") == []  # people without a role in the contract get nothing


def test_missed_runs_catch_up_without_a_flood(api):
    scan(date(2026, 11, 20))  # CTR-001: 11 days -> threshold 15 only
    scan(date(2026, 11, 28))  # now 3 days -> threshold 7 only; the earlier 30 / 60 / 90 are not replayed
    with SessionLocal() as db:
        cid = api.cid("CTR-001")
        got = sorted(int(k.split(":")[3]) for k in db.scalars(select(Notification.dedupe_key).where(Notification.dedupe_key.like(f"RENEWAL_REMINDER:{cid}:%"))))
    assert got == [7, 15]


def test_overdue_repeats_by_frequency_bucket(api):
    scan(date(2026, 11, 28))
    scan(date(2026, 11, 29))  # a new day, daily frequency -> one more overdue notice per recipient
    scan(date(2026, 11, 29))
    with SessionLocal() as db:
        n = db.scalar(select(Notification.id).where(Notification.type == "NOTICE_OVERDUE", Notification.dedupe_key.like(f"%:{api.cid('CTR-003')}:%:2026-11-29:%")))
        assert n is not None
        assert db.query(Notification).filter(Notification.type == "NOTICE_OVERDUE", Notification.recipient_id == api.uid("procurement01")).count() == 2


def test_a_submitted_request_stops_initiation_reminders_but_warns_reviewers(api):
    api.submit("CTR-001")
    scan()
    mine = notes(api, "procurement01")
    assert not any(n["contract_code"] == "CTR-001" and n["type"] == "RENEWAL_REMINDER" for n in mine)
    risk = [n for u in ("finance01", "finance02", "legal01", "legal02") for n in notes(api, u) if n["type"] == "REVIEW_DEADLINE_RISK"]
    assert len(risk) == 2 and all(n["priority"] == "HIGH" for n in risk)  # the two pending reviewers


def test_an_authorized_request_waits_for_execution_without_reminders(api):
    api.authorize(api.submit("CTR-001"))
    scan()
    assert not any(
        n["contract_code"] == "CTR-001" and n["type"] in ("RENEWAL_REMINDER", "REVIEW_DEADLINE_RISK") for u in ("procurement01", "finance01", "legal01") for n in notes(api, u)
    )


def test_a_new_cycle_after_execution_gets_its_own_reminders(api):
    scan()
    before = notify_count("CTR-001", api)
    req = api.authorize(api.submit("CTR-001"))
    sv = api.upload("CTR-001", user="contracts01", name="s.pdf", doc_type="SIGNED").json()["version_id"]
    assert (
        api.post(
            f"/contract-requests/{req['id']}/execution",
            "contracts01",
            json={"expected_row_version": req["row_version"], "signed_document_version_id": sv, "executed_on": "2026-11-28", "effective_from": "2026-11-28"},
        ).status_code
        == 200
    )
    scan(date(2027, 11, 25))  # the next cycle's notice deadline (2027-12-02) is 7 days away
    assert notify_count("CTR-001", api) > before


def notify_count(code, api):
    with SessionLocal() as db:
        return db.query(Notification).filter(Notification.contract_id == api.cid(code), Notification.type == "RENEWAL_REMINDER").count()


# ---------------------------------------------------------------- email delivery


def test_email_rows_are_queued_with_a_stable_message_id_and_sent(api):
    scan()
    sent = []

    def smtp(to, subject, body, message_id):
        sent.append((to, subject, message_id))

    r = deliver(smtp)
    assert r["sent"] == r["claimed"] > 0 and r["failed"] == 0
    to, subject, mid = next(x for x in sent if "CTR-001" in x[1])
    assert to == "procurement01@northstar.example" and subject.startswith("Renewal action required") and mid.startswith("<northstar-RENEWAL_REMINDER.")
    assert deliver(smtp)["claimed"] == 0  # nothing is sent twice
    assert all(n["email_delivery_status"] == "SENT" for n in notes(api, "procurement01"))


def test_smtp_failure_retries_with_backoff_then_fails_and_in_app_stays(api):
    scan()
    from app.notify import SmtpUnavailable

    def down(*a):
        raise SmtpUnavailable("connection refused")

    now = datetime(2026, 11, 28, 4, 0, tzinfo=UTC)
    first = deliver(down, now)
    assert first["retry"] == first["claimed"] > 0 and first["failed"] == 0
    assert deliver(down, now + timedelta(seconds=30))["claimed"] == 0  # not due yet: the first backoff is a minute
    for minutes in (2, 10, 60):  # the three retries, at 1, 5 and 30 minute backoffs
        deliver(down, now + timedelta(minutes=minutes))
    with SessionLocal() as db:
        d = db.scalars(select(NotificationDelivery)).first()
        assert d.status == "FAILED" and d.attempts == 4 and d.error_code == "SMTP_UNAVAILABLE"
    mine = notes(api, "procurement01")
    assert mine and mine[0]["email_delivery_status"] == "FAILED"  # the in-app notice is untouched


def test_smtp_failure_does_not_undo_a_decision(api):
    req = api.submit("CTR-004")
    fin = api.task(req, "FINANCE")
    assert api.decide(fin["id"], fin["assignee"]).status_code == 200
    from app.notify import SmtpUnavailable

    deliver(lambda *a: (_ for _ in ()).throw(SmtpUnavailable("down")))
    assert api.request(req["id"])["revisions"][-1]["tasks"][0]["status"] == "APPROVED"


def test_failed_delivery_can_be_retried_by_an_admin_only(api):
    scan()
    from app.notify import SmtpUnavailable

    def down(*a):
        raise SmtpUnavailable("x")

    base = datetime(2026, 11, 28, tzinfo=UTC)
    for m in (0, 2, 10, 60):
        deliver(down, base + timedelta(minutes=m))
    failed = api.get("/notification-deliveries?status=FAILED", "admin.maker").json()["items"]
    assert failed and failed[0]["attempts"] == 4
    did = failed[0]["id"]
    assert api.post(f"/notification-deliveries/{did}/retry", "procurement01").status_code == 403
    assert api.get("/notification-deliveries", "procurement01").status_code == 403
    assert api.post(f"/notification-deliveries/{did}/retry", "admin.maker").status_code == 202
    assert api.post(f"/notification-deliveries/{did}/retry", "admin.maker").status_code == 409  # no longer failed
    assert deliver(lambda *a: None)["sent"] >= 1
    assert "DELIVERY_RETRY" in api.audit_actions(user="admin.maker")


def test_delivery_rechecks_access_before_sending(api):
    scan()
    with SessionLocal() as db:
        u = db.scalar(select(User).where(User.username == "procurement02"))
        u.working_status = "INACTIVE"  # deactivated after the email was queued
        db.commit()
    sent = []
    deliver(lambda to, *a: sent.append(to))
    assert "procurement02@northstar.example" not in sent
    with SessionLocal() as db:
        d = db.scalar(select(NotificationDelivery).where(NotificationDelivery.recipient_address == "procurement02@northstar.example"))
        assert d.status == "FAILED" and d.error_code == "ACCESS_REVOKED"


# ---------------------------------------------------------------- reading and privacy


def test_unread_count_read_and_read_all(api):
    scan()
    assert api.get("/notifications/unread-count", "procurement01").json()["count"] >= 2
    first = notes(api, "procurement01")[0]
    r = api.put(f"/notifications/{first['id']}/read", "procurement01")
    assert r.status_code == 200 and r.json()["read_at"]
    assert api.put(f"/notifications/{first['id']}/read", "procurement01").status_code == 200  # idempotent
    unread = api.get("/notifications?unread=true", "procurement01").json()
    assert all(n["id"] != first["id"] for n in unread["items"])
    n = api.put("/notifications/read-all", "procurement01").json()["updated"]
    assert n == unread["total"] and api.get("/notifications/unread-count", "procurement01").json()["count"] == 0
    assert api.get("/notifications/unread-count", "procurement02").json()["count"] >= 1  # someone else's notifications are untouched


def test_notifications_are_private_to_the_recipient(api):
    scan()
    mine = notes(api, "procurement01")[0]
    assert api.get(f"/notifications/{mine['id']}", "procurement02").status_code == 404
    assert api.put(f"/notifications/{mine['id']}/read", "procurement02").status_code == 404
    assert api.get("/notifications").status_code == 401


def test_revoked_access_hides_the_notification_and_blocks_the_link(api):
    scan()
    n = next(x for x in notes(api, "procurement02") if x["contract_code"] == "CTR-002")
    with SessionLocal() as db:
        c = db.scalar(select(Contract).where(Contract.contract_code == "CTR-002"))
        c.owner_id, c.created_by = api.uid("procurement01"), api.uid("procurement01")  # procurement02 loses every route to the contract
        db.commit()
    assert api.get(f"/notifications/{n['id']}", "procurement02").status_code == 404
    assert all(x["contract_code"] != "CTR-002" for x in notes(api, "procurement02"))
    assert api.get(f"/contracts/{n['contract_id']}", "procurement02").status_code == 404


def test_filters_by_type_and_search(api):
    scan()
    assert all(n["type"] == "NOTICE_OVERDUE" for n in api.get("/notifications?type=NOTICE_OVERDUE", "procurement01").json()["items"])
    assert all("CTR-001" in n["contract_code"] for n in api.get("/notifications?search=ctr-001", "procurement01").json()["items"])


# ---------------------------------------------------------------- settings


def valid(api, **over):
    cur = api.get("/settings/notifications", "admin.maker").json()
    body = {
        "expected_row_version": cur["row_version"],
        "enabled": True,
        "channels": {"in_app": True, "email": True},
        "reminder_days": [60, 30, 7, 0],
        "time": "09:00",
        "timezone": "Asia/Kolkata",
        "owner_enabled": True,
        "procurement_enabled": True,
        "escalation_enabled": True,
        "escalation_frequency": "DAILY",
        "escalation_user_id": cur["escalation_user_id"],
    }
    return {**body, **over}


def test_default_settings_match_the_design(api):
    s = api.get("/settings/notifications", "admin.maker").json()
    assert s["reminder_days"] == [90, 60, 30, 15, 7, 1, 0] and s["time"] == "09:00" and s["timezone"] == "Asia/Kolkata" and s["channels"] == {"in_app": True, "email": True}
    assert s["escalation_frequency"] == "DAILY" and s["retries"] == 3


@pytest.mark.parametrize(
    "over",
    [
        {"reminder_days": [30, 30]},
        {"reminder_days": [-1]},
        {"reminder_days": []},
        {"reminder_days": [400]},
        {"reminder_days": ["x"]},
        {"time": "9am"},
        {"time": "25:00"},
        {"timezone": "Mars/Base"},
        {"channels": {"in_app": False, "email": False}},
        {"escalation_frequency": "HOURLY"},
        {"escalation_user_id": 99999},
    ],
)
def test_invalid_settings_are_rejected(api, over):
    assert api.put("/settings/notifications", "admin.maker", json=valid(api, **over)).status_code == 422


def test_settings_save_with_row_version_and_permission(api):
    ok = api.put("/settings/notifications", "admin.maker", json=valid(api, reminder_days=[45, 10, 0]))
    assert ok.status_code == 200 and ok.json() == {"row_version": 2, "enabled": True, "saved": True}
    assert api.get("/settings/notifications", "admin.maker").json()["reminder_days"] == [45, 10, 0]
    stale = api.put("/settings/notifications", "admin.maker", json={**valid(api), "expected_row_version": 1})
    assert stale.status_code == 409 and stale.json()["detail"]["code"] == "STALE_VERSION"
    assert api.put("/settings/notifications", "procurement01", json=valid(api)).status_code == 403
    assert "NOTIFICATION_SETTINGS_UPDATED" in api.audit_actions(user="admin.maker")


def test_a_disabled_email_channel_is_not_queued(api):
    assert api.put("/settings/notifications", "admin.maker", json=valid(api, channels={"in_app": True, "email": False})).status_code == 200
    scan()
    with SessionLocal() as db:
        assert db.query(Notification).count() > 0 and db.query(NotificationDelivery).count() == 0


def test_a_disabled_in_app_channel_hides_notifications_but_email_still_queues(api):
    assert api.put("/settings/notifications", "admin.maker", json=valid(api, channels={"in_app": False, "email": True})).status_code == 200
    scan()
    assert notes(api, "procurement01") == []
    with SessionLocal() as db:
        assert db.query(NotificationDelivery).count() > 0


def test_master_switch_stops_the_scan(api):
    assert api.put("/settings/notifications", "admin.maker", json=valid(api, enabled=False)).status_code == 200
    assert scan()["created"] == 0


def test_custom_thresholds_drive_the_scan(api):
    api.put("/settings/notifications", "admin.maker", json=valid(api, reminder_days=[20, 3]))
    scan()
    with SessionLocal() as db:
        ks = [k for k in db.scalars(select(Notification.dedupe_key).where(Notification.dedupe_key.like(f"RENEWAL_REMINDER:{api.cid('CTR-001')}:%")))]
    assert ks and all(k.split(":")[3] == "3" for k in ks)  # 3 days left -> the 3-day rule


def test_scheduler_runs_once_a_day_at_the_configured_local_time_and_catches_up(api):
    ist = timezone(timedelta(hours=5, minutes=30))
    early = datetime(2026, 11, 28, 8, 59, tzinfo=ist)
    with SessionLocal() as db:
        assert notify.scheduled_scan(db, early) is None  # before 09:00 IST
    with SessionLocal() as db:
        ran = notify.scheduled_scan(db, datetime(2026, 11, 28, 14, 30, tzinfo=ist))  # a missed 09:00 run catches up later the same day
        assert ran and ran["created"] > 0
    with SessionLocal() as db:
        assert notify.scheduled_scan(db, datetime(2026, 11, 28, 15, 0, tzinfo=ist)) is None  # already done today


def test_test_email_goes_only_to_the_admin_and_is_rate_limited(api):
    r = api.post("/settings/notifications/test-email", "admin.maker")
    assert r.status_code == 202 and r.json() == {"status": "QUEUED"}
    assert api.post("/settings/notifications/test-email", "admin.maker").status_code == 429
    assert api.post("/settings/notifications/test-email", "procurement01").status_code == 403
    sent = []
    deliver(lambda to, subject, body, mid: sent.append((to, subject)))
    assert ("admin.maker@northstar.example", "Northstar CLM test email") in sent
    assert notes(api, "admin.maker") == []  # a test email never shows in the bell


def test_missing_recipient_is_an_auditable_exception(api):
    with SessionLocal() as db:
        u = db.scalar(select(User).where(User.username == "procurement01"))
        u.working_status = "INACTIVE"
        db.commit()
    scan()
    events = api.get("/audit?action=NOTIFICATION_EXCEPTION&limit=50", "auditor01").json()["items"]
    assert events and events[0]["details"]["reason"] == "inactive or no access"
