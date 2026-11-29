"""
Synthetic data for the demo and the tests (nothing here is real). Dates are relative to "today", so the dashboard always shows
one contract just inside its notice window and one already past it. `workflow=True` also leaves a few requests in flight.
"""

import json
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import clock, contracts, notify, storage
from .config import settings
from .models import (
    ACTIVE,
    ALL_RECORDS,
    AUTHORIZED,
    OWN_ASSIGNED,
    Contract,
    ContractDocument,
    ContractRequest,
    DocumentVersion,
    Permission,
    RequestRevision,
    Role,
    RolePermission,
    Supplier,
    User,
)
from .security import hash_password
from .suppliers import name_key, reg_norm

PERMISSIONS = {
    "DASHBOARD": ["VIEW"],
    "SUPPLIERS": ["CREATE", "VIEW", "MODIFY"],
    "CONTRACTS": ["CREATE", "VIEW", "MODIFY", "INITIATE", "AUTHORIZE", "DELETE", "RENEW", "REVISE", "DOWNLOAD", "EXECUTE"],
    "USERS": ["CREATE", "VIEW", "MODIFY"],
    "ROLES": ["CREATE", "VIEW", "MODIFY"],
    "AUDIT_HISTORY": ["VIEW", "DOWNLOAD"],
    "SETTINGS": ["VIEW", "MODIFY"],
    "NOTIFICATION_DELIVERY": ["VIEW", "RETRY"],
}
_REVIEWER = ["DASHBOARD.VIEW", "SUPPLIERS.VIEW", "CONTRACTS.VIEW", "CONTRACTS.AUTHORIZE", "CONTRACTS.DOWNLOAD"]
ROLES = [
    # name, description, scope, review stage, permissions
    (
        "Procurement Officer",
        "Supplier and contract maintenance",
        OWN_ASSIGNED,
        None,
        [
            "DASHBOARD.VIEW",
            "SUPPLIERS.CREATE",
            "SUPPLIERS.VIEW",
            "SUPPLIERS.MODIFY",
            "CONTRACTS.CREATE",
            "CONTRACTS.VIEW",
            "CONTRACTS.MODIFY",
            "CONTRACTS.INITIATE",
            "CONTRACTS.DELETE",
            "CONTRACTS.RENEW",
            "CONTRACTS.REVISE",
            "CONTRACTS.DOWNLOAD",
        ],
    ),
    ("Finance Reviewer", "Commercial review", OWN_ASSIGNED, "FINANCE", _REVIEWER),
    ("Legal Reviewer", "Terms review", OWN_ASSIGNED, "LEGAL", _REVIEWER),
    ("Business Approver", "Final decision after Finance and Legal", OWN_ASSIGNED, "FINAL", _REVIEWER),
    (
        "Contract Administrator",
        "Records signed execution (separate from approval)",
        ALL_RECORDS,
        None,
        ["DASHBOARD.VIEW", "SUPPLIERS.VIEW", "CONTRACTS.VIEW", "CONTRACTS.EXECUTE", "CONTRACTS.DOWNLOAD"],
    ),
    ("Procurement Manager", "Read-only oversight and overdue escalation", ALL_RECORDS, None, ["DASHBOARD.VIEW", "SUPPLIERS.VIEW", "CONTRACTS.VIEW", "CONTRACTS.DOWNLOAD"]),
    (
        "Auditor",
        "Read-only audit access",
        ALL_RECORDS,
        None,
        ["DASHBOARD.VIEW", "SUPPLIERS.VIEW", "CONTRACTS.VIEW", "AUDIT_HISTORY.VIEW", "AUDIT_HISTORY.DOWNLOAD", "NOTIFICATION_DELIVERY.VIEW"],
    ),
    (
        "Administrator",
        "Users, roles, settings and delivery logs (no contract access)",
        ALL_RECORDS,
        None,
        [
            "DASHBOARD.VIEW",
            "USERS.CREATE",
            "USERS.VIEW",
            "USERS.MODIFY",
            "ROLES.CREATE",
            "ROLES.VIEW",
            "ROLES.MODIFY",
            "AUDIT_HISTORY.VIEW",
            "SETTINGS.VIEW",
            "SETTINGS.MODIFY",
            "NOTIFICATION_DELIVERY.VIEW",
            "NOTIFICATION_DELIVERY.RETRY",
        ],
    ),
]
USERS = [  # username, full name, department, role
    ("admin.maker", "Admin Maker", "IT Administration", "Administrator"),
    ("procurement01", "Arun Kumar", "Procurement", "Procurement Officer"),
    ("procurement02", "Priya Nair", "Procurement", "Procurement Officer"),
    ("finance01", "Farhan Ali", "Finance", "Finance Reviewer"),
    ("finance02", "Fiona Walsh", "Finance", "Finance Reviewer"),
    ("legal01", "Lena Fischer", "Legal", "Legal Reviewer"),
    ("legal02", "Laura Kim", "Legal", "Legal Reviewer"),
    ("business01", "Bhavna Rao", "Business", "Business Approver"),
    ("contracts01", "Chandra Sekhar", "Contract Administration", "Contract Administrator"),
    ("manager01", "Meera Iyer", "Procurement", "Procurement Manager"),
    ("auditor01", "Anil Auditor", "Internal Audit", "Auditor"),
]
SUPPLIERS = [  # name, category, registration id, contact, owner
    ("Apex IT Services Pvt. Ltd.", "IT Services", "REG-10001", "Arun Kumar", "procurement01"),
    ("Vertex Software Pvt. Ltd.", "Software", "REG-10002", "Maya Chen", "procurement02"),
    ("Orbit Logistics Pvt. Ltd.", "Logistics", "REG-10003", "Sean Doyle", "procurement01"),
    ("Meridian Facilities Pvt. Ltd.", "Facilities", "REG-10004", "Joan Pike", "procurement01"),
    ("Sable Security Pvt. Ltd.", "Security", "REG-10005", "Ana Silva", "procurement02"),
    ("Brightpath Training Pvt. Ltd.", "Training", "REG-10006", "Hugo Marsh", "procurement02"),  # no contract yet: visible to its owner only
]
PDF = b"%PDF-1.4\n% synthetic agreement for the demo\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n"


