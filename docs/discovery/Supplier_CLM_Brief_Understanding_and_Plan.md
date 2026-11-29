# Week 8 — Supplier Contract Management (Discovery Brief) — Understanding

## Context
Source: `Testleaf_FDE_Supplier_CLM_Learner_Discovery_Brief.pdf` (2 pages).
Section 3, point 1 (confirm team / point of contact) is out of scope.

## What the brief says
- **Customer:** Northstar Enterprise Services (synthetic), multi-division; buys managed services, infra support, software, equipment, consulting. Procurement owns agreements; Finance, Legal, Compliance and business owners support.
- **Pain:** contract info scattered across folders, emails, trackers → no visibility of agreement status, next actor, current version, upcoming renewals/expiries. Concerns: delays, duplication, missed commitments, inconsistent document access.
- **Outcome wanted:** controlled, easy-to-use system for supplier agreements, coordinating people, documents, decisions, key dates. MVP and tech design NOT agreed — must come from discovery.

## In-scope pre-Saturday tasks (Section 3, points 2–4)
2. Ask Babu (business owner) discovery questions — do not start from a predetermined AI architecture.
3. Document: as-is process, users, data sources, approval decisions, controls, bottlenecks, measures, scope assumptions, unresolved questions.
4. One-page current-state understanding + candidate MVP proposal for Saturday morning.

New constraints may arrive Saturday — design must follow evidence.

## Weekend build (for later)
- One working, locally testable end-to-end contract workflow (no deployment).
- Stack where justified: FastAPI, React/TS, PostgreSQL + pgvector, RAG over authorized docs, ≥1 useful MCP tool.
- AI must not bypass human approvals / permissions. Synthetic data allowed. State what's real vs simulated vs backlog.
- GitHub submission: discovery Q&A + open decisions + problem statement; MVP boundaries, architecture diagram, DB schema, API design; working app; tests (functional flow, unauthorized access, failed-action handling, reliable approval path); README + demo walkthrough.
- Assessed on: business understanding, engineering design, working system, AI/integration, security & testing, team demo.

## Proposed next step
Produce discovery artifacts as markdown in this folder:
- `discovery_questions.md` — grouped questions for Babu (process, users/roles, documents & versions, approvals & delegation, dates/renewals, controls/audit, access, metrics, scope/MVP, constraints).
- `current_state_and_mvp.md` — as-is template/draft (process, users, data sources, approvals, controls, bottlenecks, measures, assumptions, open questions) + one-page candidate MVP, with placeholders for Babu's answers.

## Verification
Review the markdown files; questions map 1:1 to the Section 3.3 documentation headings and Section 6 assessment criteria.
