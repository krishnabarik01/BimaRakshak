# BimaRakshak AI — User & Demo Guide

## 1. What BimaRakshak AI Is & Who Uses It

BimaRakshak AI is a multi-insurer crop insurance, micro-insurance, and AI-assisted claims platform. Farmers register plots, compare plans across insurers, simulate partial crop damage payouts, and submit photo-verified claims. Insurers triage claims using AI damage estimates, weather/NDVI signals, fraud explanations, and a per-policy Sum Insured Ledger, while authorized officers hold sole approval authority.

| Role (Code) | Portal Route | Who They Are & Primary Capabilities |
|---|---|---|
| `FARMER` | `/farmer` | Registers farms with GPS & land records, compares/buys policies, checks Sum Insured Ledger, simulates payouts, files claims, downloads receipts, raises grievances, uses Sahayak AI. |
| `INSURER_OFFICER` | `/insurer` | Views insurer KPIs, inspects claims, assigns investigators, approves/rejects/requests info on claims, settles DBT payouts, exports CSV/PDF, creates/archives policies. |
| `INSURER_ADMIN` | `/insurer` | Has all `INSURER_OFFICER` capabilities inside their insurer tenant, plus API access to tenant-scoped audit logs (`GET /api/v1/admin/audit-logs`). |
| `INVESTIGATOR` | `/insurer` | Views claims assigned to them (`assigned_investigator_id`) in **Claims Queue** and submits field verification notes via **Save Investigation Notes**. |
| `PLATFORM_ADMIN` | `/admin` | Monitors cross-tenant KPIs and latest audit logs, onboards/suspends insurance companies, provisions/suspends staff accounts, toggles integration settings. |

---

## 2. Setup in 10 Minutes

### Prerequisites
- Python **3.11+**, Node.js **18+**, and a **Supabase** PostgreSQL project (with `claim-evidence` and `farm-documents` storage buckets).

### Environment Variables (Names Only)
- **`backend/.env`** (copy from `backend/.env.example`):
  `APP_NAME`, `APP_ENV`, `API_V1_PREFIX`, `SUPABASE_URL`, `SUPABASE_KEY`, `SUPABASE_SERVICE_ROLE_KEY`, `DATABASE_URL`, `JWT_SECRET`, `JWT_ALGORITHM`, `ACCESS_TOKEN_EXPIRE_MINUTES`, `REFRESH_TOKEN_EXPIRE_DAYS`, `FRONTEND_ORIGIN`, `OPEN_METEO_BASE_URL`, `LLM_API_KEY`
- **`frontend/.env`** (copy from `frontend/.env.example`):
  `VITE_API_BASE_URL` (default: `http://localhost:8000/api/v1`)

### Database Migrations & ML Models
1. In your Supabase SQL Editor (or via `psql`/`asyncpg`), run the SQL files in order:
   1. `database/001_initial_schema.sql`
   2. `database/002_rls_and_storage.sql`
   3. `database/003_seed_data.sql`
   4. `database/005_sum_insured_ledger.sql`
   *You should now see 13 RLS-enabled tables, demo insurers/users/policies/claims, and ledger columns (`total_approved`, `total_paid`, `deductible_scope`).*
2. *(Optional if re-generating fraud ML artifacts in `backend/app/ml/artifacts/`)* Run from `backend/`:
   ```powershell
   .\venv\Scripts\python.exe -m scripts.generate_synthetic_data
   .\venv\Scripts\python.exe -m scripts.train_models
   ```

### Start Backend (Port `8000`) & Frontend (Port `5173`)
1. Open Terminal 1 in `bimarakshak-ai/backend` and start FastAPI:
   ```powershell
   .\venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
   ```
   *You should now see `Application startup complete.` Visit http://localhost:8000/health and http://localhost:8000/docs.*
2. Open Terminal 2 in `bimarakshak-ai/frontend` and start Vite:
   ```powershell
   npm install
   npm run dev
   ```
   *You should now see Vite listening on http://localhost:5173/.*

### Log In with Demo Accounts
1. Open http://localhost:5173/login.
2. Under **Quick Demo Accounts (Click to autofill)**, click any account button (or type credentials from the table below) and click **Sign In**.

