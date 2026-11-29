-- Northstar CLM: PostgreSQL table structure, generated from BackEnd/app/models.py (python tools_export.py).
-- The API also creates these tables on first start, so running this script is optional.
-- Demo data (roles, users, suppliers, contracts) is loaded by BackEnd/app/seed.py on first start.

CREATE TABLE permissions (
	id BIGSERIAL NOT NULL, 
	module_code VARCHAR(30) NOT NULL, 
	action_code VARCHAR(30) NOT NULL, 
	description VARCHAR(200) NOT NULL, 
	CONSTRAINT permissions_pkey PRIMARY KEY (id), 
	CONSTRAINT permissions_module_code_key UNIQUE (module_code, action_code)
);

CREATE TABLE roles (
	id BIGSERIAL NOT NULL, 
	role_name VARCHAR(80) NOT NULL, 
	description VARCHAR(500) NOT NULL, 
	access_scope VARCHAR(20) NOT NULL, 
	review_stage VARCHAR(10), 
	working_status VARCHAR(10) NOT NULL, 
	record_status VARCHAR(12) NOT NULL, 
	row_version INTEGER NOT NULL, 
	CONSTRAINT roles_pkey PRIMARY KEY (id), 
	CONSTRAINT roles_role_name_key UNIQUE (role_name)
);

CREATE TABLE role_permissions (
	role_id BIGINT NOT NULL, 
	permission_id BIGINT NOT NULL, 
	granted_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	CONSTRAINT role_permissions_pkey PRIMARY KEY (role_id, permission_id), 
	CONSTRAINT role_permissions_role_id_fkey FOREIGN KEY(role_id) REFERENCES roles (id), 
	CONSTRAINT role_permissions_permission_id_fkey FOREIGN KEY(permission_id) REFERENCES permissions (id)
);

CREATE TABLE users (
	id BIGSERIAL NOT NULL, 
	username VARCHAR(60) NOT NULL, 
	email VARCHAR(150) NOT NULL, 
	full_name VARCHAR(120) NOT NULL, 
	mobile VARCHAR(30) NOT NULL, 
	employee_id VARCHAR(30), 
	department VARCHAR(80) NOT NULL, 
	role_id BIGINT NOT NULL, 
	password_hash VARCHAR(200), 
	force_change BOOLEAN NOT NULL, 
	working_status VARCHAR(10) NOT NULL, 
	record_status VARCHAR(12) NOT NULL, 
	row_version INTEGER NOT NULL, 
	CONSTRAINT users_pkey PRIMARY KEY (id), 
	CONSTRAINT users_username_key UNIQUE (username), 
	CONSTRAINT users_email_key UNIQUE (email), 
	CONSTRAINT users_employee_id_key UNIQUE (employee_id), 
	CONSTRAINT users_role_id_fkey FOREIGN KEY(role_id) REFERENCES roles (id)
);
CREATE INDEX users_role_id_idx ON users (role_id);

CREATE TABLE app_settings (
	key VARCHAR(60) NOT NULL, 
	value TEXT NOT NULL, 
	updated_by BIGINT, 
	updated_at TIMESTAMP WITH TIME ZONE, 
	row_version INTEGER NOT NULL, 
	CONSTRAINT app_settings_pkey PRIMARY KEY (key), 
	CONSTRAINT app_settings_updated_by_fkey FOREIGN KEY(updated_by) REFERENCES users (id)
);
CREATE INDEX app_settings_updated_by_idx ON app_settings (updated_by);

