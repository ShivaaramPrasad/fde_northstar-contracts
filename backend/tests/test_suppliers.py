"""Supplier master: register, maintain, never duplicate (V4 pages 14, 24-26)."""

import pytest

NEW = {
    "legal_name": "Zenith Cloud Pvt. Ltd.",
    "category": "IT Services",
    "country": "IN",
    "registration_id": "REG-20001",
    "contact_name": "Ravi",
    "email": "ravi@zenith.example",
    "phone": "+91 90000 00001",
    "address": "1 Test Road",
}


def create(api, user="procurement01", **over):
    return api.post("/suppliers", user, json={**NEW, **over})


def test_register_supplier_generates_a_code_and_audits(api):
    r = create(api)
    assert r.status_code == 201 and r.json()["supplier_code"].startswith("SUP-") and r.json()["row_version"] == 1 and r.json()["warnings"] == []
    got = api.get(f"/suppliers/{r.json()['id']}", "procurement01").json()
    assert got["legal_name"] == NEW["legal_name"] and got["working_status"] == "ACTIVE" and got["contracts"] == []
    assert "SUPPLIER_CREATED" in api.audit_actions()


@pytest.mark.parametrize("variant", [{"registration_id": "reg 10001"}, {"registration_id": "REG-10001 "}, {"registration_id": "r.e.g-10001"}])
def test_same_country_and_registration_is_blocked_however_it_is_written(api, variant):
    r = create(api, **variant)
    assert r.status_code == 409 and r.json()["detail"]["code"] == "DUPLICATE_SUPPLIER"
    assert "SUPPLIER_DUPLICATE_BLOCKED" in api.audit_actions()


@pytest.mark.parametrize("name", ["APEX IT SERVICES", "Apex I.T. Services Limited", "apex it services pvt ltd"])
def test_same_legal_name_is_blocked_whatever_the_formatting(api, name):
    r = create(api, legal_name=name, registration_id="REG-99999")
    assert r.status_code == 409 and "same legal name" in r.json()["detail"]["reasons"]


def test_same_registration_in_another_country_is_a_different_supplier(api):
    assert create(api, registration_id="REG-10001", country="GB", legal_name="Other Co").status_code == 201


def test_similar_name_warns_and_needs_acknowledgement(api):
    r = create(api, legal_name="Apex IT Service Pvt. Ltd", registration_id="REG-30001")
    assert r.status_code == 409 and r.json()["detail"]["code"] == "POTENTIAL_DUPLICATE" and r.json()["detail"]["similar"]
    ok = create(api, legal_name="Apex IT Service Pvt. Ltd", registration_id="REG-30001", duplicate_warning_ack=True)
    assert ok.status_code == 201 and ok.json()["warnings"]  # verified by the maker; recorded
    assert "SUPPLIER_SIMILAR_WARNING" in api.audit_actions()


def test_live_duplicate_check(api):
    r = api.post("/suppliers/check", "procurement01", json={"legal_name": "APEX IT SERVICES", "country": "IN", "registration_id": "REG-77777"}).json()
    assert r["duplicates"][0]["legal_name"] == "Apex IT Services Pvt. Ltd." and "same legal name" in r["duplicates"][0]["reasons"]
    assert api.post("/suppliers/check", "procurement01", json={"legal_name": "Completely New Name", "country": "IN", "registration_id": "REG-1"}).json() == {
        "duplicates": [],
        "similar": [],
    }


@pytest.mark.parametrize(
    "over,expect",
    [
        ({"legal_name": ""}, "Required"),
        ({"email": "nope"}, "Email"),
        ({"country": "India"}, "2-letter"),
        ({"registration_id": "---"}, "Registration"),
        ({"address": ""}, "Required"),
    ],
)
def test_required_fields_are_validated(api, over, expect):
    r = create(api, **over)
    assert r.status_code == 422 and expect in r.json()["detail"]["message"]


def test_update_uses_row_version_and_keeps_audit_values(api):
    s = create(api).json()
    ok = api.put(f"/suppliers/{s['id']}", "procurement01", json={**NEW, "expected_row_version": 1, "email": "ops@zenith.example"})
    assert ok.status_code == 200 and ok.json()["row_version"] == 2
    stale = api.put(f"/suppliers/{s['id']}", "procurement01", json={**NEW, "expected_row_version": 1})
    assert stale.status_code == 409 and stale.json()["detail"] == {"code": "STALE_VERSION", "message": "Record changed; refresh.", "current_row_version": 2}
    event = next(e for e in api.get("/audit?action=SUPPLIER_UPDATED", "auditor01").json()["items"])
    assert event["old_value"] == {"email": "ravi@zenith.example"} and event["new_value"] == {"email": "ops@zenith.example"}


def test_update_cannot_create_a_duplicate(api):
    s = create(api).json()
    r = api.put(f"/suppliers/{s['id']}", "procurement01", json={**NEW, "expected_row_version": 1, "registration_id": "REG-10001"})
    assert r.status_code == 409 and r.json()["detail"]["code"] == "DUPLICATE_SUPPLIER"


def test_deactivate_keeps_the_supplier_and_its_contracts(api):
    apex = api.get("/suppliers?search=Apex", "procurement01").json()["items"][0]
    r = api.post(f"/suppliers/{apex['id']}/deactivate", "procurement01", json={"expected_row_version": apex["row_version"]})
    assert r.status_code == 200 and r.json()["working_status"] == "INACTIVE"
    got = api.get(f"/suppliers/{apex['id']}", "procurement01").json()  # still searchable, contracts still linked
    assert got["working_status"] == "INACTIVE" and got["contracts"][0]["contract_code"] == "CTR-001"
    assert api.get("/suppliers?status=INACTIVE", "procurement01").json()["total"] == 1


def test_supplier_permissions(api):
    r = create(api, user="finance01")
    assert r.status_code == 403 and r.json()["detail"]["code"] == "FORBIDDEN"
    assert api.post("/suppliers", json=NEW).status_code == 401
    assert "ACCESS_DENIED" in api.audit_actions()


def test_suppliers_are_scoped_and_conflicts_do_not_leak_hidden_records(api):
    apex = api.get("/suppliers?search=Apex", "procurement01").json()["items"][0]
    assert api.get(f"/suppliers/{apex['id']}", "procurement02").status_code == 404  # owned and contracted by someone else
    names = [s["legal_name"] for s in api.get("/suppliers", "procurement02").json()["items"]]
    assert "Apex IT Services Pvt. Ltd." not in names and "Vertex Software Pvt. Ltd." in names
    dup = api.post("/suppliers", "procurement02", json={**NEW, "legal_name": "Apex IT Services", "registration_id": "REG-55555"})
    assert dup.status_code == 409 and dup.json()["detail"]["duplicate_of"] == {"id": None, "supplier_code": None, "legal_name": "an existing supplier"}
    assert api.get("/suppliers", "auditor01").json()["total"] == 6  # all-records scope sees every supplier
    assert api.get("/suppliers", "finance01").json()["total"] == 0  # reviewers see suppliers only through contracts they are assigned
    assert api.get("/suppliers/1", "legal01").status_code == 404


def test_pagination_and_filters(api):
    page = api.get("/suppliers?size=2&page=2", "auditor01").json()
    assert page["total"] == 6 and len(page["items"]) == 2 and page["page"] == 2
    assert api.get("/suppliers?category=Security", "auditor01").json()["total"] == 1
    assert api.get("/suppliers?search=REG-10003", "auditor01").json()["items"][0]["legal_name"].startswith("Orbit")