def seed_permissions_and_roles(db: Session) -> dict[str, Role]:
    perms = {}
    for module, actions in PERMISSIONS.items():
        for a in actions:
            p = Permission(module_code=module, action_code=a, description=f"{module.replace('_', ' ').title()} / {a.title()}")
            db.add(p)
            perms[f"{module}.{a}"] = p
    db.flush()
    roles = {}
    for name, desc, scope, stage, codes in ROLES:
        r = Role(role_name=name, description=desc, access_scope=scope, review_stage=stage)
        db.add(r)
        db.flush()
        r.grants = [RolePermission(role_id=r.id, permission_id=perms[c].id, permission=perms[c], granted_at=clock.now()) for c in codes]
        roles[name] = r
    db.flush()
    return roles


def seed_if_empty(db: Session, workflow: bool = False) -> bool:
    if db.scalar(select(func.count()).select_from(User)):
        return False
    today = clock.today()
    roles = seed_permissions_and_roles(db)
    demo_hash = hash_password(settings.seed_password)  # one demo password for every seeded user, so hash it once
    users: dict[str, User] = {}
    for username, full_name, dept, role in USERS:
        u = User(
            username=username,
            full_name=full_name,
            department=dept,
            email=f"{username}@northstar.example",
            role_id=roles[role].id,
            password_hash=demo_hash,
            force_change=False,
            working_status="ACTIVE",
            record_status="AUTHORIZED",
        )
        u.role = roles[role]
        db.add(u)
        users[username] = u
    db.flush()
    # a user whose account is created but not yet active: cannot sign in until an administrator activates it
    pending = User(
        username="legal03",
        full_name="Lakshmi Rao",
        department="Legal",
        email="legal03@northstar.example",
        role_id=roles["Legal Reviewer"].id,
        password_hash=demo_hash,
        working_status="INACTIVE",
        record_status="AUTHORIZED",
    )
    db.add(pending)
    now = clock.now()
    suppliers: dict[str, Supplier] = {}
    for i, (name, category, reg, contact, owner) in enumerate(SUPPLIERS, 1):
        s = Supplier(
            supplier_code=f"SUP-{i:04d}",
            legal_name=name,
            name_key=name_key(name),
            category=category,
            country="IN",
            registration_id=reg,
            registration_norm=reg_norm(reg),
            contact_name=contact,
            email=f"contact@{name_key(name)[:12]}.example",
            phone="+91 90000 00000",
            address="12 Example Road, Chennai",
            owner_id=users[owner].id,
            working_status=ACTIVE,
            created_at=now,
            updated_at=now,
        )
        db.add(s)
        suppliers[name] = s
    db.flush()

    def effective_contract(code, supplier, title, ref, owner, creator, expiry_in, notice_days, value, ctype="MSA", started_ago=330, description=""):
        """An already-effective agreement: authorized request, signed document and applied revision."""
        c = Contract(contract_code=code, supplier_id=suppliers[supplier].id, owner_id=users[owner].id, created_by=users[creator].id, working_status=ACTIVE, created_at=now)
        db.add(c)
        db.flush()
        agreement = ContractDocument(contract_id=c.id, document_type="AGREEMENT", title=title, created_at=now)
        signed_doc = ContractDocument(contract_id=c.id, document_type="SIGNED", title=f"{title} (signed)", created_at=now)
        db.add_all([agreement, signed_doc])
        db.flush()
        versions = []
        for doc, fname in ((agreement, f"{code}_agreement_v1.pdf"), (signed_doc, f"{code}_signed_v1.pdf")):
            key, sha = storage.save(PDF + code.encode())
            v = DocumentVersion(
                document_id=doc.id,
                version_no=1,
                file_key=key,
                file_name=fname,
                mime_type="application/pdf",
                size_bytes=len(PDF) + len(code),
                sha256=sha,
                uploaded_by=users[creator].id,
                uploaded_at=now,
            )
            db.add(v)
            versions.append(v)
        db.flush()
        terms = {
            "title": title,
            "type": ctype,
            "reference": ref,
            "owner_id": users[owner].id,
            "start_date": (today - timedelta(days=started_ago)).isoformat(),
            "expiry_date": (today + timedelta(days=expiry_in)).isoformat(),
            "value": f"{value:.2f}",
            "currency": "INR",
            "renewal_type": "MANUAL",
            "notice_days": notice_days,
            "agreement_version_id": versions[0].id,
        }
        if description:
            terms["description"] = description
        req = ContractRequest(
            request_code=f"REQ-S{c.id:03d}",
            contract_id=c.id,
            type="NEW",
            status=AUTHORIZED,
            cycle_key=terms["expiry_date"],
            created_by=users[creator].id,
            applied_at=now,
            executed_on=today - timedelta(days=started_ago),
            effective_from=today - timedelta(days=started_ago),
            signed_document_version_id=versions[1].id,
            execution_actor_id=users["contracts01"].id,
            created_at=now,
            updated_at=now,
        )
        db.add(req)
        db.flush()
        rev = RequestRevision(
            request_id=req.id,
            contract_id=c.id,
            revision_no=1,
            agreement_version_id=versions[0].id,
            snapshot=json.dumps(terms),
            reason="Original agreement",
            submitted_by=users[creator].id,
            submitted_at=now,
        )
        db.add(rev)
        db.flush()
        req.current_revision_id = c.effective_revision_id = c.authorized_revision_id = rev.id
        return c

    # notice deadline = expiry - notice days: CTR-001 is 3 days away, CTR-002 17 days, CTR-003 already 10 days past
    effective_contract(
        "CTR-001",
        "Apex IT Services Pvt. Ltd.",
        "Managed IT Support",
        "MSA-2026-001",
        "procurement01",
        "procurement01",
        33,
        30,
        2500000,
        description="24x7 managed IT support, monitoring and service desk for head-office systems.",
    )
    effective_contract(
        "CTR-002",
        "Vertex Software Pvt. Ltd.",
        "Software Licence",
        "LIC-2026-014",
        "procurement02",
        "procurement02",
        47,
        30,
        1100000,
        "Licence",
        description="Annual licence for the planning software, including upgrades and vendor support.",
    )
    effective_contract(
        "CTR-003",
        "Orbit Logistics Pvt. Ltd.",
        "Courier SLA",
        "SLA-2026-003",
        "procurement01",
        "procurement01",
        20,
        30,
        1800000,
        "SLA",
        description="Courier and same-day delivery service levels for inter-office and customer shipments.",
    )
    effective_contract(
        "CTR-004",
        "Meridian Facilities Pvt. Ltd.",
        "Facilities Maintenance",
        "MSA-2026-004",
        "procurement01",
        "procurement01",
        200,
        60,
        900000,
        description="Cleaning, maintenance and minor repairs for the facilities across both floors.",
    )
    effective_contract(
        "CTR-005",
        "Sable Security Pvt. Ltd.",
        "Penetration Testing",
        "MSA-2026-005",
        "procurement02",
        "procurement02",
        120,
        30,
        560000,
        "Consulting",
        description="Twice-yearly penetration tests of external and internal systems, with remediation review.",
    )
    db.flush()

    cfg = notify.get_settings(db)
    cfg.escalation_user_id = users["manager01"].id
    db.commit()
    if workflow:
        _seed_workflow(db, users, today)
    return True


