"""Contract requests, documents, review tasks and execution (design pages 3-4, 8-10, 15-17, and the 'mandatory verification' list)."""

import pytest

from app import notify
from app.db import SessionLocal
from app.models import ApprovalTask
from tests.conftest import PDF

# ---------------------------------------------------------------- documents


def test_document_validation_and_immutable_versions(api):
    assert api.upload("CTR-004", name="bad.exe", content=b"MZ").status_code == 422
    assert api.upload("CTR-004", name="fake.pdf", content=b"not a pdf").status_code == 422
    assert api.upload("CTR-004", name="empty.pdf", content=b"").status_code == 422
    v1 = api.upload("CTR-004", name="a.pdf").json()
    r = api.post(
        f"/contracts/{api.cid('CTR-004')}/documents",
        "procurement01",
        files={"file": ("a2.pdf", PDF + b"x", "application/pdf")},
        data={"document_type": "AGREEMENT", "document_id": v1["document_id"]},
    )
    v2 = r.json()
    assert v2["document_id"] == v1["document_id"] and v2["version_no"] == 2 and v2["sha256"] != v1["sha256"]  # new version, old one kept
    docs = api.get(f"/contracts/{api.cid('CTR-004')}/documents", "procurement01").json()["items"]
    assert {d["version_no"] for d in docs if d["document_id"] == v1["document_id"]} == {1, 2}


def test_download_is_private_and_permissioned(api):
    v = api.upload("CTR-004").json()
    ok = api.get(f"/documents/versions/{v['version_id']}/content", "procurement01")
    assert ok.status_code == 200 and ok.content.startswith(b"%PDF") and ok.headers["content-type"] == "application/pdf"
    assert api.get(f"/documents/versions/{v['version_id']}/content", "finance01").status_code == 404  # not assigned: existence not revealed
    assert api.get(f"/documents/versions/{v['version_id']}/content").status_code == 401
    assert "DOCUMENT_DOWNLOADED" in api.audit_actions("CTR-004")


# ---------------------------------------------------------------- creating contracts and requests


def test_new_contract_is_a_draft_shell_not_effective(api):
    sup = api.get("/suppliers?search=Brightpath", "procurement02").json()["items"][0]
    body = {
        "supplier_id": sup["id"],
        "title": "Training",
        "type": "MSA",
        "reference": "TRN-1",
        "owner_id": api.uid("procurement02"),
        "start_date": "2027-01-01",
        "expiry_date": "2027-12-31",
        "value": "100000",
        "currency": "INR",
        "renewal_type": "MANUAL",
        "notice_days": 30,
    }
    r = api.post("/contracts", "procurement02", json=body)
    assert r.status_code == 201, r.text
    c = r.json()
    assert c["working_status"] == "PENDING_ACTIVATION" and c["request"]["type"] == "NEW" and c["request"]["status"] == "DRAFT"
    detail = api.get(f"/contracts/{c['id']}", "procurement02").json()
    assert detail["effective"] is None and detail["pending_request"]["proposal"]["reference"] == "TRN-1"  # the proposal never shows as effective terms


@pytest.mark.parametrize(
    "over,expect",
    [
        ({"expiry_date": "2026-12-31", "start_date": "2027-01-01"}, "after the start"),
        ({"value": "-5"}, "negative"),
        ({"notice_days": "abc"}, "whole number"),
        ({"currency": "RUPEE"}, "3-letter"),
        ({"title": ""}, "Required"),
    ],
)
def test_contract_terms_are_validated(api, over, expect):
    sup = api.get("/suppliers?search=Brightpath", "procurement02").json()["items"][0]
    body = {
        "supplier_id": sup["id"],
        "title": "T",
        "type": "MSA",
        "reference": "R",
        "owner_id": api.uid("procurement02"),
        "start_date": "2027-01-01",
        "expiry_date": "2027-12-31",
        "value": "10",
        "currency": "INR",
        "renewal_type": "MANUAL",
        "notice_days": 30,
        **over,
    }
    r = api.post("/contracts", "procurement02", json=body)
    assert r.status_code == 422 and expect in r.json()["detail"]["message"]


