"""Pydantic request models. Business rules (dates, required-at-submit, remarks) are checked in the services."""
from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class _Strict(BaseModel):
    model_config = ConfigDict(extra='forbid')   # unknown fields (e.g. "role", "created_by") are rejected


class LoginIn(_Strict):
    email: str = Field(min_length=3, max_length=200, examples=['kavya.rao@northstar.test'])
    password: str = Field(min_length=1, max_length=200, examples=['Northstar@123'])


class Proposal(_Strict):
    """Drafts may be incomplete; everything is required at submit."""
    proposed_start: date | None = Field(default=None, examples=['2027-01-15'])
    proposed_end: date | None = Field(default=None, examples=['2028-01-14'])
    proposed_value: Decimal | None = Field(default=None, ge=0, max_digits=14, decimal_places=2, examples=[120000.00])
    currency: str | None = Field(default='USD', pattern='^[A-Z]{3}$')
    reason: str | None = Field(default=None, max_length=2000, examples=['Continue managed IT support.'])


class RenewalCreate(Proposal):
    contract_id: int = Field(gt=0, examples=[1])


class RenewalUpdate(Proposal):
    """PUT replaces the whole proposal: send every field."""
    expected_row_version: int = Field(gt=0, examples=[1])


class SubmitIn(_Strict):
    expected_row_version: int = Field(gt=0, examples=[2])


class DecisionIn(_Strict):
    action: Literal['APPROVE', 'RETURN', 'REJECT']
    remarks: str | None = Field(default=None, max_length=2000)
    expected_revision: int = Field(gt=0)
    expected_row_version: int = Field(gt=0)
    idempotency_key: str = Field(min_length=8, max_length=100)