| Role | Identifier | Password | Redirects To |
|---|---|---|---|
| `FARMER` (Ramesh, Cuttack) | `9876543210` | `Farmer@123` | `/farmer` |
| `FARMER` (Sita, Puri) | `9876543211` | `Farmer@123` | `/farmer` |
| `INSURER_OFFICER` (AgriSure) | `officer@agrisure.in` | `Demo@123` | `/insurer` |
| `INSURER_ADMIN` (AgriSure) | `admin@agrisure.in` | `Demo@123` | `/insurer` |
| `INVESTIGATOR` (KisanShield) | `investigator@kisanshield.in` | `Demo@123` | `/insurer` |
| `INSURER_OFFICER` (BharatCrop) | `officer@bharatcrop.in` | `Demo@123` | `/insurer` |
| `PLATFORM_ADMIN` | `admin@bimarakshak.in` | `Admin@123` | `/admin` |

### Reset Demo Data
- `backend/scripts/seed_db.py` generates `database/003_seed_data.sql` using `ON CONFLICT DO NOTHING` and does **not** clear modified rows.
- To reset cleanly, truncate/drop and re-run `001_initial_schema.sql` → `002_rls_and_storage.sql` → `003_seed_data.sql` → `005_sum_insured_ledger.sql` in Supabase.

---

## 3. Claim Lifecycle Diagram

```
  [FARMER] files 3-step claim wizard
      │
      ▼
  SUBMITTED ──────────────────────────────────────────────────┐
      │                                                       │
      ├──► [OFFICER / ADMIN] Assign Investigator              │
      │         │                                             │
      │         ▼                                             │
      │    INVESTIGATION ◄── [INVESTIGATOR] Save Notes        │
      │         │                                             │
      │         ▼                                             │
      ├──► UNDER_REVIEW / INFO_REQUESTED                      │
      │         │                                             │
      │         ├──► [OFFICER / ADMIN] Reject ──► REJECTED    │
      │         │                                             │
      │         └──► [OFFICER / ADMIN] Approve                │
      │                   (payout <= remaining_sum_insured)   │
      │                   │                                   │
      │                   ▼                                   │
      └──────────────► APPROVED                               │
                          │                                   │
                          ▼ [OFFICER / ADMIN] Mark Settled    │
                        PAID  (if remaining == 0 -> policy    │
                               becomes EXHAUSTED)             │
```
*(All 7 statuses allowed by DB schema: `SUBMITTED`, `UNDER_REVIEW`, `INFO_REQUESTED`, `INVESTIGATION`, `APPROVED`, `REJECTED`, `PAID`.)*

---

## 4. Farmer Guide (Step by Step)

### 4.1 Register / Login & Language Switch
1. Open http://localhost:5173/login.
   *You should now see the **Sign in to BimaRakshak AI** screen.*
2. Click the language toggle in the top header (**`EN`**, **`हिं`**, **`ଓଡ଼ି`**) anytime before or after login.
   *You should now see navigation and key headings switch between English, Hindi, and Odia.*
3. To register a new farmer, click **New Farmer? Register with OTP**.
   *You should now see the **Farmer Registration** form.*
4. Fill **Full Name \***, **Mobile Number \***, click **Send OTP**, keep **`123456`** in **OTP (Demo: 123456) \***, enter **Password \***, choose **Language**, optionally add Village/District/State/Aadhaar/Bank details, and click **Complete Farmer Registration**.
   *You should now see your **FARMER PORTAL** dashboard (`/farmer`).*

### 4.2 Add a Farm with GPS Pin
1. In the left sidebar, click **My Farms** (`/farmer/farms`).
   *You should now see **My Registered Farms**.*
2. Click **Register New Farm**.
   *You should now see Step 1 (**Plot & Crop**) of the 3-step wizard.*
3. Fill **Plot Name \***, **Survey / Khasra No \***, **Land Area (Acres) \***, **Crop \***, **Season \***, and click **Continue**.
   *You should now see Step 2 (**Location & GPS Pin**).*
4. Click **Auto-Detect Current GPS** (or click a preset button like **Pin: Cuttack, Odisha** / **Pin: Pune, Maharashtra** / **Pin: Ludhiana, Punjab**), verify Village/District/State/Latitude/Longitude, and click **Continue**.
   *You should now see Step 3 (**Land Record Upload**).*