def test_new_contract_needs_an_active_supplier(api):
    sup = api.get("/suppliers?search=Brightpath", "procurement02").json()["items"][0]
    assert api.post(f"/suppliers/{sup['id']}/deactivate", "procurement02", json={"expected_row_version": sup["row_version"]}).status_code == 200
    body = {
        "supplier_id": sup["id"],
        "title": "T",
        "type": "MSA",
        "reference": "R",
        "owner_id": api.uid("procurement02"),
        "start_date": "2027-01-01",
        "expiry_date": "2027-12-31",
        "value": "10",
        "currency": "INR",
        "renewal_type": "MANUAL",
        "notice_days": 30,
    }
    assert api.post("/contracts", "procurement02", json=body).status_code == 422


def test_only_one_open_request_per_contract(api):
    first = api.draft("CTR-004")
    assert first.status_code == 201
    second = api.draft("CTR-004", type="REVISION")
    assert second.status_code == 409 and second.json()["detail"]["code"] == "DUPLICATE_OPEN_REQUEST"
    # the database enforces it too: a second open row cannot be inserted behind the service's back
    from sqlalchemy.exc import IntegrityError

    from app.models import ContractRequest

    with SessionLocal() as db:
        db.add(
            ContractRequest(
                request_code="REQ-X",
                contract_id=api.cid("CTR-004"),
                type="CHANGE",
                status="DRAFT",
                created_by=api.uid("procurement01"),
                created_at=notify.clock.now(),
                updated_at=notify.clock.now(),
            )
        )
        with pytest.raises(IntegrityError):
            db.commit()


def test_renewal_must_end_after_current_expiry(api):
    r = api.draft("CTR-004", expiry_date="2026-12-10", start_date="2026-12-01")
    assert r.status_code == 422


def test_draft_edit_with_stale_check_and_discard(api):
    req = api.draft("CTR-004").json()
    c = api.contract("CTR-004")
    proposal = {**c["pending_request"]["proposal"], "value": "2550000.00"}
    ok = api.put(f"/contract-requests/{req['id']}", "procurement01", json={"expected_row_version": req["row_version"], "reason": "Revised", "proposal": proposal})
    assert ok.status_code == 200 and ok.json()["row_version"] == req["row_version"] + 1
    stale = api.put(f"/contract-requests/{req['id']}", "procurement01", json={"expected_row_version": req["row_version"], "proposal": proposal})
    assert stale.status_code == 409 and stale.json()["detail"]["code"] == "STALE_VERSION" and "current_row_version" in stale.json()["detail"]
    assert api.put(f"/contract-requests/{req['id']}", "procurement02", json={"expected_row_version": 2, "proposal": proposal}).status_code in (403, 404)  # only the maker
    assert api.delete(f"/contract-requests/{req['id']}", "procurement01").status_code == 204
    assert api.contract("CTR-004")["pending_request"] is None  # discarded: a new request is possible again
    assert api.draft("CTR-004").status_code == 201


def test_initiate_needs_a_document_and_maker_permission(api):
    req = api.draft("CTR-004", with_document=False).json()
    r = api.post(f"/contract-requests/{req['id']}/initiate", "procurement01", json={"expected_row_version": req["row_version"]})
    assert r.status_code == 422 and "document" in r.json()["detail"]["message"].lower()
    assert api.post(f"/contract-requests/{req['id']}/initiate", "finance01", json={"expected_row_version": req["row_version"]}).status_code in (403, 404)


# ---------------------------------------------------------------- review routing