CREATE TABLE notification_settings (
	id SERIAL NOT NULL, 
	enabled BOOLEAN NOT NULL, 
	in_app BOOLEAN NOT NULL, 
	email BOOLEAN NOT NULL, 
	scheduler_time VARCHAR(5) NOT NULL, 
	timezone VARCHAR(40) NOT NULL, 
	owner_enabled BOOLEAN NOT NULL, 
	procurement_enabled BOOLEAN NOT NULL, 
	escalation_enabled BOOLEAN NOT NULL, 
	frequency VARCHAR(10) NOT NULL, 
	escalation_user_id BIGINT, 
	row_version INTEGER NOT NULL, 
	CONSTRAINT notification_settings_pkey PRIMARY KEY (id), 
	CONSTRAINT notification_settings_escalation_user_id_fkey FOREIGN KEY(escalation_user_id) REFERENCES users (id)
);
CREATE INDEX notification_settings_escalation_user_id_idx ON notification_settings (escalation_user_id);

CREATE TABLE suppliers (
	id BIGSERIAL NOT NULL, 
	supplier_code VARCHAR(20) NOT NULL, 
	legal_name VARCHAR(150) NOT NULL, 
	name_key VARCHAR(150) NOT NULL, 
	category VARCHAR(80) NOT NULL, 
	country VARCHAR(2) NOT NULL, 
	registration_id VARCHAR(60) NOT NULL, 
	registration_norm VARCHAR(60) NOT NULL, 
	tax_id VARCHAR(60), 
	contact_name VARCHAR(120) NOT NULL, 
	email VARCHAR(150) NOT NULL, 
	phone VARCHAR(40) NOT NULL, 
	address VARCHAR(300) NOT NULL, 
	owner_id BIGINT NOT NULL, 
	working_status VARCHAR(10) NOT NULL, 
	row_version INTEGER NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	CONSTRAINT suppliers_pkey PRIMARY KEY (id), 
	CONSTRAINT suppliers_country_key UNIQUE (country, registration_norm), 
	CONSTRAINT suppliers_supplier_code_key UNIQUE (supplier_code), 
	CONSTRAINT suppliers_name_key_key UNIQUE (name_key), 
	CONSTRAINT suppliers_owner_id_fkey FOREIGN KEY(owner_id) REFERENCES users (id)
);
CREATE INDEX suppliers_owner_id_idx ON suppliers (owner_id);

CREATE TABLE contracts (
	id BIGSERIAL NOT NULL, 
	contract_code VARCHAR(20) NOT NULL, 
	supplier_id BIGINT NOT NULL, 
	owner_id BIGINT NOT NULL, 
	created_by BIGINT NOT NULL, 
	effective_revision_id BIGINT, 
	authorized_revision_id BIGINT, 
	working_status VARCHAR(20) NOT NULL, 
	row_version INTEGER NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	CONSTRAINT contracts_pkey PRIMARY KEY (id), 
	CONSTRAINT contracts_contract_code_key UNIQUE (contract_code), 
	CONSTRAINT contracts_supplier_id_fkey FOREIGN KEY(supplier_id) REFERENCES suppliers (id), 
	CONSTRAINT contracts_owner_id_fkey FOREIGN KEY(owner_id) REFERENCES users (id), 
	CONSTRAINT contracts_created_by_fkey FOREIGN KEY(created_by) REFERENCES users (id)
);
CREATE INDEX contracts_authorized_revision_id_idx ON contracts (authorized_revision_id);
CREATE INDEX contracts_created_by_idx ON contracts (created_by);
CREATE INDEX contracts_effective_revision_id_idx ON contracts (effective_revision_id);
CREATE INDEX contracts_owner_id_idx ON contracts (owner_id);
CREATE INDEX contracts_supplier_id_idx ON contracts (supplier_id);

CREATE TABLE reminder_rules (
	id BIGSERIAL NOT NULL, 
	settings_id INTEGER NOT NULL, 
	days_before_deadline INTEGER NOT NULL, 
	priority VARCHAR(8) NOT NULL, 
	active BOOLEAN NOT NULL, 
	CONSTRAINT reminder_rules_pkey PRIMARY KEY (id), 
	CONSTRAINT reminder_rules_settings_id_key UNIQUE (settings_id, days_before_deadline), 
	CONSTRAINT reminder_rules_settings_id_fkey FOREIGN KEY(settings_id) REFERENCES notification_settings (id)
);
CREATE INDEX reminder_rules_settings_id_idx ON reminder_rules (settings_id);

