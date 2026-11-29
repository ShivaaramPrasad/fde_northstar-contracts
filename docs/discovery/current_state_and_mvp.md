# Current-State Understanding & Candidate MVP — Supplier Contract Management

**Customer / Project:** Northstar Enterprise Services (synthetic): supplier contract management
**FDE / Team:** Meenakshi
**Discovery stage:** Initial (before Babu's answers)
**Version:** v0.1 · 26 Nov 2026
**For:** Saturday morning review with Babu (business owner)

**Usage rule:** F = confirmed fact (from the brief or Babu) | A = assumption | U = unknown | D = decision
**How to update:** after talking to Babu, change each A / U to F (or delete it) and fill every `[Babu: …]` placeholder. Question numbers like `Q04.1` refer to block 04, question 1 in `discovery_questions.md`.

> **Problem statement (draft):** Northstar's supplier agreements are managed across folders, emails and trackers. As a result, nobody can reliably see where an agreement is, who must act next, which version is current, or which agreements are about to renew or expire. This causes delays, duplicate work, missed commitments and uncontrolled access to documents.

---

## Part 1 — Current-state understanding

### 1. Users & stakeholders
| Role | What they do today | Status |
|---|---|---|
| Business owner (Babu) | Owns the business outcome; decides the MVP and success measures | F |
| Business requester (division) | Needs a supplier agreement; owns the supplier relationship | F (role), A (raises the request) |
| Procurement | Manages commercial agreements end to end | F |
| Legal | Templates, redlines, contractual risk | F (involved), A (exact duties) |
| Finance | Budget, value, payment terms | F (involved), A (exact duties) |
| Compliance | Supplier due diligence, data protection, policy checks | F (involved), A (exact duties) |
| Supplier | Counterparty; exchanges drafts and signs | A |
| Signatory | Signs on Northstar's behalf; may depend on value | U `[Babu: Q01.4]` |

### 2. As-is process (assumed; confirm with Babu `Q04.1`)
```
Request (email/meeting) → Procurement picks up → Draft (template or supplier paper)
 → Negotiation / redlines by email → Review: Legal / Finance / Compliance (routing unclear)
 → Approval → Signature → Signed copy saved to a folder → Dates noted in a tracker (maybe)
 → Renewal / expiry noticed (or missed)
```
- F The information is spread across folders, email and trackers. There is no single place to look.
- A Every handoff happens by email, so status lives in people's inboxes.
- A Each division may keep its own tracker in its own format.
- U The actual steps, who owns each step, wait times, and how renewals and amendments are handled `[Babu: Q04.1–Q04.9]`

### 3. Data sources
| Source | Holds | Status |
|---|---|---|
| Shared folders | Contract documents, drafts, signed copies | F |
| Email | Requests, redlines, approvals, status chasing | F |
| Trackers (spreadsheets) | Contract list, dates, owners, status (probably inconsistent) | F (exist), A (contents) |
| Supplier / vendor master (ERP) | Supplier identity | U `[Babu: Q07.3]` |
| Policies: approval matrix, templates, clause playbook | Rules for routing and review | U `[Babu: Q07.5]` |

### 4. Approval decisions & controls
- F Approvals involve Procurement, Finance, Legal and Compliance.
- A Who must approve depends on contract value, category and risk (for example, Compliance reviews when a supplier handles personal data).
- A Today approvals are given informally by email. No reliable record shows who approved which version.
- U Approval matrix / delegation of authority, thresholds, sequential or parallel review, what happens when an approver is away `[Babu: Q08.4, Q07.5]`
- U Access rules: who may see pricing, Legal advice, other divisions' contracts `[Babu: Q07.6]`
- U Audit requirements `[Babu: Q07.7]`

### 5. Bottlenecks & pain points
| Pain (F from the brief) | Likely cause (A, to test) | Hypothesis |
|---|---|---|
| Can't see where an agreement is or who acts next | No shared status; handoffs by email | H1 |
| Delays | Unclear approval routing; waiting in inboxes | H1, H2 |
| Not sure which version is current | Copies spread across folders and email | H3 |
| Missed renewals / expiries / commitments | Key dates not tracked centrally | H4 |
| Duplication | No single supplier/contract register across divisions | H5 |
| Inconsistent document access | Folder permissions set case by case | H6 |

### 6. Measures (baseline unknown)
| Measure | Baseline | Target |
|---|---|---|
| Request-to-signature cycle time | U `[Babu: Q06.3]` | U |
| Wait time per approval step | U | U |
| Agreements that renewed or expired without review (last 12 months) | U `[Babu: Q06.4]` | A: 0 |
| Duplicate agreements with the same supplier | U | U |
| Time to find the current signed version | U | A: under 1 minute |
| Access to a document by someone without permission | U | A: 0 (and every attempt logged) |

### 7. Scope assumptions
- A The pilot covers **one workflow** for **one or two contract categories** across divisions, not the whole lifecycle.
- A Synthetic data only: about 10 suppliers, about 20 agreements, one approval matrix, and 2–3 policy/template documents.
- A Users sign in as predefined roles. Real SSO is not needed for the pilot.
- A Signatures, the supplier portal, ERP integration and payments are out of scope.

### 8. Unresolved questions (top priority)
1. Which pain ranks highest, and what triggered the request now? `Q02.1–2`
2. What are the approval rules (thresholds, category triggers, sequential or parallel)? `Q08.4`
3. What is the access matrix (who can see, edit and approve what)? `Q07.6`
4. How much notice is needed before a renewal or expiry? `Q03.3`
5. Which workflow should the pilot cover? `Q08.1`
6. Can contract text go to an external AI model? Must AI answers cite their source? `Q07.9`

---

## Part 2 — Candidate MVP (to validate on Saturday)

> D All of this is a **proposal**. It changes if Babu's answers or Saturday's new constraints point elsewhere.

### MVP goal
For one end-to-end workflow, an authorized user can see **where each agreement is, who acts next, which version is current and which key dates are coming up**. Every approval is made by a human with the right authority and is recorded in an audit trail.

### Candidate workflow: new agreement intake → approval → active, with key-date tracking
Chosen because it covers 5 of the 6 hypotheses (H1–H4, H6). H5 (duplicates) is partly covered by a duplicate-supplier warning at intake.

```
DRAFT ──submit──▶ IN_REVIEW ──all required approvals──▶ APPROVED ──signed copy uploaded──▶ ACTIVE
  ▲                  │                                                                     │
  └──send back───────┤ reject ──▶ REJECTED                                 renewal window ─▶ RENEWAL_DUE
                     │
          (required approvers come from the approval matrix: value, category, data risk)
```

### Must-have capabilities (pilot)
| # | Capability | Solves | Real / Simulated |
|---|---|---|---|
| 1 | Contract register (supplier, category, division, value, owner, dates, notice period, status) | H1, H5 | Real |
| 2 | Status + "who acts next" view for each user | H1 | Real |
| 3 | Rule-based approval routing from the approval matrix; approve / reject / send back with a comment | H2 | Real (synthetic matrix) |
| 4 | Authority check: users can approve only within their role/limit; denied actions stay denied | H2, H6 | Real |
| 5 | Document versions per agreement; one version marked current; approvals tied to a version | H3 | Real |
| 6 | Key-date tracking + "renewing / expiring soon" list | H4 | Real (alerts shown in the app; email simulated) |
| 7 | Role-based access to agreements and documents | H6 | Real (predefined users, no SSO) |
| 8 | Audit trail of every state change, approval and denied attempt | Controls | Real |
| 9 | Q&A over contract and policy documents the user is authorized to see, citing the source document | H3, H4 | Real (synthetic documents) |
| 10 | One useful MCP tool, e.g. *list agreements renewing in N days* or *get the status and next actor for an agreement*. Read-only; it cannot approve. | H1, H4 | Real |

### Guardrails (non-negotiable)
- AI and the MCP tool **can read, summarize and remind**, but they **cannot approve, change status, or widen access**.
- Document Q&A only searches documents the asking user is allowed to see. Every answer cites its source, and no answer replaces a human decision.
- Denied actions return an error, change nothing, and are logged.

### Out of scope / backlog
E-signature integration · supplier self-service portal · ERP / vendor master sync · obligation tracking after signature (SLAs, deliverables) · amendment and termination workflows · multi-currency · real email/calendar notifications · SSO · AI clause-risk scoring · deployment.

### How we will prove it works (maps to the assessment)
| Test | Expectation |
|---|---|
| Happy path | Requester creates an agreement → routed to the right approvers → all approve → signed copy uploaded → ACTIVE, with dates visible |
| Unauthorized access | A user from another division cannot view the agreement, its documents, or Q&A answers drawn from them |
| Over-authority approval | An approver below the value threshold is denied; the agreement stays IN_REVIEW; the attempt is logged |
| Failed action | Approving an old (non-current) version, or a step out of order, is rejected cleanly |
| Reliable approval path | Approval requires every required approver; the audit trail shows who approved, when and which version |
| Renewal visibility | An agreement inside its notice window appears as RENEWAL_DUE and through the MCP tool |

### Candidate technology fit (justify after discovery)
FastAPI backend (workflow, rules, authorization, audit) · React/TypeScript frontend · PostgreSQL (register, versions, approvals, audit) · pgvector for document Q&A filtered by the user's permissions · an MCP server offering the read-only tool(s). Runs locally with synthetic data.

### Decisions needed from Babu on Saturday
- D Confirm the pilot workflow and contract categories.
- D Confirm the approval matrix and access matrix (or approve our synthetic versions).
- D Confirm the success measures and renewal notice period.
- D Confirm what the MCP tool and AI may and may not do.