def test_initiate_freezes_revision_and_routes_parallel_reviews(api):
    req = api.submit("CTR-004")
    assert req["status"] == "INITIATED"
    stages = {t["stage"]: t for t in req["revisions"][-1]["tasks"]}
    assert set(stages) == {"FINANCE", "LEGAL"}  # FINAL only after both
    assert all(t["assignee"] != "procurement01" for t in stages.values())  # the maker never reviews
    assert req["revisions"][-1]["submitted_at"]
    edit = api.put(f"/contract-requests/{req['id']}", "procurement01", json={"expected_row_version": req["row_version"], "proposal": req["proposal"]})
    assert edit.status_code == 409  # submitted revisions are frozen
    assert "RENEWAL_SUBMITTED" in api.audit_actions("CTR-004")


def test_authorize_needs_finance_legal_then_final_and_does_not_change_effective_terms(api):
    before = api.contract("CTR-004")["effective"]
    req = api.submit("CTR-004")
    fin = api.task(req, "FINANCE")
    r = api.decide(fin["id"], fin["assignee"], remarks="Within budget")
    assert r.json()["pending_stages"] == ["LEGAL"] and r.json()["next_task"] is None
    leg = api.task(req, "LEGAL")
    r = api.decide(leg["id"], leg["assignee"])
    assert r.json()["next_task"]["stage"] == "FINAL" and r.json()["request_status"] == "INITIATED"  # join: both approved -> FINAL
    final = api.task(api.request(req["id"]), "FINAL")
    r = api.decide(final["id"], final["assignee"])
    assert r.json()["request_status"] == "AUTHORIZED"
    c = api.contract("CTR-004")
    assert c["effective"] == before  # authorization is not signing: the effective terms are untouched
    assert c["record_status"] == "AUTHORIZED" and c["pending_request"]["status"] == "AUTHORIZED"
    assert "RENEWAL_AUTHORIZED" in api.audit_actions("CTR-004")


def test_final_task_cannot_be_decided_before_the_parallel_reviews(api):
    req = api.submit("CTR-004")
    assert not any(t["stage"] == "FINAL" for t in req["revisions"][-1]["tasks"])


def test_reviewer_not_assigned_cannot_decide(api):
    req = api.submit("CTR-004")
    fin = api.task(req, "FINANCE")
    other = "finance02" if fin["assignee"] == "finance01" else "finance01"
    r = api.decide(fin["id"], other)
    assert r.status_code in (403, 404)
    assert api.decide(fin["id"], "procurement01").status_code in (403, 404)
    assert api.decide(fin["id"], "legal01").status_code in (403, 404)
    assert "ACCESS_DENIED" in api.audit_actions()  # the refusals are in the audit history


def test_no_self_approval_by_maker_or_uploader(api, add_user):
    # a person who can both make requests and review Finance steps
    add_user(
        "dual01",
        "Maker Reviewer",
        ["CONTRACTS.VIEW", "CONTRACTS.CREATE", "CONTRACTS.MODIFY", "CONTRACTS.RENEW", "CONTRACTS.INITIATE", "CONTRACTS.AUTHORIZE", "CONTRACTS.DOWNLOAD"],
        stage="FINANCE",
    )
    req = api.submit("CTR-004", user="dual01")
    fin = api.task(req, "FINANCE")
    assert fin["assignee"] != "dual01"  # routing already excludes the maker
    with SessionLocal() as db:  # force the assignment to the maker: the decision itself must still be refused
        t = db.get(ApprovalTask, fin["id"])
        t.assignee_id = api.uid("dual01")
        db.commit()
    r = api.decide(fin["id"], "dual01")
    assert r.status_code == 403 and "self-approval" in r.json()["detail"]["message"].lower()
    assert api.request(req["id"])["revisions"][-1]["tasks"][0]["status"] == "PENDING"
    assert "ACCESS_DENIED" in api.audit_actions("CTR-004")


