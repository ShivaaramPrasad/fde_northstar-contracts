"""
V4 data model: 19 logical tables (15 core + 4 notification). Authorized records are never overwritten by a proposal:
a contract's effective terms come from `effective_revision`, a proposal lives in a request revision (JSON snapshot).
"""

import json
from datetime import date, datetime, timedelta

from sqlalchemy import BigInteger, Boolean, Date, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base

# request types / statuses
NEW, CHANGE, REVISION, RENEWAL = "NEW", "CHANGE", "REVISION", "RENEWAL"
DRAFT, INITIATED, RETURNED, REJECTED, AUTHORIZED, DISCARDED = "DRAFT", "INITIATED", "RETURNED", "REJECTED", "AUTHORIZED", "DISCARDED"
OPEN_STATUSES = (DRAFT, INITIATED, RETURNED, AUTHORIZED)  # AUTHORIZED counts as open until applied
# task
PENDING, APPROVED, T_RETURNED, T_REJECTED, CANCELLED = "PENDING", "APPROVED", "RETURNED", "REJECTED", "CANCELLED"
FINANCE, LEGAL, FINAL = "FINANCE", "LEGAL", "FINAL"
# contract working status
PENDING_ACTIVATION, ACTIVE, EXPIRED, INACTIVE, TERMINATED = "PENDING_ACTIVATION", "ACTIVE", "EXPIRED", "INACTIVE", "TERMINATED"
# access scopes
ALL_RECORDS, OWN_RECORDS, OWN_ASSIGNED = "ALL_RECORDS", "OWN_RECORDS", "OWN_ASSIGNED"


class Permission(Base):
    __tablename__ = "permissions"
    __table_args__ = (UniqueConstraint("module_code", "action_code"),)
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    module_code: Mapped[str] = mapped_column(String(30))
    action_code: Mapped[str] = mapped_column(String(30))
    description: Mapped[str] = mapped_column(String(200), default="")

    @property
    def code(self) -> str:
        return f"{self.module_code}.{self.action_code}"


class Role(Base):
    __tablename__ = "roles"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    role_name: Mapped[str] = mapped_column(String(80), unique=True)
    description: Mapped[str] = mapped_column(String(500), default="")
    access_scope: Mapped[str] = mapped_column(String(20), default=OWN_ASSIGNED)
    # which review step this role is routed to (FINANCE / LEGAL / FINAL), if any. Authorize permission alone never grants a task.
    review_stage: Mapped[str | None] = mapped_column(String(10), nullable=True)
    working_status: Mapped[str] = mapped_column(String(10), default="ACTIVE")
    record_status: Mapped[str] = mapped_column(String(12), default="AUTHORIZED")
    row_version: Mapped[int] = mapped_column(Integer, default=1)

    grants: Mapped[list["RolePermission"]] = relationship(back_populates="role", cascade="all, delete-orphan")

    @property
    def permission_codes(self) -> set[str]:
        return {g.permission.code for g in self.grants}


class RolePermission(Base):
    __tablename__ = "role_permissions"
    role_id: Mapped[int] = mapped_column(ForeignKey("roles.id"), primary_key=True)
    permission_id: Mapped[int] = mapped_column(ForeignKey("permissions.id"), primary_key=True)
    granted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    role: Mapped[Role] = relationship(back_populates="grants")
    permission: Mapped[Permission] = relationship()


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    username: Mapped[str] = mapped_column(String(60), unique=True)
    email: Mapped[str] = mapped_column(String(150), unique=True)
    full_name: Mapped[str] = mapped_column(String(120))
    mobile: Mapped[str] = mapped_column(String(30), default="")
    employee_id: Mapped[str | None] = mapped_column(String(30), unique=True, nullable=True)
    department: Mapped[str] = mapped_column(String(80), default="")
    role_id: Mapped[int] = mapped_column(ForeignKey("roles.id"), index=True)
    password_hash: Mapped[str | None] = mapped_column(String(200), nullable=True)  # null until secure credential setup
    force_change: Mapped[bool] = mapped_column(Boolean, default=False)
    working_status: Mapped[str] = mapped_column(String(10), default="ACTIVE")  # ACTIVE / INACTIVE / LOCKED
    record_status: Mapped[str] = mapped_column(String(12), default="AUTHORIZED")
    row_version: Mapped[int] = mapped_column(Integer, default=1)

    role: Mapped[Role] = relationship()

    @property
    def active(self) -> bool:
        return self.working_status == "ACTIVE" and self.role.working_status == "ACTIVE" and self.password_hash is not None

    @property
    def permissions(self) -> set[str]:
        return self.role.permission_codes if self.active else set()

    def can(self, code: str) -> bool:
        return code in self.permissions


