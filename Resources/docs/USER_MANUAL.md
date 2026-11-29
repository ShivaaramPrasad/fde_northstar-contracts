# Northstar CLM — User Manual

Step-by-step instructions for every module and every business process. The screens shown use the synthetic demo data; the demo users and their roles are in section 2.

**How to read this manual.** Part A explains each menu on its own. Part B follows a whole business process from start to finish across the people involved. If you only need one task, go to Part B.

Contents

1. Getting started
2. Who can do what
3. **Part A: modules** — Dashboard, Suppliers, Contracts, Notifications, Users, Roles, Audit History, Settings
4. **Part B: processes** — register a supplier; renew a contract; create a new contract; revise or change a contract; handle a returned or rejected request; record execution; follow notice deadlines and reminders; onboard a user; change a role; check and retry email delivery
5. Messages you may see and what to do
6. Glossary
7. **What each demo user sees** (a walkthrough per sign-in)

---

## 1. Getting started

### 1.1 Sign in

1. Open the application address given by your administrator (demo: http://localhost:5190).
2. Type your **Username** and **Password**, then press **Sign in**.
3. A wrong username, a wrong password and a deactivated account all show the same message, "Invalid username or password". If you are sure the details are right, ask your administrator whether your account is active.

![Sign in](manual/01_login.png)

A session lasts 30 minutes. If it expires, or an administrator deactivates your account, the next action returns you to this page. Use **Sign out** (top right) when you finish.

### 1.2 The screen layout

- **Left menu.** WORKSPACE: Dashboard, Suppliers, Contracts. ADMINISTRATION: Users, Roles, Audit History, Settings. You see only the menus your role allows.
- **Top bar.** Breadcrumb, the **bell** (unread notifications), your name, role and record scope, and **Sign out**. The arrow icon collapses the menu.
- **Work area.** Each screen has a title, a short description, filters, a table or form, and a note at the bottom that restates the rule that applies.

### 1.3 Things that work the same everywhere

- **Buttons appear only if you may use them.** The server decides; if you cannot see **Authorize** or **Renew**, you do not have that right on that record.
- **Search / Clear.** Filters apply when you press **Search** (or Enter); **Clear** resets them.
- **Statuses** are shown as coloured labels. *Working status* describes the contract that is in force. *Record status* describes the pending change (see the glossary).
- **Dates** are shown as `31 Dec 2026`. Form date fields follow your browser's format.
- **Changed by someone else.** If a record changed while you had it open, saving shows "Record changed; refresh." Reload the page and repeat your change.

---

## 2. Who can do what

Roles in the demo (password for all demo users: `Northstar#2026`).

| Role (demo users) | What it is for | Sees |
|---|---|---|
| Procurement Officer (`procurement01`, `procurement02`) | The **maker**: registers suppliers, creates contracts, raises renewals, revisions and changes, initiates reviews | Own + assigned records |
| Finance Reviewer (`finance01`, `finance02`) | Finance step of a review | Contracts assigned to them |
| Legal Reviewer (`legal01`, `legal02`) | Legal step of a review | Contracts assigned to them |
| Business Approver (`business01`) | Final decision after Finance and Legal | Contracts assigned to them |
| Contract Administrator (`contracts01`) | Records signed execution; makes approved terms effective | All records |
| Procurement Manager (`manager01`) | Read-only oversight; receives overdue escalations | All records |
| Auditor (`auditor01`) | Reads contracts and the audit history | All records |
| Administrator (`admin.maker`) | Users, roles, settings, email delivery logs. No access to contracts | All records |

**Record scope.** *All records*: everything your role has a view right for. *Own + assigned*: contracts you own or created, contracts you were given access to, and contracts where a review step is assigned to you. Anything outside your scope is simply not found: you cannot tell whether it exists.

**Segregation of duties (always on).**
- Nobody can approve a request they created, or a document they uploaded.
- A person cannot decide two steps of the same review.
- Execution needs a different person from the maker.
- The Authorize right alone is not enough: the review step must also be routed to your role.

---

# Part A: Modules

## 3. Dashboard

Shows where attention is needed. The numbers follow your permissions and record access.

![Dashboard](manual/02_dashboard.png)

1. Open **Dashboard** in the left menu.
2. Read the four counters: **Active suppliers**, **Active contracts**, **Due renewals** (notice deadline within 30 days) and **Overdue notices** (deadline already passed). Click a counter to open the matching list.
3. **Upcoming notice deadlines** lists contracts inside the window, nearest first. The label is **DUE SOON** (deadline ahead) or **OVERDUE** (deadline passed). Click a contract to open it.
4. **My work queue** shows your open requests, reviews assigned to you, and requests returned to you for correction.

> The *notice deadline* is the expiry date minus the notice period. It is the last day to act, not the day the contract ends.

## 4. Suppliers

One supplier master, with no duplicates.

![Suppliers list](manual/04_suppliers.png)

### 4.1 Find a supplier

1. Open **Suppliers**.
2. Type a name, supplier ID or registration number in **Search**, optionally pick a **Category** or **Working status**, then press **Search**.
3. The table shows Supplier ID, Legal name, Category, Country, number of contracts you can see, Status, and Operation (**View**, **Edit**).
4. Use the page buttons under the table when there are more than 10 suppliers.

You see a supplier if your scope is all records, you own it, or it is linked to a contract you can see. Inactive suppliers stay searchable.

### 4.2 Open a supplier

1. Click the legal name or **View**.
2. The profile shows identity and contact details and **Associated contracts** with their expiry and notice deadline. Click a contract ID to open it.

![Supplier profile](manual/06_supplier_profile.png)

### 4.3 Add a supplier

1. Press **+ Add Supplier** (needs the Suppliers/Create right).
2. Fill **Company information**: Legal supplier name, Category, Country, Registration ID (Tax number is optional; Supplier code is generated).
3. Fill **Contact and address**: Contact person, Email, Phone, Supplier owner, Registered address. All fields marked * are required.
4. While you type the name and registration ID, the screen checks for duplicates:
   - A **red "Duplicate detected"** banner means the same registration ID in the same country, or the same legal name (ignoring capitals, punctuation and endings such as Ltd, Pvt, Inc), already exists. Saving is refused. Open the existing record instead.
   - A **yellow "similar supplier"** banner means a close match. You may continue, but you will be asked to confirm that it is a different company.
5. Press **Register Supplier**. If a confirmation appears, check the named supplier, then press **It is different: save**.

![Duplicate detected](manual/05_supplier_duplicate.png)

### 4.4 Edit a supplier

1. On the list or profile, press **Edit** (needs Suppliers/Modify).
2. Change the fields and press **Save Supplier**. The same duplicate rules apply. The audit history records the old and new values.

### 4.5 Deactivate a supplier

1. Open the profile and press **Deactivate**, then confirm.
2. The supplier and all its contracts are kept and stay searchable; no new contract can be created for it.

## 5. Contracts

The workspace for agreements, their documents and every change to them. Renewals, revisions, approvals and execution all happen here.

![Contracts list](manual/07_contracts.png)

### 5.1 The list

1. Open **Contracts**. There are two tabs:
   - **All accessible contracts**: everything you may see.
   - **My assigned reviews**: only contracts where a review step is waiting for you.
2. Filter by Search, **Working status**, **Record status**, **Request type** or **Notice** (due or overdue), then press **Search**.
3. In each row, **Operation** shows only what you may do: **View**, **History**, **Modify**, **Renew**, **Revise**, **Initiate** (finish a draft), **Edit**, **Authorize**.

### 5.2 The contract page

Click a contract ID. The header buttons depend on your rights and the contract's state: **Renew Contract**, **Initiate Revision**, **Modify**, **Initiate request / Edit request**, **Authorize**, **Record execution**.

![Contract overview](manual/09_contract_overview.png)

| Tab | What it shows |
|---|---|
| **Overview** | The description and the terms in force (supplier, owner, reference, dates, notice deadline, value), working and record status, and **Next action** (for example "Notice due 2026-12-01 (3 days)"). |
| **Documents** | Every document version with type, status (EFFECTIVE, PROPOSED, HISTORICAL, SIGNED, SUPPORTING), who uploaded it and when. **Download** opens the file. **Add supporting evidence** uploads an extra file. |
| **Revisions** | Requests of type New, Change and Revision. |
| **Renewals** | Renewal requests: proposed period, value, reason and status. |
| **Approvals** | The current or latest request's Finance, Legal and Final steps: reviewer, decision, date, remarks. |
| **Activity History** | Read-only trail of every action on this contract. |

![Documents tab](manual/10_contract_documents.png)

> Only the **effective** agreement defines the current terms. A pending, returned or rejected request never changes them.

Details of each action are in Part B (sections 11 to 20).

## 6. Notifications

### 6.1 The bell

1. The bell in the top bar shows how many notifications you have not read.
2. Click it to see the four latest. Click one to mark it read and open the contract it concerns.
3. **Mark all as read** clears the count. **View all notifications** opens the Notification Center.

![Bell](manual/03_bell.png)

### 6.2 Notification Center

1. Open it from the bell, or at `/notifications`.
2. Filter by **Show** (All / Unread), **Event type** or **Search** (contract ID or supplier).
3. Each row shows the title, contract, message, age, email delivery state, and an **Open** link.

![Notification Center](manual/19_notification_center.png)

| Event | Who receives it |
|---|---|
| Renewal action required | Contract owner and assigned procurement user, before the notice deadline |
| Notice deadline overdue | Same people, daily (or weekly) until resolved, plus the escalation user |
| Renewal awaiting your review | The assigned reviewer of a step |
| Review near deadline / overdue | Reviewers with a pending step when the notice deadline is close or passed |
| Request returned / rejected | The maker |
| Request authorized / Agreement executed | The maker and the contract owner |

Notifications are private. If you lose access to a contract, its notifications disappear and their links stop working.

## 7. Users (administrators)

![Users](manual/20_users.png)

### 7.1 Find and manage users

1. Open **Users**. Search by username, name or email; filter by working status.
2. **View / Modify** opens the user. **Activate** or **Deactivate** changes whether the person can sign in. Deactivation takes effect on that person's very next action.
3. You cannot deactivate your own account or change your own role.

### 7.2 Add a user

1. Press **+ Add User**.
2. Fill **Basic details**: Username (letters, digits, dot, dash, underscore), Full name, Email, Mobile, Employee ID, Department.
3. Under **Access and security**, choose the **Role**. The effective access scope shows beneath it and comes from the role.
4. For a local demo you may type a **Temporary password** (at least 10 characters). It is stored only as a hash and never written to the audit history. Leave it empty to set credentials later.
5. Press **Create user**. The account starts **INACTIVE**.
6. Back on the list, press **Activate**. This is refused while credential setup is pending.

![Add user](manual/21_add_user.png)

## 8. Roles (administrators)

![Roles](manual/22_roles.png)

1. Open **Roles** to see each role's description, access scope, review step, number of users and status.
2. **View / Modify** opens the permission matrix: one row per menu, one column per action (Create, View, Modify, Initiate, Authorize, Delete, Renew, Revise, Download, Execute, Retry). A dash means the action does not exist for that menu.
3. To change a role: edit the **Access scope**, the **Review step routed to this role** (Finance, Legal or Final), the status, and tick or untick actions. **Select All** and **Unselect All** help.
4. Press **Save Role**. The change applies to everyone holding the role on their next action.
5. To create a role, press **+ Add Role**, fill the details, tick permissions and press **Add Role**. Only permissions from the built-in list can be granted.
6. You cannot remove your own role's access to role management. *Delete* means controlled deactivation (and, for a draft request, discarding it), never removal of history.

![Role permissions](manual/23_role_permissions.png)

## 9. Audit History

Who did what, to which record, and when. Read-only.

![Audit History](manual/26_audit.png)

1. Open **Audit History** (needs the Audit History/View right).
2. Filter by **Search** (actor or record), **Module** or **Action**, then press **Search**.
3. Click **View details** on a row to see the time, actor, correlation ID, the values **before** and **after** a change, and extra details. Passwords and other secrets are never recorded.
4. You see events for contracts you may see. Refused attempts (for example someone opening a contract they cannot see) are recorded as `ACCESS_DENIED`.

The **Email delivery** tab (needs the Email delivery/View right) is described in section 20.

## 10. Settings (administrators)

### 10.1 General

1. Open **Settings → General**.
2. **Alert window before notice (days)** can be changed (1 to 365) and saved. Other values (time zone, approval routing, allowed file types, file size limit, session timeout, self-approval = always denied) are shown for information.

![Settings](manual/24_settings_general.png)

### 10.2 Notifications

1. Open **Settings → Notifications**.
2. Set **Automated reminders** on or off (off stops all scans).
3. Tick the **reminder thresholds** (days before the notice deadline: 90, 60, 30, 15, 7, 1, On deadline).
4. Set the **Schedule time** and **Time zone** (default 09:00 Asia/Kolkata) and the **Overdue escalation** frequency (daily or weekly).
5. Choose channels (**In-app**, **Email**; at least one) and recipients (**Contract owner**, **Assigned procurement owner**, **Escalation enabled**) and the **Escalation recipient**.
6. Press **Save Settings**. Invalid input (duplicate threshold, bad time, unknown time zone, no channel) is refused with a message.
7. **Send test email** queues a synthetic message to your own address (not to any address you type), at most once a minute.

![Notification settings](manual/25_settings_notifications.png)

---

# Part B: Processes

## 11. Process: register a supplier

*Who:* Procurement Officer. *Result:* one unique supplier record, ready to be linked to contracts.

1. Check it is not already there: **Suppliers → Search** by name or registration ID.
2. If not found, press **+ Add Supplier** and complete the form (section 4.3).
3. Watch the live banner. Red: stop and use the existing supplier. Yellow: verify it is a different company.
4. Press **Register Supplier**. The supplier gets a code (for example SUP-0007) and appears in the list as ACTIVE.

## 12. Process: renew a contract (the main flow)

*People:* Procurement Officer (maker) → Finance Reviewer and Legal Reviewer (in parallel) → Business Approver → Contract Administrator.
*Result:* the contract's effective dates and terms move to the renewal period, only after signed evidence is recorded.

```
Maker drafts ─▶ Initiate ─▶ Finance ┐
                         └▶ Legal   ┴▶ Final decision ─▶ AUTHORIZED ─▶ Execution (signed) ─▶ new terms effective
                 any step can RETURN (maker corrects, new round) or REJECT (request closed)
```

### Step 1: the maker prepares the renewal

1. Open **Contracts**, find the contract (for example CTR-004) and press **Renew** (or open it and press **Renew Contract**). Only an effective contract with no other open request can be renewed.
2. The form shows the current agreement (read only) and a proposal pre-filled with a start date the day after expiry and a one-year term. Adjust the optional **Description** (what the agreement covers), **Start date**, **Expiry date**, **Contract value**, **Notice period**, **Renewal type** and the other fields. The **Notice deadline** is calculated for you.
3. Press **Upload new version** and choose the renewal document (PDF or DOCX, up to 10 MB). Its name appears beside the button.
4. Write the **Renewal justification**.
5. Press **Initiate**. (**Save Draft** keeps it for later; open the contract and press **Initiate request** when ready.)

![Renew form](manual/11_renew_form.png)

On success you land on the contract's **Approvals** tab. The request is now frozen, and the Finance and Legal steps are assigned to named reviewers who are not you and did not upload the document.

![Approvals after initiate](manual/12_approvals_after_initiate.png)

The **Activity History** tab already shows the submission.

![Activity history](manual/13_activity_history.png)

### Step 2: Finance and Legal review (in parallel)

Each reviewer does the same:

1. A notification "Renewal awaiting your review" arrives (bell and email).
2. Open **Contracts → My assigned reviews**.
3. In the row, press **Authorize**.

![My assigned reviews](manual/14_my_reviews.png)

4. Read **Existing vs proposed information**: only the fields that change are listed, with a link to view each document version. Read the **Reason**.
5. Check **Approval progress** (Finance, Legal, Final) and who is assigned.
6. Type **Remarks** (required for Reject and Return, optional for Authorize).
7. Press one of:
   - **Authorize**: approve your step.
   - **Return**: send it back to the maker for correction (remarks required).
   - **Reject**: refuse the request and close it (remarks required).

![Authorize screen](manual/15_authorize.png)

When Finance **and** Legal have both authorized, the Final step is created automatically.

### Step 3: final decision

The Business Approver repeats the steps above for the **Final decision**. When they press **Authorize**, the request becomes **AUTHORIZED**.

> **Authorized is not signed.** The contract's dates and value are still the old ones. The maker and the contract owner are told that the renewal was authorized.

### Step 4: record execution

See section 16. Only after this step do the new terms take effect.

### What the maker can follow

At any time, the contract page's **Approvals** tab shows who has decided, and **My work queue** on the dashboard counts open and returned requests.

## 13. Process: create a new contract

*People:* Procurement Officer → reviewers → Contract Administrator. *Result:* an ACTIVE contract with an effective record.

1. **Contracts → + Add Contract** (needs Contracts/Create).
2. Choose the **Supplier** (an active supplier you can see), then fill title, type, reference, owner, the optional **Description** (up to 1000 characters), start and expiry dates, notice period, value, currency and renewal type. Check the calculated **Notice deadline**.
3. Press **Save Draft**. The contract appears with working status **PENDING ACTIVATION** and a New request in **DRAFT**.
4. On the draft page, press **Upload new version** and attach the agreement document.
5. Press **Initiate**. Review proceeds exactly as in section 12, steps 2 and 3.
6. After final authorization the contract is still PENDING ACTIVATION. A Contract Administrator records the signed execution (section 16); the contract then becomes **ACTIVE** and enters the reminder schedule.

![Add Contract](manual/08_add_contract.png)

If you no longer want a draft that was never submitted, open it and press **Discard draft**.

## 14. Process: revise or change a contract

*Use* **Revise** for a corrected or amended agreement document. *Use* **Modify** (a change) for adjusting details of the contract.

1. Open the contract and press **Initiate Revision** or **Modify**.
2. Edit the proposed terms and attach the new document (a revision needs one).
3. Enter the **Reason for change**, then **Initiate**.
4. Review and authorization are identical to section 12.
5. **What happens afterwards:**
   - If the change touches only the **title, reference, owner or description** and keeps the same document, it takes effect as soon as it is finally authorized.
   - Any other change (dates, value, notice period, renewal type, document) waits for **execution** with signed evidence, like a renewal.

Only one request can be open on a contract. If you try to start a second one, the message names the request that is already open; open it from the link.

## 15. Process: a request is returned or rejected

### Returned (a reviewer asks for corrections)

1. The maker receives "Request returned for correction". The contract's record status is **RETURNED** and the reviewer's remarks appear at the top of the request page.
2. Open the contract and press **Edit request** (or **Initiate** from the list).
3. Correct the terms or upload a corrected document. Saving creates a **new revision**; the earlier round stays on file.
4. Press **Re-initiate**. New review steps are created. **Approvals from the earlier round are not reused**; every reviewer decides again.

### Rejected (a reviewer closes the request)

1. The maker receives "Request rejected" with the remarks. The request is closed and the contract keeps its current effective terms.
2. When appropriate, start a new request (for example **Renew**) with corrections.

## 16. Process: record execution (signed agreement)

*Who:* Contract Administrator (not the maker). *When:* a request is **AUTHORIZED** and not yet applied. *Result:* the approved terms become the effective record.

1. Open the contract. A **Record execution** button is shown.
2. Press it. In the window, either choose an already uploaded **Signed document**, or press **Upload signed** and attach the signed PDF or DOCX (it is stored as a signed document).
3. Enter **Executed on** (the signing date; it cannot be in the future) and **Effective from**.
4. Press **Record execution**.
   - If **Effective from** is today or earlier, the approved terms take effect immediately and the contract is ACTIVE with the new dates.
   - If it is in the future, the execution is stored as **scheduled**; the current terms remain until you confirm execution again on or after that date.
5. The previous terms and all document versions remain in the history. The reminder cycle for the next notice deadline starts from the new expiry date.

![Contract awaiting execution](manual/16_contract_ready_for_execution.png)

![Record execution](manual/17_execution.png)

![After execution](manual/18_after_execution.png)

## 17. Process: follow notice deadlines and reminders

*Who:* contract owner, procurement user, reviewers, escalation user. *Automatic.*

1. Every day at the configured time (default 09:00 India time) the system checks every ACTIVE contract. A missed run is caught up later the same day.
2. For a contract that has no submitted request, you are notified at the **most urgent threshold reached** (default 90, 60, 30, 15, 7, 1 and 0 days before the notice deadline). Earlier thresholds are not replayed.
3. **What you should do:** open the contract from the notification and start a renewal (section 12) or revise it, in time.
4. When a request is **submitted**, initiation reminders stop. Pending reviewers get a "review near deadline" notice when 7 days or less remain.
5. When a request is **authorized**, reminders stop until execution is recorded.
6. If the deadline passes with no decision, the owner and procurement user are notified **overdue** each day (or week), and the configured escalation user too.
7. Notifications also arrive by email (when enabled). The in-app bell works even if email fails.

Where to look: the **bell**, **Notification Center**, the **Dashboard** (Upcoming notice deadlines, Overdue), and **Contracts → Notice: Due or overdue**.

## 18. Process: onboard a user

*Who:* Administrator.

1. **Users → + Add User**; fill the details and choose the role (section 7.2).
2. Set a temporary password if your procedure allows it, then **Create user**.
3. Press **Activate** on the list. The person can now sign in with the username and temporary password.
4. To remove access later: **Deactivate**. The person is blocked on their next action.

## 19. Process: change what a role can do

*Who:* Administrator.

1. **Roles → View / Modify** on the role.
2. Tick or untick permissions and, if needed, change the scope or the review step.
3. **Save Role**. Everyone with that role gets the new rights on their next action.
4. Check **Audit History → Module: Roles** to see the before and after.

> To make someone a Finance, Legal or Final reviewer, their role needs both the **Contracts/Authorize** permission and the matching **review step**. Authorize alone does not make a person a reviewer.

## 20. Process: check and retry email delivery

*Who:* an Administrator or Auditor with the delivery rights.

1. **Audit History → Email delivery**.
2. Filter by status (QUEUED, SENDING, SENT, RETRY, FAILED) or search by contract or notification ID.
3. **SENT** means the mail server accepted the message, not that it reached an inbox. **RETRY** means the system will try again (after 1, 5 and then 30 minutes). **FAILED** means all attempts were used, or the recipient lost access.
4. Press **View** for the error code and message ID. For a failed delivery, an administrator can press **Retry**; it is queued again and the retry is audited.

![Email delivery](manual/27_email_delivery.png)

A failed email never undoes a decision, and the in-app notification stays available.

---

## 21. Messages you may see and what to do

| Message | Meaning | What to do |
|---|---|---|
| Invalid username or password | Wrong details, or the account is inactive | Retry; otherwise ask your administrator |
| Session expired or invalid | Your 30 minutes ended, or the account was deactivated | Sign in again |
| You do not have permission to … | Your role lacks that right | Ask your administrator if you need it |
| Contract not found / Supplier not found | It does not exist, or it is outside your scope | Check the ID; ask the owner for access |
| This looks like a duplicate of … | Same registration ID in the country, or same legal name | Open the existing supplier |
| A similar supplier name exists | Close match | Verify, then confirm only if it is a different company |
| … is already open for this contract | One open request per contract | Open that request, finish or discard it |
| A contract document is required before initiating | No document attached | Upload the document, then Initiate |
| No eligible Finance/Legal reviewer is available … | Nobody can be assigned (the maker and the uploader are excluded) | Ask an administrator to add or activate a reviewer |
| No self-approval: you created this request | You tried to decide your own work | Another reviewer must decide |
| This review step is not assigned to you | The step belongs to another reviewer | Leave it to the assigned person |
| Remarks are required to reject or return | Reject and Return need a reason | Type the reason |
| Record changed; refresh. | Someone else changed it first | Reload the page and repeat |
| This task is no longer open | Already decided, or the request moved on | Reload; check the Approvals tab |
| Only an authorized, not yet applied request can be executed | Wrong state for execution | Check the request status |
| Signed evidence must be an uploaded SIGNED document of this contract | The chosen file is not a signed document | Use **Upload signed** |
| Unsupported file type / larger than 10 MB | Only PDF and DOCX up to 10 MB | Convert or compress the file |
| A test email was just sent; wait a minute | Rate limit | Try again later |

## 22. Glossary

- **Maker / checker:** the person who prepares a request / the people who review it.
- **Working status:** state of the contract in force: Pending activation, Active, Expired, Inactive, Terminated.
- **Record status:** state of the latest request: Draft, Initiated, Returned, Rejected, Authorized.
- **Request types:** New (new contract), Change (modify details), Revision (amended document), Renewal (new period).
- **Effective record:** the executed terms that currently apply. Only execution (or an authorized metadata-only change) changes it.
- **Revision / round:** a numbered version of a request. A return creates the next one.
- **Authorize:** approve a review step. It is not signing.
- **Execution:** recording signed evidence and dates so the approved terms take effect.
- **Notice deadline:** expiry date minus notice period; the last day to give notice.
- **Cycle:** the period between one effective expiry date and the next; reminders are sent once per cycle.
- **Scope:** which records a role may see: All, Own, or Own + assigned.

---

## 23. What each demo user sees

Sign in with each user (password `Northstar#2026`) to follow along. The data below is the clean demo data: CTR-001 notice due in 3 days, CTR-002 renewal in review with Finance already approved, CTR-003 revision in review and past its notice deadline, CTR-005 change returned by Legal, CTR-004 untouched.

| User | Role | Menus | Try this |
|---|---|---|---|
| `procurement01` | Procurement Officer | Dashboard, Suppliers, Contracts | Sections 4, 5, 12 to 15: suppliers, renewals, revisions |
| `procurement02` | Procurement Officer | Dashboard, Suppliers, Contracts | Own contracts only; finish the returned CTR-005 (section 23.1) |
| `finance01`, `finance02` | Finance Reviewer | Dashboard, Suppliers, Contracts | Whichever is assigned authorizes (section 12, step 2) |
| `legal01`, `legal02` | Legal Reviewer | Dashboard, Suppliers, Contracts | Whichever is assigned authorizes |
| `business01` | Business Approver | Dashboard, Suppliers, Contracts | Final decision, once Finance and Legal approve (section 23.4) |
| `contracts01` | Contract Administrator | Dashboard, Suppliers, Contracts | Record execution (section 16) |
| `manager01` | Procurement Manager | Dashboard, Suppliers, Contracts | Read-only; receives overdue escalations (section 23.2) |
| `auditor01` | Auditor | Dashboard, Suppliers, Contracts, Audit History | Read-only; audit trail (section 23.3) |
| `admin.maker` | Administrator | Dashboard, Users, Roles, Audit History, Settings | Sections 7 to 10, 18 to 20 |
| `legal03` | Legal Reviewer, **not activated** | none | Cannot sign in until activated (section 23.5) |

### 23.1 `procurement02`: sees only their own contracts

1. Sign in and open **Contracts**. Only contracts Priya owns or created are listed (here CTR-002 and CTR-005); CTR-001, CTR-003 and CTR-004 belong to another maker and are not visible, and opening them by address gives "not found".
2. **CTR-005** is record status **RETURNED**: the **Initiate** link is available. Open it, read Legal's remarks at the top, correct, and **Re-initiate** (section 15).
3. **CTR-002** is already in review, so the row offers only **View** and **History**: no second request can be started.

![procurement02 contracts](manual/u_procurement02_contracts.png)

### 23.2 `manager01`: oversight and escalation

1. Sign in. The menus match the other read-only roles; there is no **+ Add Contract** button and no **Renew**, **Authorize** or **Execute** action anywhere.
2. **Contracts** lists all five contracts (all-records scope).
3. **Notification Center** holds the overdue escalation: when a contract is past its notice deadline, the configured escalation user (Meera Iyer) is told in addition to the owner and procurement user. The example is CTR-003: "Renewal review is past the notice deadline". Click **Open** to go to the contract.

![manager01 notifications](manual/u_manager01_notifications.png)

### 23.3 `auditor01`: read-only audit

1. Sign in. Besides the workspace menus there is **Audit History** (and nothing else under Administration).
2. **Audit History**: filter by module or action; **View details** shows before and after values. Refused attempts appear as `ACCESS_DENIED`, failed sign-ins as `LOGIN_FAILED`.
3. Open any contract (all five are visible). The page has no action buttons: the auditor can read the tabs, including **Activity History**, but cannot change anything.

![auditor01 audit history](manual/u_auditor01_audit.png)

![auditor01 contract page](manual/u_auditor01_contract.png)

### 23.4 `business01`: final decision

1. Sign in right after the demo data is loaded: the dashboard and **My assigned reviews** are empty. This is correct. The final step is created only after **both** Finance and Legal authorize a request.
2. Once they have (section 12, step 2), a "Renewal awaiting your review" notification arrives. Open **Contracts → My assigned reviews → Authorize**, read the existing-versus-proposed table, add remarks and press **Authorize**, **Return** or **Reject**.
3. Authorize makes the request AUTHORIZED. It does not change the contract's terms; execution (section 16) does.

![business01 dashboard](manual/u_business01_dashboard.png)

### 23.5 `legal03`: an account that cannot sign in

`legal03` exists but is **INACTIVE**. Signing in shows "Invalid username or password" (the same message as a wrong password, by design). An administrator makes the account usable with **Users → Activate** (section 18); activation is refused while the credential is still pending.

![legal03 refused](manual/u_legal03_refused.png)

### 23.6 `finance02`, `legal02`: the alternate reviewers

Reviewers are assigned per request (least loaded first), so the first request goes to `finance01` and `legal01`, and the next may go to `finance02` and `legal02`. A reviewer who is not assigned sees neither the contract nor the task; this is expected, not a fault. Check the contract's **Approvals** tab to see who is assigned before signing in.
