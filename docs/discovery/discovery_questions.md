# Discovery Questions for Babu — Supplier Contract Management

**Customer / Project:** Northstar Enterprise Services (synthetic): supplier contract management discovery
**FDE / Team:** Meenakshi
**Discovery stage:** Initial
**Version:** v1.0 · 26 Nov 2026
**Structure:** Follows the 9-block FDE Customer Discovery Canvas. Each block shows what the brief already tells us (F / A / U), then the questions to ask Babu.

**Usage rule:** F = confirmed fact | A = assumption | U = unknown | D = decision | → = next action

> Guiding question: *Why can't Northstar see where a supplier agreement is, who acts next, which version is current, and what is about to renew or expire?*
>
> Ground rule from the brief: do not start from a predetermined AI architecture. These questions are about the problem, not the solution.

---

## Priority questions (if Babu's time is short, ask these first)

1. Which single pain hurts most today: delays, duplication, missed commitments (renewals/obligations), or uncontrolled document access? Can you give one recent real example?
2. Walk us through one recent agreement from request to signature to renewal. Who touched it, in which tool, and where did it wait?
3. Who must approve an agreement, and what decides that (value, category, risk, data access)? What happens when an approver is unavailable?
4. Which agreements are in scope for a first pilot: all categories and divisions, or one category (e.g. software) or one division?
5. What would make you say "this worked" in 3 months? Which number would you look at?
6. Who must never see what? (For example, can a business owner see pricing or Legal redlines for another division's contracts?)
7. Is there a hard deadline or event behind this request (an audit finding, a missed renewal, a penalty, a large supplier renegotiation)?

---

## 01 Customer & Stakeholders
*Who owns the problem? Who uses the process? Who makes decisions?*

**What the brief tells us**
- F Babu is the business owner for this discovery.
- F Procurement manages commercial agreements, supported by Finance, Legal, Compliance and business owners.
- F Northstar has multiple divisions.
- A Suppliers are external parties and probably exchange drafts with Procurement/Legal.
- U Who owns the end-to-end contract lifecycle? Who holds budget and sign-off for a new system?

**Questions**
1. Who owns the end-to-end contract process today: Procurement as a whole, a named contract manager, or each division?
2. Who requests a new supplier agreement? Is it always a business owner, or can Procurement or IT start one?
3. What role does each function play: Finance (budget, PO, payment terms?), Legal (templates, redlines, risk?), Compliance (supplier due diligence, data protection, sanctions?)?
4. Who signs agreements, and does the signatory change with contract value or type?
5. Do suppliers interact with the process directly (upload documents, sign) or only through email with Procurement/Legal?
6. Is each division run the same way, or does each have its own Procurement contacts and rules?
7. Who disagrees about the cause of the problem, and what does each group believe?
8. Who has the authority to approve the MVP scope and say whether it succeeded?

## 02 Business Objective
*Why change? What triggered the request? What matters most?*

**What the brief tells us**
- F Trigger: growth has scattered contract information across folders, emails and trackers.
- F Stakeholder concerns: delays, duplication, missed commitments, inconsistent document access.
- F Desired outcome: a controlled, easy-to-use system for agreements, people, documents, decisions and key dates.
- D The MVP and technology design have not been agreed; discovery must establish them.
- U Which concern ranks highest, and is there a deadline or external pressure?

**Questions**
1. What specifically made this a priority now? Was there a specific incident (a missed renewal, an auto-renewed contract you wanted to exit, an audit finding, a lost signed copy)?
2. Rank the four concerns (delays, duplication, missed commitments, document access) for the business. Why that order?
3. What does "controlled" mean to you: approvals enforced, access restricted, an audit trail, a single source of truth, or all of these?
4. What does "easy to use" mean: fewer tools, less email, a single place to check status, or something else?
5. Is this about cost savings, risk reduction, speed, or compliance? Which one would justify the investment?
6. Have you tried to fix this before (a shared tracker, SharePoint, a CLM product)? What happened?

## 03 Expected Outcomes
*What should improve? How will we measure success?*

**What the brief tells us**
- F Wanted: visibility of where an agreement sits, who acts next, which version is current, upcoming renewals/expiries.
- U No metrics or targets are defined.

**Questions**
1. How would you measure success in 3 and 6 months?
2. Candidate metrics. Which matter, and do you have any baseline numbers?
   - Request-to-signature cycle time (median / worst case)
   - Time waiting at each approval step
   - Number of agreements that expired or auto-renewed without review
   - Number of duplicate agreements with the same supplier
   - Time spent finding the current version / status
   - Number of "where is my contract?" follow-up emails or calls
   - Documents accessed by people who should not have had access
3. How much advance notice do you need before a renewal or expiry (30 / 60 / 90 days)? Does it depend on the contract type or notice period?
4. Is there a target, such as "no contract renews without review" or "approval within N business days"?
5. Who reports on contracts today, and to whom? What questions do they fail to answer?

## 04 Current Process / As-Is
*What happens from request to closure? Where are the handoffs?*

**What the brief tells us**
- F Contract information lives in several folders, emails and trackers.
- A Likely steps: request → supplier selection → drafting (template or supplier paper) → negotiation/redlines → Legal / Finance / Compliance review → approval → signature → storage → obligation tracking → renewal / amendment / termination.
- U Actual steps, owners, tools and wait times at each step.

**Questions**
1. Walk us step by step through a recent new agreement. Who did what, in which tool, and how long did it wait between steps?
2. How is a new contract request raised: email, form, ticket, meeting?
3. Whose paper is used: Northstar templates or supplier drafts? Who decides?
4. How are redlines and versions exchanged with suppliers: email attachments, shared folders, a document tool?
5. How does a contract move from one reviewer to the next? Who decides whether it goes to Legal, Finance or Compliance?
6. How are signatures collected (wet ink, e-signature, scanned PDF)? Where does the signed copy go?
7. After signature, who tracks obligations (deliverables, SLAs, price reviews, insurance certificates) and key dates?
8. How are renewals, amendments, extensions and terminations handled? Does an amendment follow the same flow?
9. Where are the handoffs that most often stall? Who chases them?
10. Is there a process for supplier onboarding (vendor master, due diligence) that must finish before the contract can be signed?

## 05 Core Problem & Pain Points
*What is going wrong? Which findings are verified?*

**What the brief tells us**
- F It is hard to see where an agreement sits and who must act next.
- F It is hard to know which document version is current.
- F It is hard to see which agreements will soon renew or expire.
- F Stakeholders report delays, duplication, missed commitments and inconsistent document access.
- F No root cause has been verified.
- A Hypotheses H1–H6 below (unverified).

**Questions**
1. Give one real example of each pain: a delay, a duplicate, a missed commitment, an access problem. What happened and what did it cost?
2. When something is delayed, is the time lost to active work (review, negotiation) or to waiting (sitting in someone's inbox)?
3. "Duplication": duplicate contracts with the same supplier, duplicate data entry across trackers, or duplicate document copies?
4. "Missed commitments": Northstar missing its own obligations, suppliers missing theirs, or missed renewal/termination notice dates?
5. Has anyone ever signed or relied on the wrong version? How was it discovered?
6. Are problems concentrated in a division, contract category, value band, or particular approver?

### Hypothesis test plan
Every hypothesis is an assumption (A) until evidence confirms or rejects it. None should drive design before it is tested.

| # | Hypothesis (A) | Evidence that confirms or rejects it | Data source |
|---|---|---|---|
| H1 | Status is invisible, so people chase by email and requests stall | Follow-up emails per contract; time a contract sits with no action | Email samples; tracker timestamps; interviews |
| H2 | Approval routing is unclear (who must approve depends on unwritten rules) | Contracts re-routed or sent back; approvers unsure if they must act | Interviews with Legal / Finance / Compliance; sample case trace |
| H3 | No single source of truth for documents, so wrong or old versions circulate | Contracts with multiple "final" copies; version conflicts found | Folder audit of ~20 agreements |
| H4 | Key dates are not tracked centrally, so renewals and notice periods are missed | Agreements auto-renewed or expired without review in the last 12 months | Trackers vs. contract text; Finance renewal invoices |
| H5 | No supplier/contract master, so duplicates arise across divisions | Same supplier with overlapping contracts in different divisions | Supplier list vs. agreement list across trackers |
| H6 | Folder permissions are inconsistent, so sensitive terms are over- or under-shared | Folders with broad access; people who cannot find what they need | IT/folder permission review; interviews |

## 06 Business Impact & Baseline
*How often? What cost, time, risk or rework results?*

**What the brief tells us**
- F Impact areas: delays, duplication, missed commitments, inconsistent access.
- F Scale and financial impact are not quantified.
- U Volume, cycle times, number of missed renewals, cost of rework.

**Questions**
1. How many active supplier agreements are there? How many new agreements, amendments and renewals per month?
2. What is the rough spread by category (managed services, infra, software, equipment, consulting) and by value?
3. How long does a typical agreement take from request to signature? The worst one you remember?
4. In the last year, how many agreements renewed or expired without anyone deciding? What did that cost?
5. How much staff time goes into chasing status, finding documents and reconciling trackers each week?
6. What is the risk exposure of an uncontrolled contract (financial penalties, data protection breach, audit finding, operational outage if a supplier contract lapses)?
7. Can we get data to build a baseline (trackers, a sample of contracts, email timestamps)?

## 07 Data, Systems & Constraints
*What systems, data, rules and dependencies exist?*

**What the brief tells us**
- F Data lives in folders, emails and trackers.
- F The weekend build must run locally; synthetic suppliers, contracts, users and policy files are allowed.
- F AI must not bypass human approvals or sensitive business permissions.
- U Which systems, which data fields, which rules, which integrations.

**Questions**
1. Which tools hold contract information: shared drives, SharePoint, email, Excel trackers, ERP (vendor master, POs), e-signature, ticketing?
2. What fields do the trackers hold (supplier, contract ID, value, start/end dates, notice period, owner, status)? Are they consistent across divisions?
3. Is there a supplier master (ERP / vendor list)? Is it the source of truth for supplier identity?
4. What documents make up an agreement: MSA, SOW, order form, NDA, DPA, amendments, schedules, certificates? Which are mandatory?
5. Are there written policies: approval matrix / delegation of authority, contract templates, clause playbook, procurement policy, retention rules?
6. Who may see what? Should access depend on division, role, contract confidentiality, or document type (e.g. pricing, Legal advice)?
7. What audit requirements exist: who approved, when, on which version, with what comment?
8. Are there regulatory or contractual constraints: data protection for suppliers handling personal data, sanctions screening, record retention periods?
9. Any constraints on AI use: can contract text be sent to an external AI model? Must answers cite the source document? Who may ask questions of which documents?
10. Are there integrations the business expects later (ERP, e-signature, email, calendar) that the MVP should not block?

## 08 Requirements & MVP Options
*What capabilities could help? What is the smallest useful pilot?*

**What the brief tells us**
- F No MVP or design has been agreed.
- F The build must show one working end-to-end contract workflow, with persisted data, document retrieval from authorized documents (RAG) and one useful MCP tool.
- D All options below are hypotheses to validate against what Babu tells us, not recommendations.
- A Candidate capabilities: single contract register; status + next-actor view; rule-based approval routing with human sign-off; document version control; key-date / renewal alerts; role-based document access; audit trail; search and Q&A over authorized contract documents.

**Questions**
1. If you could fix only one workflow first, which one: new agreement intake → approval, renewal review, or amendment?
2. Which capabilities are must-have for the pilot, and which can wait? (Use the candidate list above.)
3. Which users must be in the pilot (e.g. requester, Procurement, Legal, Finance, Compliance approver)?
4. Should approvals be sequential (Legal then Finance) or parallel? Can an approver reject, send back, or approve with conditions?
5. What should happen if someone tries to approve outside their authority or skip a step? Who can override, and must it be recorded?
6. What questions would people want to ask of the contract documents? For example: "What is the notice period?", "Which contracts with supplier X include a data processing clause?", "What's the liability cap?"
7. Should AI-assisted answers be advisory only, with a human confirming anything that affects an approval or a date?
8. What would a useful automated action look like for the MCP tool? For example, create a renewal reminder, look up a supplier, or draft a status summary. Which should never be automated?
9. What is explicitly out of scope for the pilot (e-signature, supplier portal, ERP integration, multi-currency, payments)?

## 09 Validation & Next Steps
*What must be confirmed? Who owns each decision?*

| Action | Owner | When (A) |
|---|---|---|
| Ask Babu the priority questions and blocks 01–08 | FDE team | Before Saturday |
| Obtain or agree a synthetic sample: ~10 suppliers, ~20 agreements, approval matrix, 2–3 policy documents | FDE team + Babu (confirm realism) | Before Saturday |
| Trace one real (or realistic) agreement end to end and map handoffs | FDE team | Before Saturday |
| Confirm the role / access matrix (who can see, edit, approve what) | Babu (decision) | Before Saturday |
| Confirm the approval rules (value thresholds, category triggers for Legal / Compliance) | Babu (decision) | Before Saturday |
| Agree the success metrics and the pilot workflow | Babu (decision) | Saturday morning |
| Present the one-page current-state understanding + candidate MVP | FDE team | Saturday morning |

- U Who in Northstar owns the policy documents and approval matrix used as the synthetic source of truth?
- D Babu: choose the pilot workflow and MVP boundary on Saturday, based on the evidence above.