CREATE TABLE contract_access (
	user_id BIGINT NOT NULL, 
	contract_id BIGINT NOT NULL, 
	granted_by BIGINT, 
	granted_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	CONSTRAINT contract_access_pkey PRIMARY KEY (user_id, contract_id), 
	CONSTRAINT contract_access_user_id_fkey FOREIGN KEY(user_id) REFERENCES users (id), 
	CONSTRAINT contract_access_contract_id_fkey FOREIGN KEY(contract_id) REFERENCES contracts (id), 
	CONSTRAINT contract_access_granted_by_fkey FOREIGN KEY(granted_by) REFERENCES users (id)
);
CREATE INDEX contract_access_granted_by_idx ON contract_access (granted_by);

CREATE TABLE contract_documents (
	id BIGSERIAL NOT NULL, 
	contract_id BIGINT NOT NULL, 
	document_type VARCHAR(30) NOT NULL, 
	title VARCHAR(200) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	CONSTRAINT contract_documents_pkey PRIMARY KEY (id), 
	CONSTRAINT contract_documents_contract_id_fkey FOREIGN KEY(contract_id) REFERENCES contracts (id)
);
CREATE INDEX contract_documents_contract_id_idx ON contract_documents (contract_id);

CREATE TABLE document_versions (
	id BIGSERIAL NOT NULL, 
	document_id BIGINT NOT NULL, 
	version_no INTEGER NOT NULL, 
	file_key VARCHAR(80) NOT NULL, 
	file_name VARCHAR(200) NOT NULL, 
	mime_type VARCHAR(100) NOT NULL, 
	size_bytes BIGINT NOT NULL, 
	sha256 VARCHAR(64) NOT NULL, 
	uploaded_by BIGINT NOT NULL, 
	uploaded_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	CONSTRAINT document_versions_pkey PRIMARY KEY (id), 
	CONSTRAINT document_versions_document_id_key UNIQUE (document_id, version_no), 
	CONSTRAINT document_versions_document_id_fkey FOREIGN KEY(document_id) REFERENCES contract_documents (id), 
	CONSTRAINT document_versions_file_key_key UNIQUE (file_key), 
	CONSTRAINT document_versions_uploaded_by_fkey FOREIGN KEY(uploaded_by) REFERENCES users (id)
);
CREATE INDEX document_versions_document_id_idx ON document_versions (document_id);
CREATE INDEX document_versions_uploaded_by_idx ON document_versions (uploaded_by);

CREATE TABLE contract_requests (
	id BIGSERIAL NOT NULL, 
	request_code VARCHAR(20) NOT NULL, 
	contract_id BIGINT NOT NULL, 
	type VARCHAR(10) NOT NULL, 
	status VARCHAR(12) NOT NULL, 
	cycle_key VARCHAR(20) NOT NULL, 
	current_revision_id BIGINT, 
	created_by BIGINT NOT NULL, 
	row_version INTEGER NOT NULL, 
	applied_at TIMESTAMP WITH TIME ZONE, 
	executed_on DATE, 
	effective_from DATE, 
	signed_document_version_id BIGINT, 
	execution_actor_id BIGINT, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	CONSTRAINT contract_requests_pkey PRIMARY KEY (id), 
	CONSTRAINT contract_requests_request_code_key UNIQUE (request_code), 
	CONSTRAINT contract_requests_contract_id_fkey FOREIGN KEY(contract_id) REFERENCES contracts (id), 
	CONSTRAINT contract_requests_created_by_fkey FOREIGN KEY(created_by) REFERENCES users (id), 
	CONSTRAINT contract_requests_signed_document_version_id_fkey FOREIGN KEY(signed_document_version_id) REFERENCES document_versions (id), 
	CONSTRAINT contract_requests_execution_actor_id_fkey FOREIGN KEY(execution_actor_id) REFERENCES users (id)
);
CREATE INDEX contract_requests_contract_id_idx ON contract_requests (contract_id);
CREATE INDEX contract_requests_created_by_idx ON contract_requests (created_by);
CREATE INDEX contract_requests_current_revision_id_idx ON contract_requests (current_revision_id);
CREATE INDEX contract_requests_execution_actor_id_idx ON contract_requests (execution_actor_id);
CREATE INDEX contract_requests_signed_document_version_id_idx ON contract_requests (signed_document_version_id);
CREATE UNIQUE INDEX uq_one_open_request ON contract_requests (contract_id) WHERE status in ('DRAFT','INITIATED','RETURNED') or (status = 'AUTHORIZED' and applied_at is null);

