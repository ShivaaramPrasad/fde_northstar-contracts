# Northstar Renewal MVP — React UI

React + TypeScript (Vite) front end for [`../northstar_api`](../northstar_api). It covers the five screens in the design:
due renewals, contract detail, renewal form, my reviews and renewal history.

## Run it (two terminals)

**Terminal 1: API** (Python venv)
```powershell
cd <repo>
.\.venv\Scripts\Activate.ps1
cd northstar_api
python -m scripts.init_db                 # optional: fresh demo data
uvicorn app.main:app --reload --port 8000
```

**Terminal 2: UI** (Node; the Python venv makes no difference here)
```powershell
cd <repo>\northstar_ui
npm install                               # first time only
npm run dev
```
Open **http://localhost:5173**. Vite forwards every `/api/...` call to `http://127.0.0.1:8000`
(see `vite.config.ts`), so no CORS setup is needed.

## Try the full renewal flow

Use the demo account buttons on the sign-in page (password for all: `Northstar@123`).
The token is kept in memory only, so **refreshing the page signs you out**. That is deliberate; sign in again.

1. **Kavya (Procurement)** lands on *Due for renewal*: the deadline runway shows CLM-102 past notice and CLM-101 due.
   Select **Start renewal** on CLM-101, fill the form, **Save draft**, then **Submit for review**.
2. **Sign out → Sanjay (Legal)**: *My reviews* shows REN-001. Open it and select **Approve**.
3. **Sign out → Priya (Finance)**: open REN-001 and **Approve**. The page says Anita now has the final decision.
4. **Sign out → Anita (Approver)**: open REN-001 and **Approve**. The progress bar reaches *Approved*.
5. **Back as Kavya**: *All renewals → REN-001* shows the full history timeline.

Also worth trying:
- As Priya, **Return for changes** with remarks → as Kavya, the request shows the reviewer's note. **Edit proposal**
  saves revision 2, then **Submit again for review**.
- Return or reject without remarks → the form asks for remarks.
- **Open PDF** on a contract page streams the document through the API.
- Rahul (Procurement) sees a different set of contracts; Kavya's renewals are not visible to him.

## Structure

```
src/
  api.ts               fetch client: adds the bearer token, turns error bodies into ApiError
  auth.tsx             sign-in state (in memory), role → home page
  types.ts             response shapes from the API
  format.ts            dates, money, status words
  components/          Layout, Runway (deadline chart), RenewalForm, StatusTrack, DecisionPanel, common helpers
  pages/               Login, Due, Contract, NewRenewal, Renewal (detail + edit + decide), Renewals, Reviews
  styles.css           design tokens and all styling
```

The UI hides screens and buttons a role can't use, but it never decides permissions: the API checks every call.