def test_no_approval_of_a_document_you_uploaded(api, add_user):
    add_user("up01", "Uploader Reviewer", ["CONTRACTS.VIEW", "CONTRACTS.CREATE", "CONTRACTS.AUTHORIZE", "CONTRACTS.DOWNLOAD"], stage="FINANCE")
    api.contract("CTR-004")
    v = api.upload("CTR-004", user="up01").json()  # up01 uploads the agreement, procurement01 makes the request
    e = api.contract("CTR-004")["effective"]
    proposal = {**api.renewal_proposal("CTR-004"), "agreement_version_id": v["version_id"]}
    req = api.post(f"/contracts/{api.cid('CTR-004')}/requests", "procurement01", json={"type": "RENEWAL", "reason": "r", "proposal": proposal}).json()
    api.post(f"/contract-requests/{req['id']}/initiate", "procurement01", json={"expected_row_version": req["row_version"]})
    fin = api.task(api.request(req["id"]), "FINANCE")
    assert fin["assignee"] != "up01" and e
    with SessionLocal() as db:
        db.get(ApprovalTask, fin["id"]).assignee_id = api.uid("up01")
        db.commit()
    r = api.decide(fin["id"], "up01")
    assert r.status_code == 403 and "uploaded" in r.json()["detail"]["message"]


def test_remarks_required_to_reject_or_return(api):
    req = api.submit("CTR-004")
    fin = api.task(req, "FINANCE")
    assert api.decide(fin["id"], fin["assignee"], "REJECT").status_code == 422
    assert api.decide(fin["id"], fin["assignee"], "RETURN", "  ").status_code == 422
    assert api.decide(fin["id"], fin["assignee"], "MAYBE").status_code == 422


def test_reject_closes_the_request_and_keeps_the_effective_record(api):
    before = api.contract("CTR-004")["effective"]
    req = api.submit("CTR-004")
    fin = api.task(req, "FINANCE")
    r = api.decide(fin["id"], fin["assignee"], "REJECT", "Over budget")
    assert r.json()["request_status"] == "REJECTED"
    after = api.request(req["id"])
    assert after["status"] == "REJECTED" and next(t for t in after["revisions"][-1]["tasks"] if t["stage"] == "LEGAL")["status"] == "CANCELLED"
    c = api.contract("CTR-004")
    assert c["effective"] == before and c["pending_request"] is None and c["record_status"] == "REJECTED"
    assert api.decide(fin["id"], fin["assignee"]).status_code == 409  # a decided task is closed
    assert api.draft("CTR-004").status_code == 201  # a new eligible request may be created


def test_return_opens_a_new_revision_and_earlier_approvals_are_not_reused(api):
    req = api.submit("CTR-004")
    fin, leg = api.task(req, "FINANCE"), api.task(req, "LEGAL")
    assert api.decide(fin["id"], fin["assignee"]).status_code == 200  # Finance approves revision 1
    r = api.decide(leg["id"], leg["assignee"], "RETURN", "Attach the schedule")
    assert r.json()["request_status"] == "RETURNED"
    returned = api.request(req["id"])
    assert returned["status"] == "RETURNED" and api.contract("CTR-004")["record_status"] == "RETURNED"
    proposal = {**returned["proposal"], "value": "2700000.00"}
    ed = api.put(f"/contract-requests/{req['id']}", "procurement01", json={"expected_row_version": returned["row_version"], "reason": "Corrected", "proposal": proposal})
    assert ed.status_code == 200 and ed.json()["current_revision"] == 2  # a new editable revision; revision 1 is frozen history
    ed_req = api.request(req["id"])
    i = api.post(f"/contract-requests/{req['id']}/initiate", "procurement01", json={"expected_row_version": ed_req["row_version"]})
    assert i.status_code == 200 and all(t["status"] == "PENDING" for t in i.json()["tasks"])  # fresh tasks, nobody has approved revision 2
    final = api.request(req["id"])
    assert [r["revision_no"] for r in final["revisions"]] == [1, 2]
    assert next(t for t in final["revisions"][0]["tasks"] if t["stage"] == "FINANCE")["status"] == "APPROVED"  # evidence of round 1 is kept
    old = fin["id"]
    assert api.decide(old, fin["assignee"], expected_revision=1).status_code == 409  # a decision on the old round is refused