5. Optionally click the upload box to attach a PDF/image, then click **Submit Farm Plot**.
   *You should now see the new farm card marked **Verified**.*

### 4.3 Compare & Enroll in a Policy
1. Click **Browse & Compare Plans** (`/farmer/policies`).
   *You should now see filter tabs (**All Plans**, **Micro-Insurance (0.25+ ac)**, **Comprehensive**), season/search filters, and **Side-by-Side Comparison**.*
2. Click **Compare** on up to 3 plan cards to inspect **Premium / Acre**, **Sum Insured / Acre**, **Claim Ratio & Rating**, **Partial Damage Cover**, and **Exclusions** side by side.
   *You should now see the comparison table update live.*
3. Click **Buy / Enroll** on a plan card.
   *You should now see the **Enroll in ...** drawer with your calculated **Total Sum Insured** and **Payable Premium**.*
4. Select **Select Registered Farm**, enter **Area to Insure (Acres)**, choose **Payment Method** (`UPI / BHIM`, `Bank Transfer`, `CSC / Kisan Wallet`), and click **Confirm & Activate Policy**.
   *You should now see a confirmation toast with your new `BRP-...` policy number.*

### 4.4 Check the Policy Card & Sum Insured Ledger
1. Click **My Policies** (`/farmer/my-policies`).
   *You should now see every enrolled policy card across all insurers.*
2. Check the **Sum Insured Ledger** box on a policy card.
   *You should now see a stacked bar (**Paid** | **Approved Unpaid** | **Remaining**), `% used`, **Total Cover**, **Valid till**, status badge (`ACTIVE`, `EXHAUSTED`, or `EXPIRED`), and the message `"Remaining balance stays available for new damage until <end_date>."`*

### 4.5 File a Claim in the 3-Step Wizard
1. Click **Claims & Tracking** (`/farmer/claims`), then click **Submit New Claim**.
   *You should now see Step 1 (**Select Policy**).*
2. Click an `ACTIVE` policy card (note: `EXHAUSTED` or `EXPIRED` cards are disabled with the reason) and click **Continue**.
   *You should now see Step 2 (**Damage Details**).*
3. Choose **Damage Cause \*** (`FLOOD`, `DROUGHT`, `HAILSTORM`, `CYCLONE`, `PEST`, `DISEASE`, `UNSEASONAL_RAIN`, `FIRE`), **Incident Date \*** (must fall inside the policy start/end dates), slide **Estimated Crop Damage %**, type **Description \***, and click **Continue**.
   *You should now see Step 3 (**Photos & GPS**).*
4. Click **Capture My Field GPS** (or verify coordinates), click **Upload Crop Damage Photos / Documents** to attach JPEG/PNG/PDF files, and click **Submit Claim**.
   *You should now see your new `CLM-...` claim card in `SUBMITTED` status.*

### 4.6 Track Claim Status
1. Scroll down on **Claims & Tracking** (`/farmer/claims`).
   *You should now see each claim's 5-bar progress timeline (`SUBMITTED` → `UNDER REVIEW` → `INVESTIGATION` → `APPROVED`/`REJECTED` → `PAID`) and recent history notes.*
2. For settled (`PAID`) claims, look under **Approved Payout**.
   *You should now see `"Paid ₹X. Remaining cover ₹Y."` and a **Report** button to download `<claim_number>-damage-report.pdf`.*

### 4.7 Damage Calculator & AI Estimator
1. Click **Damage AI & Payout** (`/farmer/calculator`).
   *You should now see **Live Partial Damage Payout Simulator** (left) and **AI Multimodal Damage Assessment** (right).*
2. Drag the **Assessed Crop Damage %** slider (or edit **Sum Insured**, **Min Threshold**, **Deductible**, **Policy Factor**).
   *You should now see **Estimated Compensation** and **Eligible / Below Threshold** update instantly.*
3. On the right panel, select **Crop Type** and **Peril / Cause**, optionally pick field photos, and click **Run AI Damage Assessment** (or **PDF**).
   *You should now see **Image CV**, **NDVI Score**, **Weather** breakdown cards and the slider sync to `estimated_damage_pct`.*

### 4.8 Notifications, Payment Receipts & Grievances
1. Open **Dashboard** (`/farmer`) and view the right-hand **Weather & Scam Safety Alerts** panel.
   *You should now see live Open-Meteo (or fallback) weather metrics plus your latest notifications.*