CREATE TABLE notifications (
	id BIGSERIAL NOT NULL, 
	recipient_id BIGINT NOT NULL, 
	contract_id BIGINT, 
	request_id BIGINT, 
	type VARCHAR(30) NOT NULL, 
	priority VARCHAR(8) NOT NULL, 
	title VARCHAR(200) NOT NULL, 
	message TEXT NOT NULL, 
	dedupe_key VARCHAR(160) NOT NULL, 
	event_ref VARCHAR(60) NOT NULL, 
	cycle_key VARCHAR(20) NOT NULL, 
	in_app_visible BOOLEAN NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	read_at TIMESTAMP WITH TIME ZONE, 
	CONSTRAINT notifications_pkey PRIMARY KEY (id), 
	CONSTRAINT notifications_recipient_id_fkey FOREIGN KEY(recipient_id) REFERENCES users (id), 
	CONSTRAINT notifications_contract_id_fkey FOREIGN KEY(contract_id) REFERENCES contracts (id), 
	CONSTRAINT notifications_request_id_fkey FOREIGN KEY(request_id) REFERENCES contract_requests (id), 
	CONSTRAINT notifications_dedupe_key_key UNIQUE (dedupe_key)
);
CREATE INDEX notifications_contract_id_idx ON notifications (contract_id);
CREATE INDEX notifications_recipient_id_idx ON notifications (recipient_id);
CREATE INDEX notifications_request_id_idx ON notifications (request_id);

CREATE TABLE request_revisions (
	id BIGSERIAL NOT NULL, 
	request_id BIGINT NOT NULL, 
	contract_id BIGINT NOT NULL, 
	revision_no INTEGER NOT NULL, 
	base_revision_id BIGINT, 
	agreement_version_id BIGINT, 
	snapshot TEXT NOT NULL, 
	reason TEXT NOT NULL, 
	submitted_by BIGINT, 
	submitted_at TIMESTAMP WITH TIME ZONE, 
	CONSTRAINT request_revisions_pkey PRIMARY KEY (id), 
	CONSTRAINT request_revisions_request_id_key UNIQUE (request_id, revision_no), 
	CONSTRAINT request_revisions_request_id_fkey FOREIGN KEY(request_id) REFERENCES contract_requests (id), 
	CONSTRAINT request_revisions_contract_id_fkey FOREIGN KEY(contract_id) REFERENCES contracts (id), 
	CONSTRAINT request_revisions_base_revision_id_fkey FOREIGN KEY(base_revision_id) REFERENCES request_revisions (id), 
	CONSTRAINT request_revisions_agreement_version_id_fkey FOREIGN KEY(agreement_version_id) REFERENCES document_versions (id), 
	CONSTRAINT request_revisions_submitted_by_fkey FOREIGN KEY(submitted_by) REFERENCES users (id)
);
CREATE INDEX request_revisions_agreement_version_id_idx ON request_revisions (agreement_version_id);
CREATE INDEX request_revisions_base_revision_id_idx ON request_revisions (base_revision_id);
CREATE INDEX request_revisions_contract_id_idx ON request_revisions (contract_id);
CREATE INDEX request_revisions_request_id_idx ON request_revisions (request_id);
CREATE INDEX request_revisions_submitted_by_idx ON request_revisions (submitted_by);