def _seed_workflow(db: Session, users: dict[str, User], today) -> None:
    """Requests in flight for the demo: a renewal half-approved, a revision awaiting Finance and Legal, and a returned change."""

    def renewal_terms(c: Contract, **over):
        e = dict(c.effective)
        e.pop("agreement_version_id", None)
        return {**e, **over}

    def upload(user, c, name):
        return contracts.upload_document(db, user, c.id, name, PDF + name.encode(), "AGREEMENT", name, None)

    q = lambda code: db.scalar(select(Contract).where(Contract.contract_code == code))  # noqa: E731
    c2, c3, c5 = q("CTR-002"), q("CTR-003"), q("CTR-005")
    p2, p1 = users["procurement02"], users["procurement01"]
    # CTR-002 renewal, Finance already approved
    doc = upload(p2, c2, "Vertex_renewal_v2.pdf")
    exp = today + timedelta(days=47)
    req = contracts.create_request(
        db,
        p2,
        c2.id,
        "RENEWAL",
        "Continued business requirement",
        renewal_terms(c2, start_date=(exp + timedelta(days=1)).isoformat(), expiry_date=(exp + timedelta(days=366)).isoformat(), value="1200000.00", agreement_version_id=doc.id),
    )
    contracts.initiate(db, p2, req.id, req.row_version)
    task = next(t for t in req.current_revision.tasks if t.stage == "FINANCE")
    contracts.decide(db, task.assignee, task.id, "APPROVE", "Within budget", 1, None, None)
    # CTR-003 revision awaiting both reviews
    doc = upload(p1, c3, "Orbit_SLA_v2.pdf")
    req = contracts.create_request(db, p1, c3.id, "REVISION", "Revised payment terms", renewal_terms(c3, agreement_version_id=doc.id))
    contracts.initiate(db, p1, req.id, req.row_version)
    # CTR-005 change returned by Legal for correction
    doc = upload(p2, c5, "Sable_change_v2.pdf")
    req = contracts.create_request(db, p2, c5.id, "CHANGE", "Reference correction", renewal_terms(c5, reference="MSA-2026-005A", agreement_version_id=doc.id))
    contracts.initiate(db, p2, req.id, req.row_version)
    legal = next(t for t in req.current_revision.tasks if t.stage == "LEGAL")
    contracts.decide(db, legal.assignee, legal.id, "RETURN", "Please attach the corrected schedule", 1, None, None)
