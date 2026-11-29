# Northstar CLM — Scope, User Story and Verification (V4)

Built from `Resources/Northstar_CLM_FDE_Solution_Design_V4.pdf`. This page says what was built, what differs from V4 and why, and how each V4 control is tested. The tests are in `BackEnd/tests/`; names below are test functions.

## 1. User story (V4)

As a Procurement Officer, I want to maintain unique suppliers, associate contracts, receive notice-aware renewal reminders and submit contract changes or renewals for authorized review, so that supplier data is accurate and contractual deadlines and decisions are controlled and auditable.

## 2. Scope baseline

Seven menus: Dashboard, Suppliers, Contracts, Users, Roles, Audit History, Settings. Renewals, revisions and approvals are operations inside Contracts. In-app and email reminders are included, with a global bell and a Notification Center. Deferred (as in V4): AI, RAG, pgvector, MCP, ERP, e-signature, supplier portal.

**Built (V4 P0):** suppliers, contracts, immutable documents, one request workflow (NEW / CHANGE / REVISION / RENEWAL), parallel Finance + Legal review then a FINAL step, return / reject, a separate execution gate, RBAC with access scopes, audit, scheduled reminders, email through SMTP (Mailpit locally), delivery history and retry.

**Built from V4 P1:** manual delivery retry, test email, editable notification settings (thresholds, time, time zone, channels, recipients, escalation), and editing of two general settings.

**Not built (V4 P1 / not in the PDF):** administrative maker-checker (`admin_change_requests`, `/admin-changes/*`): users and roles are written directly by an administrator and audited, which is what V4 describes for "P1 disabled". See section 4 for every difference.

## 3. How each V4 control is verified

| V4 control | Tests |
|---|---|
| Unique suppliers: country + normalized registration, normalized name, similar-name warning with acknowledgement, no leak of hidden suppliers | `test_same_country_and_registration_is_blocked_however_it_is_written`, `test_same_legal_name_is_blocked_whatever_the_formatting`, `test_similar_name_warns_and_needs_acknowledgement`, `test_suppliers_are_scoped_and_conflicts_do_not_leak_hidden_records` |
| Supplier maintenance: validation, stale write, audit before/after, deactivate keeps history | `test_required_fields_are_validated`, `test_update_uses_row_version_and_keeps_audit_values`, `test_deactivate_keeps_the_supplier_and_its_contracts` |
| One open request per contract (service and database index) | `test_only_one_open_request_per_contract` |
| Effective terms never overwritten by a proposal; authorization is not signing | `test_new_contract_is_a_draft_shell_not_effective`, `test_authorize_needs_finance_legal_then_final_and_does_not_change_effective_terms`, `test_a_change_to_dates_or_value_needs_execution` |
| Execution is a separate gate with signed evidence, distinct actor, future dates scheduled | `test_execution_is_a_separate_gate_with_signed_evidence`, `test_execution_applies_the_approved_snapshot_and_keeps_history`, `test_a_new_contract_activates_only_after_execution`, `test_metadata_only_change_applies_on_final_authorization` |
| Parallel Finance + Legal then FINAL; frozen revision | `test_initiate_freezes_revision_and_routes_parallel_reviews`, `test_final_task_cannot_be_decided_before_the_parallel_reviews` |
| No self-approval (maker, document uploader); only the assigned reviewer; permission alone is not a review role | `test_no_self_approval_by_maker_or_uploader`, `test_no_approval_of_a_document_you_uploaded`, `test_reviewer_not_assigned_cannot_decide`, `test_authorize_permission_alone_does_not_make_someone_a_reviewer` |
| Return opens a new revision, earlier approvals not reused; reject closes and keeps the effective record; remarks required | `test_return_opens_a_new_revision_and_earlier_approvals_are_not_reused`, `test_reject_closes_the_request_and_keeps_the_effective_record`, `test_remarks_required_to_reject_or_return` |
| Stale writes, idempotent decisions, atomic rollback | `test_stale_and_idempotent_decisions`, `test_draft_edit_with_stale_check_and_discard`, `test_decision_is_atomic_when_a_later_step_fails` |
| Restricted reads: hidden contracts, documents, history, search; refusals audited | `test_users_outside_scope_cannot_read_or_search_a_contract`, `test_assignment_grants_scoped_access_to_the_reviewer_only`, `test_download_is_private_and_permissioned` |
| Immutable documents with hash, type and size checks | `test_document_validation_and_immutable_versions` |
| Reminders: due / overdue, owner + procurement + escalation, catch-up without a flood, dedupe, repeat and concurrent scans | `test_scan_sends_the_most_urgent_threshold_reached`, `test_recipients_are_owner_assigned_procurement_and_escalation`, `test_missed_runs_catch_up_without_a_flood`, `test_overdue_repeats_by_frequency_bucket`, `test_repeat_and_concurrent_scans_create_one_event_per_key` |
| Reminder transitions: submitted stops initiation reminders, authorized waits, a new cycle starts after execution | `test_a_submitted_request_stops_initiation_reminders_but_warns_reviewers`, `test_an_authorized_request_waits_for_execution_without_reminders`, `test_a_new_cycle_after_execution_gets_its_own_reminders` |
| SMTP down / retry: failure logged, in-app kept, decision kept, backoff 1 / 5 / 30 min, 3 retries | `test_smtp_failure_retries_with_backoff_then_fails_and_in_app_stays`, `test_smtp_failure_does_not_undo_a_decision`, `test_failed_delivery_can_be_retried_by_an_admin_only` |
| Read / access revoked: unread count, private payloads, deep links denied, delivery rechecks access | `test_unread_count_read_and_read_all`, `test_notifications_are_private_to_the_recipient`, `test_revoked_access_hides_the_notification_and_blocks_the_link`, `test_delivery_rechecks_access_before_sending` |
| Settings / channel off: invalid settings rejected, disabled channel not queued, schedule and catch-up | `test_invalid_settings_are_rejected` (11 cases), `test_a_disabled_email_channel_is_not_queued`, `test_scheduler_runs_once_a_day_at_the_configured_local_time_and_catches_up` |
| Users, roles, sessions: roles read from the database, deactivation immediate, no self-escalation, secrets never audited | `test_role_comes_from_the_database_not_the_token`, `test_deactivation_takes_effect_on_the_very_next_request`, `test_admin_cannot_deactivate_or_re_role_themselves`, `test_user_with_temporary_password_can_be_activated_and_the_secret_is_never_audited`, `test_role_change_is_effective_immediately_and_audited` |
| Audit scoped to source records, append only | `test_audit_history_is_scoped_by_permission_and_source_record`, `test_audit_events_are_append_only_through_the_api` |

