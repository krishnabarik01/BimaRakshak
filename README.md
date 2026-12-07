# BimaRakshak AI — Unified Crop Insurance, Micro-Insurance & AI Claims Intelligence Platform

BimaRakshak AI is a multi-tenant, role-based agricultural insurance ecosystem connecting **Farmers**, **Insurance Companies (Officers, Admins, Field Investigators)**, and **Platform Administrators** across a clean REST-separated architecture.

---

## Architecture Overview

```
┌───────────────────────────────────────────────────────────────────────────┐
│  React + Vite + Tailwind + PWA Frontend (Port 5173)                       │
│  ├── Farmer Portal (ClaimSaathi AI, MicroShield AI, CropLoss Estimator)   │
│  ├── Insurer Portal (InsurerShield AI, Fairness Monitor, Attack Sim)      │
│  └── Platform Admin Portal (Insurers, RBAC, Integrations, Audit Chain)    │
└─────────────────────────────────┬─────────────────────────────────────────┘
                                  │ HTTPS / REST JSON + JWT Bearer
                                  ▼
┌───────────────────────────────────────────────────────────────────────────┐
│  FastAPI Backend (Port 8000, /api/v1 & /docs)                             │
│  ├── Auth & RBAC (Required JWT_SECRET, Role Guards, Tenant Context)       │
│  ├── CropLoss Intelligence (CV Green-Pixel/ExG, Open-Meteo Archive, NDVI) │
│  ├── InsurerShield ML (Calibrated XGBoost + SHAP + IsoForest + pHash/EXIF)│
│  ├── ClaimSaathi LLM Assistant + Scam Check + Tamper-Evident Audit Chain  │
│  └── Pure-Python PDF Report & Receipt Generator                           │
└─────────────────────────────────┬─────────────────────────────────────────┘
                                  │ asyncpg / SQLAlchemy + RLS Context
                                  ▼
┌───────────────────────────────────────────────────────────────────────────┐
│  Supabase PostgreSQL + Storage (Project: bimarakshak-ai)                  │
│  ├── 13 RLS-protected tables (insurer_id tenant isolation)                │
│  └── Storage Buckets: claim-evidence, farm-documents                      │
└───────────────────────────────────────────────────────────────────────────┘
```

---

## Project Structure

```
bimarakshak-ai/
├── backend/        # Independent Python FastAPI service (own venv, requirements.txt, .env)
├── frontend/       # Independent React + Vite + Tailwind app (own package.json, .env)
├── database/       # SQL migrations (001..003, 004_evidence_fraud_audit.sql, 005_sum_insured_ledger.sql, 006_audit_chain_helper.sql)
└── README.md
```

---

## Quick Start

### 1. Database (Supabase)
Apply migrations in order in **Supabase SQL Editor** (or via `psql` / `asyncpg`):
1. `database/001_initial_schema.sql` — core 13-table schema
2. `database/002_rls_and_storage.sql` — multi-tenant RLS & storage buckets
3. `database/003_seed_data.sql` — demo insurers, staff, farmers, policies, claims
4. `database/004_evidence_fraud_audit.sql` — `claim_evidence.phash`, `farms.survey_number` & `landowner_ref`, `policies.claim_window_days`, `audit_logs.prev_hash`/`hash`, and `SECURITY DEFINER` cross-tenant check RPCs (`check_evidence_duplicate`, `check_plot_and_identity_overlap`)
5. `database/005_sum_insured_ledger.sql` — `policies.deductible_scope`, `farmer_policies.total_approved`/`total_paid`, `EXHAUSTED` status & backfill
6. `database/006_audit_chain_helper.sql` — `get_latest_audit_hash()` helper for tamper-evident audit chaining

To connect the local FastAPI backend to Supabase PostgreSQL, copy `backend/.env.example` to `backend/.env` and populate your secrets (from **Supabase Dashboard → Project Settings → Database**).

### 2. Backend Setup (Port 8000)