CREATE TABLE approval_tasks (
	id BIGSERIAL NOT NULL, 
	revision_id BIGINT NOT NULL, 
	assignee_id BIGINT NOT NULL, 
	stage VARCHAR(10) NOT NULL, 
	status VARCHAR(12) NOT NULL, 
	remarks VARCHAR(1000) NOT NULL, 
	decided_at TIMESTAMP WITH TIME ZONE, 
	idempotency_key VARCHAR(80), 
	request_fingerprint VARCHAR(64), 
	result TEXT, 
	CONSTRAINT approval_tasks_pkey PRIMARY KEY (id), 
	CONSTRAINT approval_tasks_revision_id_key UNIQUE (revision_id, stage), 
	CONSTRAINT approval_tasks_revision_id_fkey FOREIGN KEY(revision_id) REFERENCES request_revisions (id), 
	CONSTRAINT approval_tasks_assignee_id_fkey FOREIGN KEY(assignee_id) REFERENCES users (id), 
	CONSTRAINT approval_tasks_idempotency_key_key UNIQUE (idempotency_key)
);
CREATE INDEX approval_tasks_assignee_id_idx ON approval_tasks (assignee_id);
CREATE INDEX approval_tasks_revision_id_idx ON approval_tasks (revision_id);

CREATE TABLE audit_events (
	id BIGSERIAL NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	actor_id BIGINT, 
	actor_name VARCHAR(120) NOT NULL, 
	entity_type VARCHAR(30) NOT NULL, 
	entity_id BIGINT, 
	contract_id BIGINT, 
	request_id BIGINT, 
	revision_id BIGINT, 
	action VARCHAR(40) NOT NULL, 
	old_value TEXT, 
	new_value TEXT, 
	details TEXT NOT NULL, 
	correlation_id VARCHAR(36) NOT NULL, 
	CONSTRAINT audit_events_pkey PRIMARY KEY (id), 
	CONSTRAINT audit_events_actor_id_fkey FOREIGN KEY(actor_id) REFERENCES users (id), 
	CONSTRAINT audit_events_contract_id_fkey FOREIGN KEY(contract_id) REFERENCES contracts (id), 
	CONSTRAINT audit_events_request_id_fkey FOREIGN KEY(request_id) REFERENCES contract_requests (id), 
	CONSTRAINT audit_events_revision_id_fkey FOREIGN KEY(revision_id) REFERENCES request_revisions (id)
);
CREATE INDEX audit_events_actor_id_idx ON audit_events (actor_id);
CREATE INDEX audit_events_contract_id_idx ON audit_events (contract_id);
CREATE INDEX audit_events_request_id_idx ON audit_events (request_id);
CREATE INDEX audit_events_revision_id_idx ON audit_events (revision_id);

CREATE TABLE notification_deliveries (
	id BIGSERIAL NOT NULL, 
	notification_id BIGINT NOT NULL, 
	channel VARCHAR(10) NOT NULL, 
	recipient_address VARCHAR(150) NOT NULL, 
	status VARCHAR(10) NOT NULL, 
	attempts INTEGER NOT NULL, 
	next_retry_at TIMESTAMP WITH TIME ZONE, 
	lease_until TIMESTAMP WITH TIME ZONE, 
	sent_at TIMESTAMP WITH TIME ZONE, 
	last_attempt_at TIMESTAMP WITH TIME ZONE, 
	error_code VARCHAR(40), 
	message_id VARCHAR(120) NOT NULL, 
	CONSTRAINT notification_deliveries_pkey PRIMARY KEY (id), 
	CONSTRAINT notification_deliveries_notification_id_key UNIQUE (notification_id, channel), 
	CONSTRAINT notification_deliveries_notification_id_fkey FOREIGN KEY(notification_id) REFERENCES notifications (id)
);
CREATE INDEX notification_deliveries_notification_id_idx ON notification_deliveries (notification_id);