class Supplier(Base):
    __tablename__ = "suppliers"
    __table_args__ = (UniqueConstraint("country", "registration_norm"),)
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    supplier_code: Mapped[str] = mapped_column(String(20), unique=True)
    legal_name: Mapped[str] = mapped_column(String(150))
    name_key: Mapped[str] = mapped_column(String(150), unique=True)  # normalised legal name
    category: Mapped[str] = mapped_column(String(80), default="")
    country: Mapped[str] = mapped_column(String(2))
    registration_id: Mapped[str] = mapped_column(String(60))
    registration_norm: Mapped[str] = mapped_column(String(60))
    tax_id: Mapped[str | None] = mapped_column(String(60), nullable=True)
    contact_name: Mapped[str] = mapped_column(String(120), default="")
    email: Mapped[str] = mapped_column(String(150), default="")
    phone: Mapped[str] = mapped_column(String(40), default="")
    address: Mapped[str] = mapped_column(String(300), default="")
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    working_status: Mapped[str] = mapped_column(String(10), default="ACTIVE")
    row_version: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    owner: Mapped[User] = relationship()


class Contract(Base):
    __tablename__ = "contracts"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    contract_code: Mapped[str] = mapped_column(String(20), unique=True)
    supplier_id: Mapped[int] = mapped_column(ForeignKey("suppliers.id"), index=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)  # the assigned procurement user for reminders
    effective_revision_id: Mapped[int | None] = mapped_column(ForeignKey("request_revisions.id", use_alter=True), nullable=True, index=True)
    authorized_revision_id: Mapped[int | None] = mapped_column(ForeignKey("request_revisions.id", use_alter=True), nullable=True, index=True)
    working_status: Mapped[str] = mapped_column(String(20), default=PENDING_ACTIVATION)
    row_version: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    supplier: Mapped[Supplier] = relationship()
    owner: Mapped[User] = relationship(foreign_keys=[owner_id])
    creator: Mapped[User] = relationship(foreign_keys=[created_by])
    effective_revision: Mapped["RequestRevision | None"] = relationship(foreign_keys=[effective_revision_id])
    authorized_revision: Mapped["RequestRevision | None"] = relationship(foreign_keys=[authorized_revision_id])
    requests: Mapped[list["ContractRequest"]] = relationship(back_populates="contract", order_by="ContractRequest.id")
    documents: Mapped[list["ContractDocument"]] = relationship(back_populates="contract", order_by="ContractDocument.id")

    @property
    def effective(self) -> dict | None:
        """Terms in force: the snapshot of the executed revision. A pending proposal never shows here."""
        return self.effective_revision.data if self.effective_revision else None

    @property
    def open_request(self) -> "ContractRequest | None":
        return next((r for r in self.requests if r.is_open), None)

    @property
    def notice_deadline(self) -> date | None:
        e = self.effective
        if not e:
            return None
        return date.fromisoformat(e["expiry_date"]) - timedelta(days=int(e["notice_days"]))


class ContractDocument(Base):
    __tablename__ = "contract_documents"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    contract_id: Mapped[int] = mapped_column(ForeignKey("contracts.id"), index=True)
    document_type: Mapped[str] = mapped_column(String(30))  # AGREEMENT / SUPPORTING / SIGNED
    title: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    contract: Mapped[Contract] = relationship(back_populates="documents")
    versions: Mapped[list["DocumentVersion"]] = relationship(back_populates="document", order_by="DocumentVersion.version_no")


class DocumentVersion(Base):
    """Immutable: a file is stored once under an opaque key; a new upload is a new version."""

    __tablename__ = "document_versions"
    __table_args__ = (UniqueConstraint("document_id", "version_no"),)
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("contract_documents.id"), index=True)
    version_no: Mapped[int] = mapped_column(Integer)
    file_key: Mapped[str] = mapped_column(String(80), unique=True)
    file_name: Mapped[str] = mapped_column(String(200))
    mime_type: Mapped[str] = mapped_column(String(100))
    size_bytes: Mapped[int] = mapped_column(BigInteger)
    sha256: Mapped[str] = mapped_column(String(64))
    uploaded_by: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    document: Mapped[ContractDocument] = relationship(back_populates="versions")
    uploader: Mapped[User] = relationship()