```powershell
cd bimarakshak-ai/backend
.\venv\Scripts\activate
# Configure backend/.env (DATABASE_URL, SUPABASE_URL, SUPABASE_KEY, JWT_SECRET)
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

- OpenAPI Swagger Docs: `http://localhost:8000/docs`
- Train/re-train Fraud ML models:
  ```powershell
  .\venv\Scripts\python.exe -m scripts.generate_synthetic_data
  .\venv\Scripts\python.exe -m scripts.train_models
  ```
- Run backend test suite:
  ```powershell
  .\venv\Scripts\python.exe -m pytest -v
  ```

### 3. Frontend Setup (Port 5173)

```powershell
cd bimarakshak-ai/frontend
npm install
npm run dev
```

Open `http://localhost:5173`.

---

## Environment Variables

### `backend/.env` (see `backend/.env.example`)
| Variable | Description |
|---|---|
| `SUPABASE_URL` | Supabase project API URL (`https://your-project-ref.supabase.co`) |
| `SUPABASE_KEY` | Supabase publishable/anon key |
| `SUPABASE_SERVICE_ROLE_KEY` | Optional service role key for direct Supabase Storage uploads (falls back to `backend/uploads/` if omitted) |
| `DATABASE_URL` | `postgresql+asyncpg://postgres:<DB_PASSWORD>@db.your-project-ref.supabase.co:5432/postgres` |
| `JWT_SECRET` | **Required** signing secret (`>= 16` chars in `APP_ENV=production`; server fails fast on startup if missing) |
| `FRONTEND_ORIGIN` | Allowed CORS origin (`http://localhost:5173`) |
| `OPEN_METEO_BASE_URL` | Open-Meteo Forecast API (`https://api.open-meteo.com/v1/forecast`) |
| `OPEN_METEO_ARCHIVE_URL` | Open-Meteo Archive API (`https://archive-api.open-meteo.com/v1/archive`) |
| `NDVI_PROVIDER` | `simulated` (demo, excluded from damage calc) or `planetary` (Microsoft Planetary Computer Sentinel-2 STAC) |
| `MICROSHIELD_FASTTRACK_LIMIT` | INR limit for MicroShield AI fast-track badge (`15000.0`) |
| `LLM_PROVIDER` / `LLM_MODEL` / `LLM_API_KEY` | Optional ClaimSaathi AI LLM config (`openai` / `anthropic` / `gemini`; falls back to multilingual FAQ when empty) |

### `frontend/.env` (see `frontend/.env.example`)
| Variable | Description |
|---|---|
| `VITE_API_BASE_URL` | Backend REST base URL (`http://localhost:8000/api/v1`) |

---

## Demo Accounts

All demo logins are also available as 1-click autofill buttons on `/login`:

| Role | Identifier | Password | Portal |
|---|---|---|---|
| **Farmer** (Ramesh Chandra Das, Cuttack) | `9876543210` | `Farmer@123` | `/farmer` |
| **Farmer** (Sita Devi Mohanty, Puri) | `9876543211` | `Farmer@123` | `/farmer` |
| **Insurer Officer** (AgriSure) | `officer@agrisure.in` | `Demo@123` | `/insurer` |
| **Insurer Admin** (AgriSure) | `admin@agrisure.in` | `Demo@123` | `/insurer` |
| **Field Investigator** (KisanShield) | `investigator@kisanshield.in` | `Demo@123` | `/insurer` |
| **Insurer Officer** (BharatCrop) | `officer@bharatcrop.in` | `Demo@123` | `/insurer` |
| **Platform Admin** | `admin@bimarakshak.in` | `Admin@123` | `/admin` |

> **Note:** Registration mock OTP (`123456`) and the Insurer Fraud Attack Simulator are enabled only when `APP_ENV != production`.

---