def test_stale_and_idempotent_decisions(api):
    req = api.submit("CTR-004")
    fin = api.task(req, "FINANCE")
    stale = api.decide(fin["id"], fin["assignee"], expected_row_version=req["row_version"] + 5)
    assert stale.status_code == 409 and stale.json()["detail"]["code"] == "STALE_VERSION"
    first = api.decide(fin["id"], fin["assignee"], "APPROVE", "ok", idempotency_key="decision-1")
    again = api.decide(fin["id"], fin["assignee"], "APPROVE", "ok", idempotency_key="decision-1")
    assert first.status_code == 200 and again.status_code == 200 and again.json() == first.json()  # same payload: same answer, no second decision
    clash = api.decide(fin["id"], fin["assignee"], "APPROVE", "different", idempotency_key="decision-1")
    assert clash.status_code == 409 and clash.json()["detail"]["code"] == "IDEMPOTENCY_CONFLICT"


def test_decision_is_atomic_when_a_later_step_fails(api, monkeypatch):
    req = api.submit("CTR-004")
    fin, leg = api.task(req, "FINANCE"), api.task(req, "LEGAL")
    assert api.decide(fin["id"], fin["assignee"]).status_code == 200

    def boom(*a, **k):
        raise RuntimeError("queue unavailable")

    monkeypatch.setattr(notify, "workflow_notice", boom)
    with pytest.raises(RuntimeError):
        api.decide(leg["id"], leg["assignee"])  # approving Legal would create the FINAL task and notify: all of it must roll back
    after = api.request(req["id"])
    assert next(t for t in after["revisions"][-1]["tasks"] if t["stage"] == "LEGAL")["status"] == "PENDING"
    assert not any(t["stage"] == "FINAL" for t in after["revisions"][-1]["tasks"]) and after["status"] == "INITIATED"


# ---------------------------------------------------------------- restricted reads


def test_users_outside_scope_cannot_read_or_search_a_contract(api):
    cid = api.cid("CTR-004")
    assert api.get(f"/contracts/{cid}", "procurement02").status_code == 404  # not owner, creator or assigned
    assert api.get(f"/contracts/{cid}", "finance01").status_code == 404
    assert api.get(f"/contracts/{cid}/documents", "finance02").status_code == 404
    assert api.get(f"/contracts/{cid}/history", "legal01").status_code == 404
    req = api.submit("CTR-004")
    assert api.get(f"/contract-requests/{req['id']}", "procurement02").status_code == 404
    assigned = api.task(req, "FINANCE")["assignee"]
    unassigned = "finance02" if assigned == "finance01" else "finance01"
    assert api.get(f"/contracts/{cid}", unassigned).status_code == 404
    assert "CTR-004" not in {c["contract_code"] for c in api.get("/contracts?size=200", unassigned).json()["items"]}
    assert "CTR-004" in {c["contract_code"] for c in api.get("/contracts?size=200", assigned).json()["items"]}
    events = api.get("/audit?limit=500", "auditor01").json()["items"]
    assert any(e["action"] == "ACCESS_DENIED" for e in events)  # the denied attempts are recorded


def test_assignment_grants_scoped_access_to_the_reviewer_only(api):
    req = api.submit("CTR-004")
    fin = api.task(req, "FINANCE")
    assert api.get(f"/contracts/{api.cid('CTR-004')}", fin["assignee"]).status_code == 200
    other = "finance02" if fin["assignee"] == "finance01" else "finance01"
    assert api.get(f"/contracts/{api.cid('CTR-004')}", other).status_code == 404


def test_my_reviews_filter_shows_only_assigned_work(api):
    req = api.submit("CTR-004")
    fin = api.task(req, "FINANCE")
    mine = api.get("/contracts?my_reviews=true", fin["assignee"]).json()["items"]
    assert [c["contract_code"] for c in mine] == ["CTR-004"] and "AUTHORIZE" in mine[0]["allowed_actions"] and mine[0]["my_task_id"] == fin["id"]
    assert api.get("/contracts?my_reviews=true", "procurement01").json()["total"] == 0
    assert api.get("/dashboard/summary", fin["assignee"]).json()["my_pending_reviews"] == 1