class ContractAccess(Base):
    __tablename__ = "contract_access"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    contract_id: Mapped[int] = mapped_column(ForeignKey("contracts.id"), primary_key=True)
    granted_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    granted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class ContractRequest(Base):
    __tablename__ = "contract_requests"
    # one open request per contract, enforced by the database as well as the service
    __table_args__ = (
        Index(
            "uq_one_open_request", "contract_id", unique=True, postgresql_where=text("status in ('DRAFT','INITIATED','RETURNED') or (status = 'AUTHORIZED' and applied_at is null)")
        ),
    )
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    request_code: Mapped[str] = mapped_column(String(20), unique=True)
    contract_id: Mapped[int] = mapped_column(ForeignKey("contracts.id"), index=True)
    type: Mapped[str] = mapped_column(String(10))
    status: Mapped[str] = mapped_column(String(12), default=DRAFT)
    cycle_key: Mapped[str] = mapped_column(String(20), default="")
    current_revision_id: Mapped[int | None] = mapped_column(ForeignKey("request_revisions.id", use_alter=True), nullable=True, index=True)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    row_version: Mapped[int] = mapped_column(Integer, default=1)
    applied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    executed_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    effective_from: Mapped[date | None] = mapped_column(Date, nullable=True)
    signed_document_version_id: Mapped[int | None] = mapped_column(ForeignKey("document_versions.id"), nullable=True, index=True)
    execution_actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    contract: Mapped[Contract] = relationship(back_populates="requests")
    creator: Mapped[User] = relationship(foreign_keys=[created_by])
    current_revision: Mapped["RequestRevision | None"] = relationship(foreign_keys=[current_revision_id])
    revisions: Mapped[list["RequestRevision"]] = relationship(back_populates="request", foreign_keys="RequestRevision.request_id", order_by="RequestRevision.revision_no")

    @property
    def is_open(self) -> bool:
        return self.status in (DRAFT, INITIATED, RETURNED) or (self.status == AUTHORIZED and self.applied_at is None)


class RequestRevision(Base):
    """A proposal. Once submitted it is frozen; a return creates a new revision, so earlier approvals are never reused."""

    __tablename__ = "request_revisions"
    __table_args__ = (UniqueConstraint("request_id", "revision_no"),)
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    request_id: Mapped[int] = mapped_column(ForeignKey("contract_requests.id"), index=True)
    contract_id: Mapped[int] = mapped_column(ForeignKey("contracts.id"), index=True)
    revision_no: Mapped[int] = mapped_column(Integer)
    base_revision_id: Mapped[int | None] = mapped_column(ForeignKey("request_revisions.id"), nullable=True, index=True)
    agreement_version_id: Mapped[int | None] = mapped_column(ForeignKey("document_versions.id"), nullable=True, index=True)
    snapshot: Mapped[str] = mapped_column(Text, default="{}")  # JSON: contract terms, never credentials
    reason: Mapped[str] = mapped_column(Text, default="")
    submitted_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    request: Mapped[ContractRequest] = relationship(back_populates="revisions", foreign_keys=[request_id])
    agreement_version: Mapped[DocumentVersion | None] = relationship()
    tasks: Mapped[list["ApprovalTask"]] = relationship(back_populates="revision", order_by="ApprovalTask.id")

    @property
    def data(self) -> dict:
        return json.loads(self.snapshot or "{}")


class ApprovalTask(Base):
    __tablename__ = "approval_tasks"
    __table_args__ = (UniqueConstraint("revision_id", "stage"),)
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    revision_id: Mapped[int] = mapped_column(ForeignKey("request_revisions.id"), index=True)
    assignee_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    stage: Mapped[str] = mapped_column(String(10))
    status: Mapped[str] = mapped_column(String(12), default=PENDING)
    remarks: Mapped[str] = mapped_column(String(1000), default="")
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(80), unique=True, nullable=True)
    request_fingerprint: Mapped[str | None] = mapped_column(String(64), nullable=True)
    result: Mapped[str | None] = mapped_column(Text, nullable=True)

    revision: Mapped[RequestRevision] = relationship(back_populates="tasks")
    assignee: Mapped[User] = relationship()


