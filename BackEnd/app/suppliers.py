"""Supplier master: register, maintain, never duplicate. Unique on country + normalised registration id and on the normalised legal name."""

import difflib
import re

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import access, clock
from .audit import Refusal, record, refuse
from .models import ACTIVE, Contract, Supplier, User

_SUFFIXES = {"ltd", "limited", "llc", "inc", "incorporated", "plc", "gmbh", "co", "corp", "corporation", "company", "pty", "sa", "bv", "ag", "llp", "lp", "pvt", "private"}
CATEGORIES = ["IT Services", "Software", "Logistics", "Facilities", "Advisory", "Security", "Training", "Other"]


def name_key(name: str) -> str:
    """'Apex IT Services Pvt. Ltd.' and 'APEX I.T. SERVICES' are one supplier: lower case, no punctuation, no company suffix."""
    words = [w for w in re.findall(r"[a-z0-9]+", name.lower().replace("&", " and ")) if w not in _SUFFIXES]
    return "".join(words)


def reg_norm(value: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", (value or "").upper())


def _need(user: User, db: Session, code: str, what: str, supplier: Supplier | None = None) -> None:
    if not user.can(code):
        refuse(
            db, user, 403, "FORBIDDEN", f"You do not have permission to {what}", entity_type="supplier", entity_id=supplier.id if supplier else None, details={"attempted": code}
        )


def view(s: Supplier, contract_count: int = 0) -> dict:
    return {
        "id": s.id,
        "supplier_code": s.supplier_code,
        "legal_name": s.legal_name,
        "category": s.category,
        "country": s.country,
        "registration_id": s.registration_id,
        "tax_id": s.tax_id,
        "contact_name": s.contact_name,
        "email": s.email,
        "phone": s.phone,
        "address": s.address,
        "owner_id": s.owner_id,
        "owner_name": s.owner.full_name,
        "working_status": s.working_status,
        "contract_count": contract_count,
        "row_version": s.row_version,
    }


def _counts(db: Session, user: User, ids: list[int]) -> dict[int, int]:
    if not ids:
        return {}
    rows = db.execute(select(Contract.supplier_id, func.count()).where(Contract.supplier_id.in_(ids), access.visible_contracts_filter(user)).group_by(Contract.supplier_id))
    return {sid: n for sid, n in rows}


def list_suppliers(db: Session, user: User, search: str, category: str, status: str, page: int, size: int) -> dict:
    _need(user, db, "SUPPLIERS.VIEW", "view suppliers")
    stmt = select(Supplier).where(access.visible_suppliers_filter(user))
    q = search.strip().lower()
    if q:
        like = f"%{q}%"
        stmt = stmt.where(func.lower(Supplier.legal_name + " " + Supplier.supplier_code + " " + Supplier.registration_id).like(like))
    if category:
        stmt = stmt.where(Supplier.category == category)
    if status:
        stmt = stmt.where(Supplier.working_status == status)
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = list(db.scalars(stmt.order_by(Supplier.supplier_code).offset((page - 1) * size).limit(size)))
    counts = _counts(db, user, [s.id for s in rows])
    return {"total": total, "page": page, "size": size, "items": [view(s, counts.get(s.id, 0)) for s in rows]}


def get_supplier(db: Session, user: User, supplier_id: int) -> Supplier:
    _need(user, db, "SUPPLIERS.VIEW", "view suppliers")
    s = db.get(Supplier, supplier_id)
    if s is None or not access.can_view_supplier(db, user, s):
        raise Refusal(404, "NOT_FOUND", "Supplier not found")
    return s


def _clean(v) -> str:
    return (v or "").strip()


def _validate(data: dict) -> dict:
    d = {k: _clean(data.get(k)) for k in ("legal_name", "category", "country", "registration_id", "tax_id", "contact_name", "email", "phone", "address")}
    missing = [k for k in ("legal_name", "category", "country", "registration_id", "contact_name", "email", "phone", "address") if not d[k]]
    if missing:
        raise Refusal(422, "VALIDATION_ERROR", f"Required: {', '.join(missing)}", {"fields": missing})
    if not name_key(d["legal_name"]):
        raise Refusal(422, "VALIDATION_ERROR", "Legal name is required")
    if not re.fullmatch(r"[A-Za-z]{2}", d["country"]):
        raise Refusal(422, "VALIDATION_ERROR", "Country must be a 2-letter code")
    d["country"] = d["country"].upper()
    if not reg_norm(d["registration_id"]):
        raise Refusal(422, "VALIDATION_ERROR", "Registration ID is not valid")
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", d["email"]):
        raise Refusal(422, "VALIDATION_ERROR", "Email is not valid")
    return d


def _conflicts(db: Session, user: User, d: dict, exclude_id: int | None) -> tuple[Supplier | None, list[str], list[Supplier]]:
    """Exact duplicate: same country+registration, or same normalised name. Similar: close name (warning only, acknowledged by the maker)."""
    key, norm = name_key(d["legal_name"]), reg_norm(d["registration_id"])
    exact, reasons, similar = None, [], []
    for s in db.scalars(select(Supplier)):
        if s.id == exclude_id:
            continue
        r = []
        if s.country == d["country"] and s.registration_norm == norm:
            r.append("same registration ID in this country")
        if s.name_key == key:
            r.append("same legal name")
        if r and exact is None:
            exact, reasons = s, r
        elif not r and difflib.SequenceMatcher(None, key, s.name_key).ratio() >= 0.82:
            similar.append(s)
    return exact, reasons, similar


def _shown(db: Session, user: User, s: Supplier) -> dict:
    """A conflict never leaks a supplier the caller cannot see."""
    ok = access.can_view_supplier(db, user, s)
    return {"id": s.id if ok else None, "supplier_code": s.supplier_code if ok else None, "legal_name": s.legal_name if ok else "an existing supplier"}


def check(db: Session, user: User, data: dict, exclude_id: int | None = None) -> dict:
    _need(user, db, "SUPPLIERS.VIEW", "view suppliers")
    if not name_key(data.get("legal_name", "")):
        return {"duplicates": [], "similar": []}
    d = {"legal_name": data.get("legal_name", ""), "country": _clean(data.get("country")).upper() or "--", "registration_id": data.get("registration_id", "") or ""}
    exact, reasons, similar = _conflicts(db, user, d, exclude_id)
    return {"duplicates": [{**_shown(db, user, exact), "reasons": reasons}] if exact else [], "similar": [_shown(db, user, s) for s in similar]}


def create(db: Session, user: User, data: dict, ack: bool) -> tuple[Supplier, list[dict]]:
    _need(user, db, "SUPPLIERS.CREATE", "register suppliers")
    d = _validate(data)
    owner = db.get(User, data.get("owner_id") or user.id)
    if owner is None or not owner.active:
        raise Refusal(422, "VALIDATION_ERROR", "The supplier owner must be an active user")
    exact, reasons, similar = _conflicts(db, user, d, None)
    if exact:
        record(db, user, "SUPPLIER_DUPLICATE_BLOCKED", entity_type="supplier", entity_id=exact.id, details={"attempted": d["legal_name"], "reasons": reasons})
        db.commit()
        raise Refusal(
            409,
            "DUPLICATE_SUPPLIER",
            f"This looks like a duplicate of '{_shown(db, user, exact)['legal_name']}' ({', '.join(reasons)}). Open the existing record instead.",
            {"duplicate_of": _shown(db, user, exact), "reasons": reasons},
        )
    warnings = [_shown(db, user, s) for s in similar]
    if warnings and not ack:
        record(db, user, "SUPPLIER_SIMILAR_WARNING", entity_type="supplier", details={"attempted": d["legal_name"], "similar": [w["legal_name"] for w in warnings]})
        db.commit()
        raise Refusal(409, "POTENTIAL_DUPLICATE", "A similar supplier name exists. Verify it, then resubmit with duplicate_warning_ack=true.", {"similar": warnings})
    now = clock.now()
    nxt = (db.scalar(select(func.max(Supplier.id))) or 0) + 1
    s = Supplier(
        supplier_code=f"SUP-{nxt:04d}",
        legal_name=d["legal_name"],
        name_key=name_key(d["legal_name"]),
        category=d["category"],
        country=d["country"],
        registration_id=d["registration_id"],
        registration_norm=reg_norm(d["registration_id"]),
        tax_id=d["tax_id"] or None,
        contact_name=d["contact_name"],
        email=d["email"],
        phone=d["phone"],
        address=d["address"],
        owner_id=owner.id,
        working_status=ACTIVE,
        created_at=now,
        updated_at=now,
    )
    db.add(s)
    db.flush()
    s.owner = owner
    record(
        db,
        user,
        "SUPPLIER_CREATED",
        entity_type="supplier",
        entity_id=s.id,
        new={"legal_name": s.legal_name, "supplier_code": s.supplier_code},
        details={"acknowledged_similar": bool(warnings)},
    )
    db.commit()
    return s, warnings


def _stale(s: Supplier, expected: int) -> None:
    if s.row_version != expected:
        raise Refusal(409, "STALE_VERSION", "Record changed; refresh.", {"current_row_version": s.row_version})


def update(db: Session, user: User, supplier_id: int, data: dict, ack: bool) -> Supplier:
    s = get_supplier(db, user, supplier_id)
    _need(user, db, "SUPPLIERS.MODIFY", "maintain suppliers", s)
    _stale(s, data.get("expected_row_version", -1))
    d = _validate({**{k: getattr(s, k) for k in ("legal_name", "category", "country", "registration_id", "tax_id", "contact_name", "email", "phone", "address")}, **data})
    exact, reasons, similar = _conflicts(db, user, d, s.id)
    if exact:
        record(db, user, "SUPPLIER_DUPLICATE_BLOCKED", entity_type="supplier", entity_id=s.id, details={"attempted": d["legal_name"], "reasons": reasons})
        db.commit()
        raise Refusal(
            409,
            "DUPLICATE_SUPPLIER",
            f"These details would duplicate '{_shown(db, user, exact)['legal_name']}' ({', '.join(reasons)}).",
            {"duplicate_of": _shown(db, user, exact), "reasons": reasons},
        )
    if similar and not ack and d["legal_name"] != s.legal_name:
        raise Refusal(
            409,
            "POTENTIAL_DUPLICATE",
            "A similar supplier name exists. Verify it, then resubmit with duplicate_warning_ack=true.",
            {"similar": [_shown(db, user, x) for x in similar]},
        )
    owner_id = data.get("owner_id", s.owner_id)
    if owner_id != s.owner_id:
        o = db.get(User, owner_id)
        if o is None or not o.active:
            raise Refusal(422, "VALIDATION_ERROR", "The supplier owner must be an active user")
    changes = {}
    for f, new in {**d, "owner_id": owner_id}.items():
        new = new or None if f == "tax_id" else new
        if getattr(s, f) != new:
            changes[f] = {"from": getattr(s, f), "to": new}
            setattr(s, f, new)
    if changes:
        s.name_key, s.registration_norm = name_key(s.legal_name), reg_norm(s.registration_id)
        s.row_version += 1
        s.updated_at = clock.now()
        record(db, user, "SUPPLIER_UPDATED", entity_type="supplier", entity_id=s.id, old={k: v["from"] for k, v in changes.items()}, new={k: v["to"] for k, v in changes.items()})
    db.commit()
    return s


def deactivate(db: Session, user: User, supplier_id: int, expected: int) -> Supplier:
    """Disables a supplier for new contracts. The supplier and its contracts are kept."""
    s = get_supplier(db, user, supplier_id)
    _need(user, db, "SUPPLIERS.MODIFY", "maintain suppliers", s)
    _stale(s, expected)
    if s.working_status != "INACTIVE":
        s.working_status = "INACTIVE"
        s.row_version += 1
        s.updated_at = clock.now()
        record(db, user, "SUPPLIER_DEACTIVATED", entity_type="supplier", entity_id=s.id)
    db.commit()
    return s


def supplier_contracts(db: Session, user: User, s: Supplier) -> list[Contract]:
    return list(db.scalars(select(Contract).where(Contract.supplier_id == s.id, access.visible_contracts_filter(user)).order_by(Contract.contract_code)))
