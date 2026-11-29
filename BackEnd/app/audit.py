import json
import uuid

from sqlalchemy.orm import Session

from . import clock
from .models import AuditEvent, Contract, User

_SECRET_KEYS = {"password", "password_hash", "token", "secret"}


class Refusal(Exception):
    """A request the rules do not allow. Becomes {"detail": {"code", "message", ...}} with the HTTP status."""

    def __init__(self, status: int, code: str, message: str, extra: dict | None = None):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.extra = extra or {}


def _redact(value):
    if isinstance(value, dict):
        return {k: ("***" if k.lower() in _SECRET_KEYS else _redact(v)) for k, v in value.items()}
    return value


def record(
    db: Session,
    actor: User | None,
    action: str,
    *,
    contract: Contract | None = None,
    contract_id: int | None = None,
    entity_type: str = "",
    entity_id: int | None = None,
    request_id: int | None = None,
    revision_id: int | None = None,
    old: dict | None = None,
    new: dict | None = None,
    details: dict | None = None,
    actor_name: str | None = None,
) -> None:
    db.add(
        AuditEvent(
            at=clock.now(),
            actor_id=actor.id if actor else None,
            actor_name=actor.full_name if actor else (actor_name or "anonymous"),
            entity_type=entity_type,
            entity_id=entity_id,
            contract_id=contract.id if contract else contract_id,
            request_id=request_id,
            revision_id=revision_id,
            action=action,
            old_value=json.dumps(_redact(old), default=str) if old is not None else None,
            new_value=json.dumps(_redact(new), default=str) if new is not None else None,
            details=json.dumps(_redact(details or {}), default=str),
            correlation_id=str(uuid.uuid4()),
        )
    )


def refuse(
    db: Session,
    actor: User | None,
    status: int,
    code: str,
    message: str,
    *,
    contract: Contract | None = None,
    entity_type: str = "",
    entity_id: int | None = None,
    details: dict | None = None,
    extra: dict | None = None,
    audit: str | None = "ACCESS_DENIED",
) -> None:
    """Keep evidence of a refused attempt (committed) before raising, so a denial leaves a trail even though it fails."""
    if audit:
        record(db, actor, audit, contract=contract, entity_type=entity_type, entity_id=entity_id, details={**(details or {}), "code": code, "reason": message})
        db.commit()
    raise Refusal(status, code, message, extra)