2. Open **Payments & Receipts** (`/farmer/payments`) and click **PDF** on any `PREMIUM` or `PAYOUT` row.
   *You should now see `receipt-<transaction_ref>.pdf` download.*
3. Open **Grievances** (`/farmer/complaints`), click **Raise Grievance**, select **Category** (including `Report Scam / Fake Agent`), **Insurer**, enter **Subject \*** and **Details \***, and click **Submit Ticket**.
   *You should now see a new `GRV-...` ticket in `OPEN` status.*

### 4.9 Use the Sahayak AI Chatbot
1. Click the floating **Sahayak AI** button at bottom-right from any farmer page.
   *You should now see the **BimaRakshak Sahayak** chat drawer in your active language (`EN` / `हिंदी` / `ଓଡ଼ିଆ`).*
2. Click a suggested chip or type a question (for example `"How does partial damage payout work?"`) and press send.
   *You should now see an instant FAQ reply plus your live enrolled policy and claim counts appended.*

---

## 5. Insurer Officer (& Insurer Admin) Guide

Log in as `officer@agrisure.in` / `Demo@123` (or `admin@agrisure.in` / `Demo@123`) to open `/insurer`. All queries are tenant-isolated to your insurer.

### 5.1 Dashboard KPIs
1. Open **Dashboard** (`/insurer`).
   *You should now see 4 KPI cards (**Active Policies**, **Open Claims Queue**, **High/Critical Fraud Alerts**, **Total Payouts & Loss Ratio**) and 3 Recharts graphs (**Claims by Lifecycle Status**, **AI Fraud Risk Distribution**, **Claims by Peril / Damage Cause**).*

### 5.2 Claims Queue, Filters, AI Recommendation, Ledger & Evidence
1. Click **Claims Queue** (`/insurer/claims`).
   *You should now see status filter (**All Statuses**), risk filter (**All Fraud Risks**), search box, and **CSV** / **PDF** export buttons.*
2. Click **Inspect** on any claim row.
   *You should now see the **Claim ... — Intelligence Review** drawer with:*
   - *Governance banner confirming AI is advisory only.*
   - **Summary Strip**: Farmer & Crop, **Claimed vs Assessed (This Event)** + **Damage already compensated: X%**, **AI Advisory Payout** + Remaining, **Fraud Score & Status**.
   - **Policy Sum Insured Ledger** card: **Sum Insured**, **Already Paid**, **Remaining Cover**, **Damage Already Compensated %**, and **Valid till**.
   - **XGBoost + Isolation Forest Risk Explainability** bar chart and triggered plain-English reasons.
   - **Uploaded Field Evidence** (photo preview, `DUPLICATE HASH` badge if matched, `SHA256` hash) and **Weather & Telemetry Snapshot**.

### 5.3 Assign Investigator
1. Inside the **Inspect** drawer, scroll to **Field Investigation Workflow**.
2. Select an investigator from the dropdown, optionally type notes in the box, and click **Assign Investigator**.
   *You should now see the claim status change to `INVESTIGATION`.*

### 5.4 Approve / Reject / Request More Info / Settle Payout
1. Scroll to **Authorized Officer Decision & Settlement**.
2. Enter **Approved Payout (INR)** (must be `> 0` and `<= Remaining Cover`; entering more shows a red warning and disables **Approve Claim**) and enter **Officer Decision Reason \*** (min 5 characters).
3. Click **Approve Claim**, **Request More Info**, or **Reject Claim**.
   *You should now see the claim update to `APPROVED`, `INFO_REQUESTED`, or `REJECTED`, and an audit log entry recorded with `remaining_before` and `remaining_after`.*
4. For an `APPROVED` claim, click **Mark Payout Settled (DBT)**.
   *You should now see status `PAID` with a `DBT-...` reference; if remaining cover reaches `₹0`, the farmer's policy status becomes `EXHAUSTED`.*

