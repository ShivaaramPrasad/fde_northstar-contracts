# Northstar CLM — Solution Design as built (V4)

This describes the running system. The proposal it implements is `Northstar_CLM_FDE_Solution_Design_V4.pdf`; differences are listed in [MVP.md](MVP.md#4-differences-from-v4-and-why).

## Architecture

```
React 18 + Ant Design 4 (Vite :5190) --HTTPS/JSON, Bearer JWT--> FastAPI (:8101) --SQLAlchemy / pg8000--> PostgreSQL (:5440)
                                                                  | api.py          routes, request shapes
                                                                  | suppliers.py    supplier master, duplicates
                                                                  | contracts.py    contracts, documents, requests, tasks, execution, dashboard
                                                                  | notify.py       notifications, scan, delivery, settings
                                                                  | admin.py        users, roles, settings, audit
                                                                  | access.py       permission + record scope (one place)
                                                                  | audit.py        append-only events, refusals
                                                                  | storage.py      private files under opaque keys
Notification worker (python -m app.worker)  -> notify.scheduled_scan + notify.deliver_due  -> SMTP (Mailpit :1025)
```

- Modular monolith. The browser only hides buttons from flags the server returns (`allowed_actions`, `can_decide`); every call is re-checked.
- The token carries identity only (30 minutes). The role, permissions and active status are read from the database on each request, so a deactivation or role change applies to the next call.
- Passwords: scrypt. Login failures return one message for a wrong user, wrong password or inactive account, and are audited.
- Files: stored once under a random key outside any web path, with SHA-256, MIME and size recorded; downloads stream through an authorized, audited endpoint and re-verify the hash. PDF and DOCX only, 10 MB, content checked against the type.
- A new request never overwrites the effective contract. Effective terms are the JSON snapshot of the executed revision; a proposal lives in `request_revisions`.

## Data model (19 logical tables)

| Group | Tables |
|---|---|
| Business | `suppliers` (UQ country + registration_norm, UQ name_key), `contracts`, `contract_documents`, `document_versions` (immutable), `contract_access`, `contract_requests` (partial unique index: one open request per contract), `request_revisions` (frozen on submit), `approval_tasks` (UQ revision + stage) |
| Administration | `users` (one role each), `roles` (scope, `review_stage`), `permissions` (seeded allowlist), `role_permissions`, `app_settings`, `audit_events` |
| Notification | `notifications` (UQ dedupe_key), `notification_deliveries` (UQ notification + channel), `notification_settings` (singleton), `reminder_rules` |

`admin_change_requests` (V4 P1) is not created. Every mutable record has `row_version`; writes send `expected_row_version` and get `409 STALE_VERSION` when it differs.

Contract terms in a revision snapshot: title, type, reference, owner, start and expiry date, value, currency, renewal type, notice days, agreement version, and an optional free-text `description` (up to 1000 characters; blank is stored as none). The description is shown in lists and on the contract page, appears in the existing-versus-proposed table, and counts as metadata for the "applies on authorization" rule.

Derived values: notice deadline = effective expiry − notice days. Contract working status: PENDING_ACTIVATION, ACTIVE, EXPIRED, INACTIVE, TERMINATED. Record status is the open request's status, or the latest decided one.

## Access model

Two layers, both server side (`access.py`): a permission grant on the role (e.g. `CONTRACTS.INITIATE`) and a record scope.

| Scope | A user sees |
|---|---|
| ALL_RECORDS | every supplier and contract the role has a view grant for |
| OWN_RECORDS | contracts they own or created; suppliers they own or that are linked to those |
| OWN_ASSIGNED | the above, plus contracts with an explicit `contract_access` grant or an assigned review task |

What is out of scope answers 404 (so existence is not revealed) and is audited as `ACCESS_DENIED`. A review step is routed by the role's `review_stage` (FINANCE / LEGAL / FINAL); the Authorize permission alone grants nothing.

## Workflow

States: DRAFT → INITIATED → AUTHORIZED (executed later), with RETURNED (back to the maker) and REJECTED (closed), and DISCARDED for a never-submitted draft.

1. **Draft.** The maker creates a NEW shell, or a CHANGE / REVISION / RENEWAL on an effective contract (permission CONTRACTS.CREATE / MODIFY / REVISE / RENEW). One open request per contract. Terms are fully validated; a document is attached by uploading and binding its version.
2. **Initiate** (CONTRACTS.INITIATE, maker only, `expected_row_version`). The contract and request are locked in a fixed order, the revision is frozen, and a Finance and a Legal task are created, each assigned to the least-loaded eligible reviewer who is neither the maker nor the document uploader. Initiation fails with `NO_REVIEWER` if a step or the final approver cannot be staffed.
3. **Review.** Each assignee approves, rejects (remarks required) or returns (remarks required). Checks run in order: assigned and role routed → no self-approval (maker, uploader, someone who already decided another step) → valid action → task still open and the current revision → expected revision / row version → idempotency key (same payload replays the stored answer; a different payload is `409 IDEMPOTENCY_CONFLICT`).
4. **Join.** When Finance and Legal have both approved, a FINAL task is created for a business approver. Its approval sets the request AUTHORIZED.
5. **Return / reject.** Outstanding tasks are cancelled. A return keeps the revision as history; editing creates revision N+1 and re-initiation creates fresh tasks, so earlier approvals are never reused. A reject closes the request.
6. **Execution** (separate gate, CONTRACTS.EXECUTE, not the maker). Signed evidence (a SIGNED document of this contract) and dates are recorded. On or after the effective date the approved snapshot becomes the effective record in the same transaction as the audit event, and the contract becomes ACTIVE. A future date is stored as SCHEDULED. A CHANGE that touches only title, reference or owner and keeps the same document applies on final authorization (title, reference, owner and description are the metadata fields).
7. Every step writes audit events and notifications in the same transaction. SMTP is never called inside a business transaction.

## Notifications

- **Scan** (idempotent, runs once per business day at the configured time and catches up after a missed run): for each ACTIVE contract with an effective record, days = notice deadline − today.
  - before the deadline: the most urgent configured threshold reached (default 90 / 60 / 30 / 15 / 7 / 1 / 0), never replaying earlier ones, to the owner and the assigned procurement user (the contract creator);
  - a submitted request replaces initiation reminders with a deadline-risk notice to the pending reviewers (threshold 7 or less); an authorized request waits for execution without reminders;
  - overdue: a notice to owner and procurement user (or the pending reviewers), repeated once per day or week bucket, plus the configured escalation user;
  - a recipient who is inactive or has no access is skipped and an exception is written to the audit log.
- **Dedupe.** A deterministic key (type, contract, cycle = effective expiry, threshold or bucket, recipient) is unique, so repeat and concurrent scans create one notification and one email row. A new cycle starts when execution changes the expiry.
- **Delivery.** The worker claims queued or retry rows with row locks and a lease (`FOR UPDATE SKIP LOCKED`), rechecks that the recipient is active and can still see the contract, sends, and records SENT, or RETRY with backoff 1, 5, 30 minutes, then FAILED after 3 retries. The Message-ID is stable. SENT means SMTP accepted the message, not that it reached an inbox. In-app notifications stay available when SMTP fails.
- **Reading.** Always the recipient's own, and only while they can still see the contract; a revoked contract hides the notification and blocks its link.

## API (`/api/v1`, JSON, Bearer token except login; interactive docs at `/docs`)

| Area | Endpoints |
|---|---|
| Auth, dashboard | `POST /auth/login`, `GET /auth/me`, `GET /dashboard/summary` |
| Suppliers | `GET/POST /suppliers`, `POST /suppliers/check`, `GET/PUT /suppliers/{id}`, `POST /suppliers/{id}/deactivate` |
| Contracts | `GET/POST /contracts`, `GET /contracts/{id}`, `GET /contracts/{id}/history`, `GET /contracts/{id}/requests`, `POST /contracts/{id}/requests` |
| Documents | `GET/POST /contracts/{id}/documents`, `GET /documents/versions/{id}/content` |
| Requests | `GET/PUT/DELETE /contract-requests/{id}`, `POST /contract-requests/{id}/initiate`, `POST /contract-requests/{id}/execution`, `POST /approval-tasks/{id}/decision` |
| Administration | `GET/POST /users`, `GET/PUT /users/{id}`, `POST /users/{id}/activate`, `/deactivate`; `GET/POST /roles`, `GET/PUT /roles/{id}`, `GET /permissions`; `GET /audit`; `GET/PUT /settings` |
| Notifications | `GET /notifications`, `/unread-count`, `/{id}`, `PUT /{id}/read`, `PUT /read-all`; `GET/PUT /settings/notifications`, `POST /settings/notifications/test-email`; `GET /notification-deliveries`, `POST /notification-deliveries/{id}/retry` |
| Helpers | `GET /lookups`, `GET /health` |

Errors: `{"detail": {"code", "message", ...}}` with 401 not signed in, 403 missing permission or self-approval, 404 not found or out of scope, 409 `DUPLICATE_SUPPLIER`, `POTENTIAL_DUPLICATE`, `DUPLICATE_OPEN_REQUEST`, `STALE_VERSION` (with `current_row_version`), `INVALID_STATE`, `NO_REVIEWER`, `IDEMPOTENCY_CONFLICT`, 422 `VALIDATION_ERROR`, 429 on repeated test emails.

## Known limits

No reviewer reassignment or delegation; no administrative maker-checker; no screen to grant per-contract access; no login rate limit, password policy or password-change flow (the force-change flag is stored, not enforced); no automatic job that applies a scheduled execution; no virus scanning of uploads; SMTP exactly-once cannot be guaranteed after a crash between acceptance and commit. Each is either V4 P1 or listed as a later phase.
