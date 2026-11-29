-- Northstar Renewal MVP: schema (design V0, pages 3-4).
-- Everything lives in its own schema so other labs in the same database are untouched.
-- Re-running this file DROPS the northstar schema and all its data.

DROP SCHEMA IF EXISTS northstar CASCADE;
CREATE SCHEMA northstar;
SET search_path TO northstar;

CREATE TABLE users (
    id            serial PRIMARY KEY,
    email         varchar(200) NOT NULL UNIQUE,
    full_name     varchar(200) NOT NULL,
    role          varchar(20)  NOT NULL CHECK (role IN ('PROCUREMENT', 'FINANCE', 'LEGAL', 'APPROVER', 'ADMIN')),
    password_hash varchar(200) NOT NULL,
    is_active     boolean      NOT NULL DEFAULT true
);

CREATE TABLE suppliers (
    id            serial PRIMARY KEY,
    supplier_code varchar(20)  NOT NULL UNIQUE,
    name          varchar(200) NOT NULL,
    category      varchar(100) NOT NULL,
    is_active     boolean      NOT NULL DEFAULT true
);

CREATE TABLE contracts (
    id                  serial PRIMARY KEY,
    contract_code       varchar(20)  NOT NULL UNIQUE,
    supplier_id         int          NOT NULL REFERENCES suppliers (id),
    owner_id            int          NOT NULL REFERENCES users (id),
    approved_version_id int,
    title               varchar(200) NOT NULL,
    category            varchar(100) NOT NULL,
    status              varchar(20)  NOT NULL CHECK (status IN ('ACTIVE', 'EXPIRED', 'TERMINATED')),
    effective_date      date         NOT NULL,
    expiry_date         date         NOT NULL,
    notice_deadline     date         NOT NULL,
    CHECK (notice_deadline <= expiry_date),
    CHECK (effective_date < expiry_date)
);

CREATE TABLE contract_versions (
    id          serial PRIMARY KEY,
    contract_id int          NOT NULL REFERENCES contracts (id),
    version_no  int          NOT NULL CHECK (version_no > 0),
    file_name   varchar(200) NOT NULL,
    file_key    varchar(300) NOT NULL UNIQUE,
    sha256      char(64),
    status      varchar(20)  NOT NULL CHECK (status IN ('APPROVED', 'ARCHIVED')),
    uploaded_at timestamptz  NOT NULL DEFAULT now(),
    UNIQUE (contract_id, version_no),
    UNIQUE (id, contract_id)
);

-- approved_version_id must point at a version of the SAME contract.
ALTER TABLE contracts
    ADD CONSTRAINT contracts_approved_version_fk
    FOREIGN KEY (approved_version_id, id) REFERENCES contract_versions (id, contract_id)
    DEFERRABLE INITIALLY DEFERRED;

CREATE TABLE contract_access (
    user_id     int         NOT NULL REFERENCES users (id),
    contract_id int         NOT NULL REFERENCES contracts (id),
    granted_at  timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, contract_id)
);

CREATE TABLE renewal_requests (
    id               serial PRIMARY KEY,
    request_code     varchar(20) UNIQUE,
    contract_id      int         NOT NULL REFERENCES contracts (id),
    created_by       int         NOT NULL REFERENCES users (id),
    cycle_key        varchar(20) NOT NULL,
    status           varchar(20) NOT NULL CHECK (status IN
                         ('DRAFT', 'IN_REVIEW', 'PENDING_DECISION', 'RETURNED', 'APPROVED', 'REJECTED')),
    current_revision int         NOT NULL DEFAULT 1,
    row_version      int         NOT NULL DEFAULT 1,
    created_at       timestamptz NOT NULL DEFAULT now(),
    updated_at       timestamptz NOT NULL DEFAULT now()
);

-- Only one OPEN request per contract and renewal cycle.
CREATE UNIQUE INDEX renewal_requests_one_open
    ON renewal_requests (contract_id, cycle_key)
    WHERE status NOT IN ('APPROVED', 'REJECTED');

CREATE TABLE renewal_revisions (
    id                  serial PRIMARY KEY,
    request_id          int         NOT NULL REFERENCES renewal_requests (id),
    contract_version_id int         NOT NULL REFERENCES contract_versions (id),
    submitted_by        int         REFERENCES users (id),
    revision_no         int         NOT NULL CHECK (revision_no > 0),
    proposed_start      date,
    proposed_end        date,
    proposed_value      numeric(14, 2) CHECK (proposed_value >= 0),
    currency            char(3),
    reason              text,
    submitted_at        timestamptz,          -- NULL = editable draft, otherwise frozen
    UNIQUE (request_id, revision_no),
    CHECK (proposed_end IS NULL OR proposed_start IS NULL OR proposed_end > proposed_start)
);

CREATE TABLE review_tasks (
    id              serial PRIMARY KEY,
    revision_id     int         NOT NULL REFERENCES renewal_revisions (id),
    assignee_id     int         NOT NULL REFERENCES users (id),
    stage           varchar(10) NOT NULL CHECK (stage IN ('FINANCE', 'LEGAL', 'FINAL')),
    status          varchar(10) NOT NULL DEFAULT 'PENDING'
                        CHECK (status IN ('PENDING', 'APPROVED', 'RETURNED', 'REJECTED', 'CANCELLED')),
    decision_reason text,
    decided_at      timestamptz,
    idempotency_key varchar(100) UNIQUE,
    created_at      timestamptz NOT NULL DEFAULT now(),
    UNIQUE (revision_id, stage)
);

CREATE TABLE audit_events (
    id             bigserial PRIMARY KEY,
    actor_id       int         NOT NULL REFERENCES users (id),
    contract_id    int         REFERENCES contracts (id),
    request_id     int         REFERENCES renewal_requests (id),
    revision_id    int         REFERENCES renewal_revisions (id),
    action         varchar(40) NOT NULL,
    old_status     varchar(20),
    new_status     varchar(20),
    remarks        text,
    correlation_id uuid,
    created_at     timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX audit_events_request_idx ON audit_events (request_id, created_at);
CREATE INDEX review_tasks_assignee_idx ON review_tasks (assignee_id, status);
CREATE INDEX contracts_notice_idx ON contracts (notice_deadline);

-- audit_events is append-only.
CREATE FUNCTION audit_events_append_only() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'audit_events is append-only';
END $$;

CREATE TRIGGER audit_events_no_change
    BEFORE UPDATE OR DELETE ON audit_events
    FOR EACH ROW EXECUTE FUNCTION audit_events_append_only();

-- A submitted revision is frozen.
CREATE FUNCTION revisions_frozen_after_submit() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF OLD.submitted_at IS NOT NULL THEN
        RAISE EXCEPTION 'renewal revision % is submitted and read-only', OLD.id;
    END IF;
    RETURN CASE WHEN TG_OP = 'DELETE' THEN OLD ELSE NEW END;
END $$;

CREATE TRIGGER renewal_revisions_frozen
    BEFORE UPDATE OR DELETE ON renewal_revisions
    FOR EACH ROW EXECUTE FUNCTION revisions_frozen_after_submit();