## Demo Walkthrough Highlights
1. **ClaimSaathi AI (Farmer `/farmer/claims`):** Capture live camera photo + GPS (or gallery fallback), record damage via Web Speech voice input (`en-IN`/`hi-IN`/`or-IN`), save drafts offline into IndexedDB (`Queued`) with auto-sync on reconnect, and check suspicious SMS messages in **ClaimSaathi AI → Scam Check**.
2. **CropLoss Intelligence & MicroShield AI (`/farmer/calculator`, `/farmer/my-policies`):** Simulate **indicative payout ranges** (advisory only), track stacked Sum Insured Ledger progress bars, and see `Fast-track eligible` + SLA countdowns for small plots (`<= 2 ac`, `LOW` risk).
3. **InsurerShield AI (`/insurer/claims`, `/insurer/simulator`, `/insurer`):** Inspect separated **Hard Rule Flags** and **Per-Claim SHAP Model Contributions**, review **Algorithmic Fairness** disparities by district/crop/farm size, or run the 7-scenario **Attack Simulator** (dry-run) as `admin@agrisure.in`.
4. **Tamper-Evident Audit Chain (`/admin`):** Log in as `admin@bimarakshak.in` and click **Verify Audit Chain** to validate the SHA-256 `prev_hash -> hash` ledger.

---

## Key Capabilities & Assumptions

1. **Human-in-the-Loop Governance:** AI never auto-approves or auto-rejects claims. `POST /api/v1/claims` runs multimodal damage estimation and XGBoost + Isolation Forest fraud scoring as advisory intelligence; only `INSURER_OFFICER` / `INSURER_ADMIN` roles can approve, reject, or settle payouts.
2. **Micro-Insurance & Partial Crop Damage:** Supports small plots from `0.25` acres with proportional payout formula: `max(0, min(remaining_sum_insured, base_cover * (damage_pct/100) * policy_factor - deductible_amount))` when `damage_pct >= min_damage_threshold_pct`.
3. **Per-Policy Sum Insured Ledger & Lifecycle Assumptions:**
   - `remaining_sum_insured = sum_insured - SUM(approved_payout)` across claims on that `farmer_policy` with `status IN ('APPROVED', 'PAID')`.
   - Each claim represents incremental crop damage from **that event only**. Both `FarmerPolicyOut` (`GET /farmers/policies/{id}/ledger`) and `ClaimOut` expose `damage_compensated_pct` (`approved_total / sum_insured * 100`) so officers can spot double-counting.
   - `submit_claim` computes `claimed_amount`, AI indicative payout ranges, and fraud `claim_amount_ratio` against `remaining_sum_insured`, and rejects claims (`400`) when `remaining <= 0`, `status IN ('EXHAUSTED', 'EXPIRED', 'CANCELLED')`, or `incident_date` falls outside `[start_date, end_date]`.
   - **Deductible Scope (`PER_POLICY` vs `PER_CLAIM`):** Defaults to `PER_POLICY`, meaning the deductible applies only to the first compensated claim (`APPROVED`/`PAID`); subsequent claims within the same policy waive the deductible unless configured as `PER_CLAIM`.
   - **Concurrency & Expiry:** Officer approvals (`POST /claims/{id}/decision`) and settlements (`POST /claims/{id}/settle`) lock the `farmer_policies` row via `SELECT ... FOR UPDATE`, validate/reject payouts exceeding `remaining`, log `remaining_before`/`remaining_after` in `audit_logs`, and mark `status = 'EXHAUSTED'` when `remaining` reaches `0` after settlement (or `EXPIRED` on read after `end_date`). A new season requires enrolling in a new policy.
4. **Pluggable Verification & Honest Telemetry:** Computer-vision damage estimation (`GreenPixelVegetationEstimator`), Open-Meteo Archive/Forecast weather telemetry (returning `unavailable` / neutral when unreachable — never fabricated), and Sentinel-2 NDVI (`SIMULATED (demo)` excluded from damage calc unless `NDVI_PROVIDER=planetary`).
5. **PostgreSQL Row-Level Security:** Every request binds `SET LOCAL ROLE authenticated` and `app.current_user_id` / `app.current_role` / `app.current_insurer_id` inside the transaction so tenant isolation is enforced at both the API and PostgreSQL layers.