### 5.5 Export CSV / PDF, Fraud Alerts, Policy Products & Farmers Directory
1. On **Claims Queue**, click **CSV** (or **PDF**) at top-right to download `claims-register.csv` (`claims-register.pdf`).
2. Click **Fraud Alerts** (`/insurer/fraud`) to view claims with `fraud_score >= 45` ranked highest-first, then click **Review in Queue**.
3. Click **Policy Products** (`/insurer/policies`), click **New Policy Product**, configure thresholds and **Deductible Scope** (`PER_POLICY` vs `PER_CLAIM`), click **Publish Product**, or click **Archive**/**Publish** on existing cards.
4. Click **Farmers Directory** (`/insurer/farmers`) to search insured farmers and view their plots and Khasra numbers.

---

## 6. Investigator Guide

Log in as `investigator@kisanshield.in` / `Demo@123` (redirects to `/insurer`).

1. Open **Claims Queue** (`/insurer/claims`).
   *You should now see only claims where `assigned_investigator_id` matches your user ID (backend `GET /api/v1/claims` enforces this filter for `INVESTIGATOR`).*
2. Click **Inspect** on an assigned claim.
   *You should now see evidence photos, SHA-256 hashes, weather/NDVI telemetry, fraud reasons, and **Field Investigation Workflow** (Officer Decision and Assign controls are hidden for `INVESTIGATOR`).*
3. Enter your field findings in the **Field verification notes...** textarea (min 5 characters) and click **Save Investigation Notes**.
   *You should now see `"Investigation notes saved."` and the updated notes persisted on the claim.*

---

## 7. Platform Admin Guide

Log in as `admin@bimarakshak.in` / `Admin@123` (redirects to `/admin`).

1. **Dashboard & Audit Logs** (`/admin`): View **Insurance Companies**, **Registered Users**, **Total Claims Volume**, **Audit Events Logged**, and the **Recent Platform Audit Logs** table (latest 20 events).
2. **Insurance Companies** (`/admin/insurers`): Click **Onboard Insurer**, enter **Company Name**, **Code**, **IRDAI Registration No**, **Contact Email**, **Headquarters**, and click **Save & Activate**; use **Suspend Insurer** / **Activate Insurer** on cards.
3. **Users & Roles** (`/admin/users`): Click **Create Staff Account**, enter **Full Name**, **Work Email**, **Password**, choose role (`INSURER_ADMIN`, `INSURER_OFFICER`, `INVESTIGATOR`, `PLATFORM_ADMIN`) and tenant insurer, and click **Create Account**; use **Suspend** / **Activate** in the table.
4. **Integrations** (`/admin/integrations`): View JSON configs and toggle **Enabled** / **Disabled** for Weather, Satellite, Payment, AI/LLM, and SMS OTP integration records.

---

## 8. Policy Balance (Sum Insured Ledger) Rules

The Sum Insured Ledger feature is implemented in `database/005_sum_insured_ledger.sql`, `backend/app/services/ledger.py`, `claims.py`, `farmers.py`, and the farmer/insurer UIs.

- **Remaining Balance Formula:** `remaining_sum_insured = sum_insured - SUM(approved_payout)` across all `APPROVED` and `PAID` claims on that `farmer_policy_id`.
- **Incremental Damage %:** Each claim measures damage from that specific event only. `damage_compensated_pct` shows cumulative `%` already used so officers can detect double-counting.
- **Deductible Scope (`PER_POLICY` vs `PER_CLAIM`):** Default `PER_POLICY` applies the deductible only once (on the first compensated claim) and waives it on subsequent claims on that policy.
- **Guards & Locks:** Claims on `EXHAUSTED`, `EXPIRED`, or `CANCELLED` policies, or with `incident_date` outside `[start_date, end_date]`, return HTTP `400`. Officer approvals and settlements lock the policy row with `SELECT ... FOR UPDATE`, reject payouts above `remaining_sum_insured` (`400`), and mark the policy `EXHAUSTED` when settled remaining balance hits `₹0` (or `EXPIRED` on read after `end_date`).

**Worked Example (₹1,00,000 Policy, `0%` deductible):**
1. Claim 1 (20% flood loss) settled for **₹20,000** → **Remaining cover: ₹80,000 (80%)**, status stays `ACTIVE` until `end_date`.
2. Claim 2 (30% storm loss on original cover) settled for **₹30,000** → **Remaining cover: ₹50,000 (50%)**, `Damage already compensated: 50.0%`.
3. Claim 3 (80% hail loss) has `claimed_amount` and AI recommendation capped at **₹50,000**; approving **₹55,000** is blocked (`400`), while settling **₹50,000** transitions policy status to **`EXHAUSTED`**.

---

## 9. Offline & Language Features (What Actually Works Today)

- **Languages (`EN`, `हिं`, `ଓଡ଼ି`):** Implemented via `i18next` (`en.json`, `hi.json`, `or.json`). Works for sidebar navigation, login page, some Farmer Dashboard headings/cards, and **Sahayak AI** chatbot replies (`en`, `hi`, `or` topic matching), persisting selection in `localStorage` (`br_lang`) and `users.preferred_language`.
- **Resilience / Fallbacks (Not True Offline Sync):**
  - JWT tokens and user summary are cached in `localStorage` (`br_access_token`, `br_refresh_token`, `br_user`); switching language offline still updates `br_lang` locally.
  - Uploaded files are always saved locally to `backend/uploads/<bucket>/` even if Supabase Storage is unconfigured/unreachable.
  - If Open-Meteo weather API is offline or times out (`3.5s`), backend computes deterministic agro-weather fallback telemetry.
  - *No PWA service worker or offline claim-submission queue exists yet.*

---

## 10. 5-Minute Judge Demo Script

### Part A — Happy Path: Farmer Claim → AI Triage → Officer Payout → Ledger & Audit Trail (3.5 min)
1. **Login as Farmer (`9876543210` / `Farmer@123`)**: Open **My Policies** (`/farmer/my-policies`), point out multi-insurer policies and the **Sum Insured Ledger** stacked bar + `"Remaining balance stays available..."` text.
2. **Submit Claim**: Click **Claims & Tracking** → **Submit New Claim** → pick an `ACTIVE` AgriSure policy (`Continue`) → pick `FLOOD`, today's date, `30%` damage, enter description (`Continue`) → click **Capture My Field GPS**, upload 1 field photo, click **Submit Claim**. *Talk point: Photo SHA-256 + EXIF, green-pixel CV index, mock NDVI, live Open-Meteo weather, and XGBoost+IsoForest fraud scoring run immediately, while AI remains advisory only.*
3. **Officer Review (`officer@agrisure.in` / `Demo@123`)**: Open **Claims Queue** → click **Inspect** on the top `SUBMITTED` claim. Show **Policy Sum Insured Ledger**, **XGBoost + Isolation Forest Risk Explainability** chart, weather snapshot, and evidence hash.
4. **Ledger Guardrail + Settlement**: Type an amount larger than **Remaining Cover** to show the red over-limit warning & disabled **Approve Claim** button. Reset to a valid amount `<= Remaining Cover`, enter a reason, click **Approve Claim**, then **Mark Payout Settled (DBT)**.
5. **Audit Trail (`admin@bimarakshak.in` / `Admin@123`)**: Open `/admin` and show `CLAIM_SUBMITTED`, `CLAIM_APPROVED` (`remaining_before` / `remaining_after`), and `CLAIM_SETTLED` in **Recent Platform Audit Logs**.

### Part B — Fraud Detection Demo (1.5 min)
1. **Trigger Fraud Flags as Farmer (`9876543210`)**:
   - **Option 1 (Far-away GPS):** Register a new farm using **Pin: Pune, Maharashtra** (`18.1516, 74.5768`), enroll in an AgriSure plan, then file a claim **without** updating the default Odisha GPS pin (`20.4792, 86.1108`) — over `1,200 km` away!
   - **Option 2 (Duplicate Photo):** Upload the exact same photo file from Part A on a second claim.
2. **Expected Flagged Result**: Open `/insurer/fraud` (**Fraud Alerts**) or **Inspect** in `/insurer/claims` as `officer@agrisure.in`. You should see a `HIGH`/`CRITICAL` risk badge, `DUPLICATE HASH` badge on the image (if duplicate photo), and explainability reasons like **`Duplicate Evidence Image Hash`** or **`GPS Distance From Registered Farm`** (`location_distance_km > 5 km`).

---

## 11. Troubleshooting Table

| Symptom | Cause in Code | Fix |
|---|---|---|
| `DATABASE_URL is not configured in backend/.env` (500) | `settings.DATABASE_URL` empty in `backend/app/db/session.py`. | Set valid Supabase PostgreSQL `DATABASE_URL` in `backend/.env` and restart Uvicorn. |
| `Invalid or expired access token` / instant redirect to `/login` | Expired JWT (`ACCESS_TOKEN_EXPIRE_MINUTES=60`), wrong `JWT_SECRET`, or invalid refresh token in `deps.py` / `api.js`. | Re-login at `/login`; ensure `JWT_SECRET` in `backend/.env` stays constant across restarts. |
| Browser CORS error calling port `8000` | `CORSMiddleware` allows only `[settings.FRONTEND_ORIGIN]` (`http://localhost:5173`). | Match `FRONTEND_ORIGIN` in `backend/.env` to exact browser origin (no trailing slash) and restart backend. |
| `Invalid phone/email or password.` (401) | Wrong credentials or seed SQL (`003_seed_data.sql`) not applied. | Use demo table credentials; verify `003_seed_data.sql` ran in Supabase. |
| Large photo/PDF upload hangs or fails | No app-level file size validation (`await f.read()` loads whole file into memory; Supabase bucket limits may reject oversized blobs). | Resize photos below ~5 MB; if Supabase upload fails without service role key, files fall back to `backend/uploads/`. |
| Weather shows `"agro-weather-fallback"` | Open-Meteo unreachable or `3.5s` `httpx` timeout hit in `weather.py`. | Normal deterministic fallback; verify outbound HTTPS access to `api.open-meteo.com` if live telemetry is required. |

---

## 12. Known Gaps & Limitations

- **Multilingual Coverage:** Only sidebar labels, `LoginPage`, part of `FarmerDashboard`, and `ChatbotDrawer` are translated across `en`/`hi`/`or`; inner forms, tables, and Insurer/Admin pages remain hardcoded in English.
- **Chatbot `LLM_API_KEY`:** Declared in `backend/app/core/config.py` and `.env.example`, but `backend/app/services/chatbot.py` uses deterministic keyword FAQ matching only (`LLM_API_KEY` is unused).
- **Grievance Resolution UI Missing:** Farmers can submit/view grievances (`/farmer/complaints`) and `PATCH /api/v1/complaints/{id}` exists in `complaints.py`, but Insurer/Admin portals have no UI screen to list or resolve grievances.
- **Notification Read Actions Unused in UI:** `PATCH /notifications/{id}/read` and `POST /notifications/read-all` exist on the backend, while `FarmerDashboard.jsx` only shows the top 4 notifications read-only.
- **No Farmer Profile Edit Page:** `GET`/`PATCH /api/v1/auth/me` exist, but the frontend only updates `preferred_language` via header `LanguageSwitcher` (no UI to edit village/bank/IFSC post-registration).
- **Upload Validation & PDF Evidence Preview:** Claim wizard `<input accept="image/*,.pdf">` accepts PDFs (not videos despite conceptual wording in README), enforces no file size limit, and `InsurerClaimsPage.jsx` renders every attachment inside an `<img>` tag (PDFs will not render as images).
- **Investigator UX:** `InsurerDashboard` and `FraudAlertsPage` aggregate tenant-wide metrics even when logged in as `INVESTIGATOR`, while `Claims Queue` scopes to assigned claims. Claim status history (`claim_status_history`) is shown on Farmer cards but omitted from the Insurer `Inspect` drawer.
- **Admin UI Limits:** `AdminOverviewPage` shows only the latest 20 audit logs with no filter/pagination; `AdminUsersPage` cannot change a user's `role` via UI even though `PATCH /admin/users/{id}` supports it; `AdminInsurersPage` form lacks a `contact_phone` input field.
- **Mocked External Integrations:** OTP (`123456`), Sentinel-2 NDVI (`MockSentinelNDVIProvider`), CV vegetation estimator (Green Pixel Ratio + ExG heuristic), and DBT/UPI payment rails are simulated for demo purposes.

---

## Unverified

- Runtime behavior of Supabase Storage direct upload when `SUPABASE_SERVICE_ROLE_KEY` is populated vs. local `backend/uploads/` fallback (not tested with a live non-empty service role key during this documentation pass).
- Interactive browser rendering of every Insurer/Admin/Investigator screen in Hindi (`hi`) and Odia (`or`) modes (verified from source `.jsx` and `i18n/*.json` files only).
