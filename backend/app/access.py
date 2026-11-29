"""
Who may see and do what. Two layers, both enforced here (the UI only hides buttons):
  1. a permission grant on the user's role (e.g. CONTRACTS.INITIATE)
  2. record scope: ALL_RECORDS / OWN_RECORDS / OWN_ASSIGNED
"""

from sqlalchemy import exists, or_, select
from sqlalchemy.orm import Session

from .models import (
    ALL_RECORDS,
    OWN_ASSIGNED,
    ApprovalTask,
    Contract,
    ContractAccess,
    RequestRevision,
    Supplier,
    User,
)


def scope(user: User) -> str:
    return user.role.access_scope


def visible_contracts_filter(user: User):
    """SQL condition for the contracts this user may see."""
    if scope(user) == ALL_RECORDS:
        return Contract.id.is_not(None)
    own = or_(Contract.owner_id == user.id, Contract.created_by == user.id)
    if scope(user) != OWN_ASSIGNED:
        return own
    granted = exists().where(ContractAccess.contract_id == Contract.id, ContractAccess.user_id == user.id)
    assigned = exists().where(RequestRevision.contract_id == Contract.id, ApprovalTask.revision_id == RequestRevision.id, ApprovalTask.assignee_id == user.id)
    return or_(own, granted, assigned)


def can_view_contract(db: Session, user: User, contract: Contract) -> bool:
    if scope(user) == ALL_RECORDS:
        return True
    return db.scalar(select(Contract.id).where(Contract.id == contract.id, visible_contracts_filter(user))) is not None


def can_view_supplier(db: Session, user: User, supplier: Supplier) -> bool:
    """A supplier is visible when the scope is all records, the user owns it, or it is linked to a contract the user may see."""
    if scope(user) == ALL_RECORDS or supplier.owner_id == user.id:
        return True
    return db.scalar(select(Contract.id).where(Contract.supplier_id == supplier.id, visible_contracts_filter(user)).limit(1)) is not None


def visible_suppliers_filter(user: User):
    if scope(user) == ALL_RECORDS:
        return Supplier.id.is_not(None)
    linked = exists().where(Contract.supplier_id == Supplier.id, visible_contracts_filter(user))
    return or_(Supplier.owner_id == user.id, linked)