# ---------------------------------------------------------------- execution and the metadata-only change


def _signed(api, code="CTR-004"):
    return api.upload(code, user="contracts01", name="signed.pdf", doc_type="SIGNED").json()["version_id"]


def test_execution_is_a_separate_gate_with_signed_evidence(api):
    req = api.authorize(api.submit("CTR-004"))
    old = api.contract("CTR-004")["effective"]
    body = {"expected_row_version": req["row_version"], "executed_on": "2026-11-20", "effective_from": "2027-06-01"}
    assert (
        api.post(f"/contract-requests/{req['id']}/execution", "procurement01", json={**body, "signed_document_version_id": _signed(api)}).status_code == 403
    )  # the maker cannot execute
    assert api.post(f"/contract-requests/{req['id']}/execution", "contracts01", json={**body, "signed_document_version_id": 999999}).status_code == 422
    plain = api.upload("CTR-004", name="draft.pdf").json()["version_id"]
    assert api.post(f"/contract-requests/{req['id']}/execution", "contracts01", json={**body, "signed_document_version_id": plain}).status_code == 422  # must be a SIGNED document
    future = api.post(f"/contract-requests/{req['id']}/execution", "contracts01", json={**body, "executed_on": "2026-12-31", "signed_document_version_id": _signed(api)})
    assert future.status_code == 422  # cannot be executed in the future
    r = api.post(f"/contract-requests/{req['id']}/execution", "contracts01", json={**body, "signed_document_version_id": _signed(api)})
    assert r.status_code == 200 and r.json()["execution_status"] == "SCHEDULED" and r.json()["current_contract_unchanged"] is True
    assert api.contract("CTR-004")["effective"] == old  # future-dated: still the old terms


def test_execution_applies_the_approved_snapshot_and_keeps_history(api):
    old = api.contract("CTR-004")["effective"]
    req = api.authorize(api.submit("CTR-004"))
    body = {"expected_row_version": req["row_version"], "executed_on": "2026-11-20", "effective_from": "2026-11-28", "signed_document_version_id": _signed(api)}
    r = api.post(f"/contract-requests/{req['id']}/execution", "contracts01", json=body)
    assert r.status_code == 200 and r.json()["execution_status"] == "APPLIED"
    c = api.contract("CTR-004")
    assert c["effective"]["expiry_date"] != old["expiry_date"] and c["effective"]["value"] == "2600000.00"
    assert c["pending_request"] is None and c["working_status"] == "ACTIVE"
    done = api.request(req["id"])
    assert done["applied_at"] and done["executed_on"] == "2026-11-20"
    assert done["base"]["expiry_date"] == c["effective"]["expiry_date"]  # (the request view shows the current effective record as its base)
    assert "TERMS_APPLIED" in api.audit_actions("CTR-004") and "EXECUTION_RECORDED" in api.audit_actions("CTR-004")
    assert api.draft("CTR-004").status_code == 201  # applied: a new cycle can begin