class AuditEvent(Base):
    """Append only. Old/new values are redacted of secrets by the writer."""

    __tablename__ = "audit_events"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    at: Mapped[datetime] = mapped_column("created_at", DateTime(timezone=True))
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    actor_name: Mapped[str] = mapped_column(String(120))
    entity_type: Mapped[str] = mapped_column(String(30), default="")
    entity_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    contract_id: Mapped[int | None] = mapped_column(ForeignKey("contracts.id"), nullable=True, index=True)
    request_id: Mapped[int | None] = mapped_column(ForeignKey("contract_requests.id"), nullable=True, index=True)
    revision_id: Mapped[int | None] = mapped_column(ForeignKey("request_revisions.id"), nullable=True, index=True)
    action: Mapped[str] = mapped_column(String(40))
    old_value: Mapped[str | None] = mapped_column(Text, nullable=True)
    new_value: Mapped[str | None] = mapped_column(Text, nullable=True)
    details: Mapped[str] = mapped_column(Text, default="{}")
    correlation_id: Mapped[str] = mapped_column(String(36), default="")


# ------------------------------------------------------------------ notifications (4 tables)


class Notification(Base):
    __tablename__ = "notifications"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    recipient_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    contract_id: Mapped[int | None] = mapped_column(ForeignKey("contracts.id"), nullable=True, index=True)  # null only for a settings test email
    request_id: Mapped[int | None] = mapped_column(ForeignKey("contract_requests.id"), nullable=True, index=True)
    type: Mapped[str] = mapped_column(String(30))
    priority: Mapped[str] = mapped_column(String(8), default="NORMAL")
    title: Mapped[str] = mapped_column(String(200))
    message: Mapped[str] = mapped_column(Text)
    dedupe_key: Mapped[str] = mapped_column(String(160), unique=True)
    event_ref: Mapped[str] = mapped_column(String(60), default="")
    cycle_key: Mapped[str] = mapped_column(String(20), default="")
    in_app_visible: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    recipient: Mapped[User] = relationship()
    contract: Mapped[Contract | None] = relationship()
    deliveries: Mapped[list["NotificationDelivery"]] = relationship(back_populates="notification")


class NotificationDelivery(Base):
    __tablename__ = "notification_deliveries"
    __table_args__ = (UniqueConstraint("notification_id", "channel"),)
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    notification_id: Mapped[int] = mapped_column(ForeignKey("notifications.id"), index=True)
    channel: Mapped[str] = mapped_column(String(10), default="EMAIL")
    recipient_address: Mapped[str] = mapped_column(String(150))
    status: Mapped[str] = mapped_column(String(10), default="QUEUED")  # QUEUED / SENDING / SENT / RETRY / FAILED
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    next_retry_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_attempt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    error_code: Mapped[str | None] = mapped_column(String(40), nullable=True)
    message_id: Mapped[str] = mapped_column(String(120), default="")

    notification: Mapped[Notification] = relationship(back_populates="deliveries")


class NotificationSettings(Base):
    """Singleton: the authoritative scheduler configuration. SMTP credentials are never stored here."""

    __tablename__ = "notification_settings"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    in_app: Mapped[bool] = mapped_column(Boolean, default=True)
    email: Mapped[bool] = mapped_column(Boolean, default=True)
    scheduler_time: Mapped[str] = mapped_column(String(5), default="09:00")
    timezone: Mapped[str] = mapped_column(String(40), default="Asia/Kolkata")
    owner_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    procurement_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    escalation_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    frequency: Mapped[str] = mapped_column(String(10), default="DAILY")
    escalation_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    row_version: Mapped[int] = mapped_column(Integer, default=1)

    rules: Mapped[list["ReminderRule"]] = relationship(order_by="ReminderRule.days_before_deadline.desc()", cascade="all, delete-orphan")


class ReminderRule(Base):
    __tablename__ = "reminder_rules"
    __table_args__ = (UniqueConstraint("settings_id", "days_before_deadline"),)
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    settings_id: Mapped[int] = mapped_column(ForeignKey("notification_settings.id"), index=True)
    days_before_deadline: Mapped[int] = mapped_column(Integer)
    priority: Mapped[str] = mapped_column(String(8), default="NORMAL")
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class AppSetting(Base):
    __tablename__ = "app_settings"
    key: Mapped[str] = mapped_column(String(60), primary_key=True)
    value: Mapped[str] = mapped_column(Text)  # JSON
    updated_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    row_version: Mapped[int] = mapped_column(Integer, default=1)