115 tests, all passing. Verified by hand in a browser (headless Chrome against the running stack): sign-in, dashboard, supplier and contract screens, role matrix, and one full flow through the UI (renew, upload, initiate, Finance, Legal, Final, execution; the effective expiry moved a year). Not verified: every button on every screen, visual fidelity against the PDF mockups pixel by pixel, a real corporate SMTP server, load or concurrency beyond the tests, and any browser other than Chrome.

## 4. Differences from V4 (and why)

| V4 says | Built | Why |
|---|---|---|
| React + TypeScript, ports 5173 / 8000, Docker Compose | React 18 + JavaScript (Ant Design 4, Vite), ports 5190 / 8101, processes started by hand; PostgreSQL and Mailpit via `docker run` | The portal style and tooling of the earlier build were kept; those ports were already in use here |
| Similar legal names return `POTENTIAL_DUPLICATE`; only an exact duplicate blocks | The **same normalized legal name** is also a hard block (`DUPLICATE_SUPPLIER`); a merely similar name warns and can be acknowledged | Stricter than V4, matching the original brief ("avoid duplicates"). Easy to relax |
| Assignees resolved per stage | One reviewer per stage chosen at initiation (least loaded, never the maker or the uploader). No reassignment or delegation if that person is away | Keeps "assigned task" auditable; delegation is a later phase |
| `contract_access` grants | The table is honoured in the access rules, but there is no screen or API to grant access yet | Not in the V4 API list |
| Admin maker-checker, delegation limits | Not built. An administrator cannot deactivate or re-role themselves or remove their own role management, but grants are not capped by the administrator's own permissions | V4 marks it P1 |
| Execution applies on the effective date | A future-dated execution is stored as SCHEDULED; the effective record changes when execution is confirmed again on or after that date (as V4 describes), there is no automatic job | Matches V4 text |
| Settings edit (P1) | Notification settings fully editable; general settings only the alert window and default renewal type | Allowlist; the rest is shown read-only |
| Earlier MVP features | Removed: clause search, "ask this contract", simulated email inbox, version approval by Legal | V4 defers AI / RAG and replaces them with documents and the review workflow |
| `GET /lookups` | Added for form drop-downs. It lists active users' names to any signed-in user | Needed for owner pickers; narrow it if names are sensitive |

Data note: the schema changed completely. The previous MVP database was backed up before it was reset; the new schema was created from scratch with synthetic data.

## 5. Open points V4 asks to confirm with the customer

Supplier identity rules per country, access-scope model, reviewer routing, reminder thresholds and recipients, who may record execution, whether the same legal name should block or warn, retention of audit data.