def test_a_new_contract_activates_only_after_execution(api):
    sup = api.get("/suppliers?search=Brightpath", "procurement02").json()["items"][0]
    body = {
        "supplier_id": sup["id"],
        "title": "Training",
        "type": "MSA",
        "reference": "TRN-1",
        "owner_id": api.uid("procurement02"),
        "start_date": "2026-11-01",
        "expiry_date": "2027-10-31",
        "value": "100000",
        "currency": "INR",
        "renewal_type": "MANUAL",
        "notice_days": 30,
    }
    c = api.post("/contracts", "procurement02", json=body).json()
    code = c["contract_code"]
    api._ids[code] = c["id"]
    v = api.upload(code, user="procurement02").json()["version_id"]
    req = api.get(f"/contracts/{c['id']}", "procurement02").json()["pending_request"]
    prop = {**req["proposal"], "agreement_version_id": v}
    api.put(f"/contract-requests/{req['id']}", "procurement02", json={"expected_row_version": req["row_version"], "proposal": prop})
    cur = api.request(req["id"], "procurement02")
    assert api.post(f"/contract-requests/{req['id']}/initiate", "procurement02", json={"expected_row_version": cur["row_version"]}).status_code == 200
    done = api.authorize(api.request(req["id"], "procurement02"))
    assert api.contract(code)["working_status"] == "PENDING_ACTIVATION"  # approved, not signed
    sv = api.upload(code, user="contracts01", name="signed.pdf", doc_type="SIGNED").json()["version_id"]
    r = api.post(
        f"/contract-requests/{req['id']}/execution",
        "contracts01",
        json={"expected_row_version": done["row_version"], "signed_document_version_id": sv, "executed_on": "2026-11-27", "effective_from": "2026-11-28"},
    )
    assert r.status_code == 200
    assert api.contract(code)["working_status"] == "ACTIVE" and api.contract(code)["effective"]["reference"] == "TRN-1"


def test_metadata_only_change_applies_on_final_authorization(api):
    e = api.contract("CTR-004")["effective"]
    # same agreement document, only the title changes: nothing legal moves, so no signing is needed
    req = api.submit("CTR-004", type="CHANGE", with_document=False, title="Facilities Maintenance (revised title)", agreement_version_id=e["agreement_version_id"])
    done = api.authorize(req)
    assert done["applied_at"] and api.contract("CTR-004")["effective"]["title"] == "Facilities Maintenance (revised title)"
    assert api.contract("CTR-004")["effective"]["expiry_date"] == e["expiry_date"]


def test_a_change_to_dates_or_value_needs_execution(api):
    req = api.submit("CTR-004", type="CHANGE", value="999999.00")
    done = api.authorize(req)
    assert done["applied_at"] is None and api.contract("CTR-004")["effective"]["value"] != "999999.00"


def test_workflow_notifications_go_to_the_right_people(api):
    req = api.submit("CTR-004")
    fin = api.task(req, "FINANCE")
    inbox = api.get("/notifications", fin["assignee"]).json()["items"]
    assert [n["type"] for n in inbox] == ["REVIEW_ASSIGNED"] and inbox[0]["email_delivery_status"] == "QUEUED"
    api.decide(fin["id"], fin["assignee"], "RETURN", "Fix it")
    maker = api.get("/notifications", "procurement01").json()["items"]
    assert "REQUEST_RETURNED" in [n["type"] for n in maker] and "Fix it" in maker[0]["message"]


# ---------------------------------------------------------------- contract description


def test_description_is_optional_validated_and_shown(api):
    c = api.contract("CTR-004")
    assert c["description"].startswith("Cleaning") and c["effective"]["description"] == c["description"]
    assert api.draft("CTR-001", description="x" * 1001).status_code == 422
    assert api.draft("CTR-001", description="   ").status_code == 201  # blank is the same as none
    assert "description" not in api.contract("CTR-001", "procurement01")["pending_request"]["proposal"]


def test_a_description_only_change_is_reviewed_and_applies_like_other_metadata(api):
    e = api.contract("CTR-004")["effective"]
    req = api.submit(
        "CTR-004", type="CHANGE", with_document=False, description="Cleaning and maintenance, now including the new floor.", agreement_version_id=e["agreement_version_id"]
    )
    assert [d["field"] for d in api.request(req["id"])["changes"]] == ["description"]  # reviewers see exactly what changes
    done = api.authorize(req)
    assert done["applied_at"] and api.contract("CTR-004")["description"].endswith("new floor.")
    ev = next(x for x in api.get("/audit?action=TERMS_APPLIED", "auditor01").json()["items"])
    assert ev["old_value"]["description"].startswith("Cleaning, maintenance") and ev["new_value"]["description"].endswith("new floor.")
