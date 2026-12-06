# BimaRakshak AI — Unified Crop Insurance, Micro-Insurance & AI Claims Intelligence Platform

BimaRakshak AI is a multi-tenant, role-based agricultural insurance ecosystem connecting **Farmers**, **Insurance Companies (Officers, Admins, Field Investigators)**, and **Platform Administrators** across a clean REST-separated architecture.

---

## Architecture Overview

```
┌───────────────────────────────────────────────────────────────────────────┐
│  React + Vite + Tailwind Frontend (Port 5173)                             │
│  ├── Farmer Portal (Mobile-first wizards, Compare, Calculator, Chatbot)   │
│  ├── Insurer Portal (KPIs, Claims Workbench, Fraud Explainability, Plans) │
│  └── Platform Admin Portal (Insurers, Users/RBAC, Integrations, Audit)    │
└─────────────────────────────────┬─────────────────────────────────────────┘
                                  │ HTTPS / REST JSON + JWT Bearer
                                  ▼
┌───────────────────────────────────────────────────────────────────────────┐
│  FastAPI Backend (Port 8000, /api/v1 & /docs)                             │
│  ├── Auth & RBAC (JWT Access/Refresh, Role Guards, Tenant Context)        │
│  ├── Multimodal Damage AI (Pillow Green-Pixel/ExG + NDVI + Weather)       │
│  ├── Fraud ML Engine (XGBoost + Isolation Forest + SHA-256 + EXIF)        │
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
├── database/       # SQL migrations (001_initial_schema.sql, 002_rls_and_storage.sql, 003_seed_data.sql)
└── README.md
```

---

## Quick Start

### 1. Database (Supabase)
Migrations `001_initial_schema.sql`, `002_rls_and_storage.sql`, and seed data `003_seed_data.sql` have been applied to Supabase project `sruoglxuzteeeslukmqz`.
To connect the local FastAPI backend to Supabase PostgreSQL, copy `backend/.env.example` to `backend/.env` and set your Supabase `DATABASE_URL` password (from **Supabase Dashboard → Project Settings → Database**).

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
| `SUPABASE_URL` | Supabase project API URL (`https://sruoglxuzteeeslukmqz.supabase.co`) |
| `SUPABASE_KEY` | Supabase publishable/anon key |
| `SUPABASE_SERVICE_ROLE_KEY` | Optional service role key for direct Supabase Storage uploads (falls back to `backend/uploads/` if omitted) |
| `DATABASE_URL` | `postgresql+asyncpg://postgres:<DB_PASSWORD>@db.sruoglxuzteeeslukmqz.supabase.co:5432/postgres` |
| `JWT_SECRET` | Random secret key for signing JWT access & refresh tokens |
| `FRONTEND_ORIGIN` | Allowed CORS origin (`http://localhost:5173`) |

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

> **Note:** Registration OTP is mocked for demo convenience (`123456`).

---

## Key Capabilities & Assumptions

1. **Human-in-the-Loop Governance:** AI never auto-approves or auto-rejects claims. `POST /api/v1/claims` runs multimodal damage estimation and XGBoost + Isolation Forest fraud scoring as advisory intelligence; only `INSURER_OFFICER` / `INSURER_ADMIN` roles can approve, reject, or settle payouts.
2. **Micro-Insurance & Partial Crop Damage:** Supports small plots from `0.25` acres with proportional payout formula: `max(0, min(sum_insured, sum_insured * (damage_pct/100) * policy_factor - sum_insured * (deductible_pct/100)))` when `damage_pct >= min_damage_threshold_pct`.
3. **Pluggable Providers:** Computer-vision damage estimation (`GreenPixelVegetationEstimator`), Sentinel-2 NDVI (`MockSentinelNDVIProvider`), and Open-Meteo weather telemetry (`fetch_weather_snapshot` with deterministic fallback) sit behind clean interfaces for drop-in production upgrades.
4. **PostgreSQL Row-Level Security:** Every request binds `SET LOCAL ROLE authenticated` and `app.current_user_id` / `app.current_role` / `app.current_insurer_id` inside the transaction so tenant isolation is enforced at both the API and PostgreSQL layers.
