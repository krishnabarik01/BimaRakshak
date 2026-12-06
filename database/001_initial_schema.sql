-- BimaRakshak AI - Initial PostgreSQL Schema for Supabase
-- Extensions
create extension if not exists pgcrypto;

-- 1. Insurers (Multi-tenant anchor)
create table if not exists public.insurers (
  id uuid primary key default gen_random_uuid(),
  name text not null,
  code text not null unique,
  registration_no text not null unique,
  contact_email text not null,
  contact_phone text,
  headquarters text,
  claim_settlement_ratio numeric(5,2) not null default 92.50,
  rating numeric(3,2) not null default 4.50,
  logo_url text,
  status text not null default 'ACTIVE' check (status in ('ACTIVE', 'SUSPENDED', 'PENDING')),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

-- 2. Users (Farmers, Insurer Staff, Investigators, Platform Admins)
create table if not exists public.users (
  id uuid primary key default gen_random_uuid(),
  phone text unique,
  email text unique,
  full_name text not null,
  password_hash text not null,
  role text not null check (role in ('FARMER', 'INSURER_ADMIN', 'INSURER_OFFICER', 'INVESTIGATOR', 'PLATFORM_ADMIN')),
  insurer_id uuid references public.insurers(id) on delete set null,
  preferred_language text not null default 'en' check (preferred_language in ('en', 'hi', 'or')),
  village text,
  district text,
  state text,
  aadhaar_last4 text,
  bank_account_last4 text,
  ifsc_code text,
  is_active boolean not null default true,
  is_verified boolean not null default true,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index if not exists users_insurer_id_idx on public.users (insurer_id);
create index if not exists users_role_idx on public.users (role);

-- 3. Farms
create table if not exists public.farms (
  id uuid primary key default gen_random_uuid(),
  farmer_id uuid not null references public.users(id) on delete cascade,
  farm_name text not null,
  land_area_acres numeric(8,2) not null check (land_area_acres > 0),
  survey_khasra_no text not null,
  crop_type text not null,
  season text not null check (season in ('KHARIF', 'RABI', 'ZAID')),
  village text not null,
  district text not null,
  state text not null,
  latitude numeric(9,6) not null,
  longitude numeric(9,6) not null,
  irrigation_type text not null default 'Rainfed',
  soil_type text not null default 'Alluvial',
  land_document_url text,
  land_document_path text,
  is_verified boolean not null default true,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index if not exists farms_farmer_id_idx on public.farms (farmer_id);
create index if not exists farms_location_idx on public.farms (village, district, state);
create index if not exists farms_khasra_idx on public.farms (survey_khasra_no);

-- 4. Insurance Policies (including Micro-Insurance Products)
create table if not exists public.policies (
  id uuid primary key default gen_random_uuid(),
  insurer_id uuid not null references public.insurers(id) on delete cascade,
  name text not null,
  code text not null unique,
  description text not null,
  is_micro_insurance boolean not null default false,
  crop_types text[] not null,
  season text not null check (season in ('KHARIF', 'RABI', 'ZAID', 'ALL')),
  min_area_acres numeric(6,2) not null default 0.25,
  max_area_acres numeric(6,2) not null default 50.00,
  premium_per_acre numeric(10,2) not null check (premium_per_acre > 0),
  sum_insured_per_acre numeric(12,2) not null check (sum_insured_per_acre > 0),
  coverage_details jsonb not null default '{}'::jsonb,
  exclusions text[] not null default '{}',
  min_damage_threshold_pct numeric(5,2) not null default 15.00,
  deductible_pct numeric(5,2) not null default 5.00,
  policy_factor numeric(4,2) not null default 1.00,
  duration_days integer not null default 150,
  waiting_period_days integer not null default 14,
  status text not null default 'PUBLISHED' check (status in ('DRAFT', 'PUBLISHED', 'ARCHIVED')),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index if not exists policies_insurer_id_idx on public.policies (insurer_id);
create index if not exists policies_status_idx on public.policies (status);
create index if not exists policies_micro_idx on public.policies (is_micro_insurance);

-- 5. Farmer Enrolled Policies
create table if not exists public.farmer_policies (
  id uuid primary key default gen_random_uuid(),
  policy_number text not null unique,
  farmer_id uuid not null references public.users(id) on delete cascade,
  farm_id uuid not null references public.farms(id) on delete cascade,
  policy_id uuid not null references public.policies(id) on delete restrict,
  insurer_id uuid not null references public.insurers(id) on delete restrict,
  area_insured_acres numeric(8,2) not null check (area_insured_acres > 0),
  premium_paid numeric(12,2) not null,
  sum_insured numeric(12,2) not null,
  start_date date not null,
  end_date date not null,
  payment_reference text not null,
  status text not null default 'ACTIVE' check (status in ('ACTIVE', 'EXPIRED', 'CANCELLED')),
  created_at timestamptz not null default now()
);

create index if not exists farmer_policies_farmer_id_idx on public.farmer_policies (farmer_id);
create index if not exists farmer_policies_farm_id_idx on public.farmer_policies (farm_id);
create index if not exists farmer_policies_insurer_id_idx on public.farmer_policies (insurer_id);
create index if not exists farmer_policies_policy_id_idx on public.farmer_policies (policy_id);

-- 6. Claims
create table if not exists public.claims (
  id uuid primary key default gen_random_uuid(),
  claim_number text not null unique,
  farmer_policy_id uuid not null references public.farmer_policies(id) on delete restrict,
  farmer_id uuid not null references public.users(id) on delete cascade,
  farm_id uuid not null references public.farms(id) on delete restrict,
  insurer_id uuid not null references public.insurers(id) on delete restrict,
  damage_cause text not null check (damage_cause in ('FLOOD', 'DROUGHT', 'HAILSTORM', 'CYCLONE', 'PEST', 'DISEASE', 'UNSEASONAL_RAIN', 'FIRE')),
  incident_date date not null,
  description text not null,
  reported_latitude numeric(9,6) not null,
  reported_longitude numeric(9,6) not null,
  claimed_damage_pct numeric(5,2) not null check (claimed_damage_pct >= 0 and claimed_damage_pct <= 100),
  claimed_amount numeric(12,2) not null,
  assessed_damage_pct numeric(5,2),
  recommended_payout numeric(12,2),
  approved_payout numeric(12,2),
  status text not null default 'SUBMITTED' check (status in ('SUBMITTED', 'UNDER_REVIEW', 'INFO_REQUESTED', 'INVESTIGATION', 'APPROVED', 'REJECTED', 'PAID')),
  ai_recommendation text,
  damage_assessment_json jsonb,
  fraud_score numeric(5,2) not null default 0.00,
  fraud_risk_level text not null default 'LOW' check (fraud_risk_level in ('LOW', 'MEDIUM', 'HIGH', 'CRITICAL')),
  fraud_reasons jsonb not null default '[]'::jsonb,
  weather_snapshot jsonb,
  ndvi_score numeric(4,3),
  assigned_investigator_id uuid references public.users(id) on delete set null,
  investigation_notes text,
  decision_by uuid references public.users(id) on delete set null,
  decision_reason text,
  decision_at timestamptz,
  settlement_reference text,
  settled_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index if not exists claims_insurer_status_idx on public.claims (insurer_id, status);
create index if not exists claims_farmer_id_idx on public.claims (farmer_id);
create index if not exists claims_farm_id_idx on public.claims (farm_id);
create index if not exists claims_policy_id_idx on public.claims (farmer_policy_id);
create index if not exists claims_fraud_score_idx on public.claims (fraud_score desc);
create index if not exists claims_investigator_idx on public.claims (assigned_investigator_id);
create index if not exists claims_decision_by_idx on public.claims (decision_by);

-- 7. Claim Evidence
create table if not exists public.claim_evidence (
  id uuid primary key default gen_random_uuid(),
  claim_id uuid not null references public.claims(id) on delete cascade,
  insurer_id uuid not null references public.insurers(id) on delete cascade,
  uploaded_by uuid not null references public.users(id) on delete cascade,
  file_name text not null,
  file_type text not null,
  file_url text not null,
  storage_path text,
  sha256_hash text not null,
  is_duplicate_hash boolean not null default false,
  exif_metadata jsonb not null default '{}'::jsonb,
  green_pixel_ratio numeric(5,4),
  created_at timestamptz not null default now()
);

create index if not exists claim_evidence_claim_id_idx on public.claim_evidence (claim_id);
create index if not exists claim_evidence_insurer_id_idx on public.claim_evidence (insurer_id);
create index if not exists claim_evidence_hash_idx on public.claim_evidence (sha256_hash);
create index if not exists claim_evidence_uploaded_by_idx on public.claim_evidence (uploaded_by);

-- 8. Claim Status History
create table if not exists public.claim_status_history (
  id uuid primary key default gen_random_uuid(),
  claim_id uuid not null references public.claims(id) on delete cascade,
  insurer_id uuid not null references public.insurers(id) on delete cascade,
  from_status text,
  to_status text not null,
  changed_by uuid references public.users(id) on delete set null,
  note text,
  created_at timestamptz not null default now()
);

create index if not exists claim_status_history_claim_id_idx on public.claim_status_history (claim_id);
create index if not exists claim_status_history_insurer_id_idx on public.claim_status_history (insurer_id);
create index if not exists claim_status_history_changed_by_idx on public.claim_status_history (changed_by);

-- 9. Payments (Premiums & Claim Payouts)
create table if not exists public.payments (
  id uuid primary key default gen_random_uuid(),
  transaction_ref text not null unique,
  farmer_id uuid not null references public.users(id) on delete cascade,
  insurer_id uuid not null references public.insurers(id) on delete restrict,
  farmer_policy_id uuid references public.farmer_policies(id) on delete set null,
  claim_id uuid references public.claims(id) on delete set null,
  payment_type text not null check (payment_type in ('PREMIUM', 'PAYOUT')),
  amount numeric(12,2) not null,
  payment_method text not null default 'UPI',
  status text not null default 'SUCCESS' check (status in ('PENDING', 'SUCCESS', 'FAILED')),
  paid_at timestamptz not null default now()
);

create index if not exists payments_farmer_id_idx on public.payments (farmer_id);
create index if not exists payments_insurer_id_idx on public.payments (insurer_id);
create index if not exists payments_claim_id_idx on public.payments (claim_id);
create index if not exists payments_farmer_policy_id_idx on public.payments (farmer_policy_id);

-- 10. Complaints / Grievances
create table if not exists public.complaints (
  id uuid primary key default gen_random_uuid(),
  ticket_number text not null unique,
  farmer_id uuid not null references public.users(id) on delete cascade,
  insurer_id uuid references public.insurers(id) on delete set null,
  claim_id uuid references public.claims(id) on delete set null,
  category text not null check (category in ('CLAIM_DELAY', 'PAYOUT_DISPUTE', 'POLICY_ISSUE', 'FRAUD_REPORT', 'APP_SUPPORT', 'OTHER')),
  subject text not null,
  description text not null,
  status text not null default 'OPEN' check (status in ('OPEN', 'IN_PROGRESS', 'RESOLVED', 'CLOSED')),
  resolution_note text,
  resolved_by uuid references public.users(id) on delete set null,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index if not exists complaints_farmer_id_idx on public.complaints (farmer_id);
create index if not exists complaints_insurer_id_idx on public.complaints (insurer_id);
create index if not exists complaints_status_idx on public.complaints (status);
create index if not exists complaints_claim_id_idx on public.complaints (claim_id);
create index if not exists complaints_resolved_by_idx on public.complaints (resolved_by);

-- 11. Notifications (Weather alerts, scam awareness, claim updates)
create table if not exists public.notifications (
  id uuid primary key default gen_random_uuid(),
  user_id uuid references public.users(id) on delete cascade,
  insurer_id uuid references public.insurers(id) on delete cascade,
  category text not null check (category in ('WEATHER_ALERT', 'SCAM_AWARENESS', 'CLAIM_UPDATE', 'POLICY_REMINDER', 'SYSTEM')),
  title text not null,
  message text not null,
  severity text not null default 'INFO' check (severity in ('INFO', 'WARNING', 'CRITICAL')),
  is_read boolean not null default false,
  created_at timestamptz not null default now()
);

create index if not exists notifications_user_id_idx on public.notifications (user_id, is_read);
create index if not exists notifications_insurer_id_idx on public.notifications (insurer_id);

-- 12. Audit Logs
create table if not exists public.audit_logs (
  id uuid primary key default gen_random_uuid(),
  actor_id uuid references public.users(id) on delete set null,
  actor_role text,
  insurer_id uuid references public.insurers(id) on delete set null,
  action text not null,
  entity_type text not null,
  entity_id text not null,
  details jsonb not null default '{}'::jsonb,
  ip_address text,
  created_at timestamptz not null default now()
);

create index if not exists audit_logs_insurer_id_idx on public.audit_logs (insurer_id);
create index if not exists audit_logs_actor_id_idx on public.audit_logs (actor_id);
create index if not exists audit_logs_created_at_idx on public.audit_logs (created_at desc);

-- 13. Integration Settings
create table if not exists public.integration_settings (
  id uuid primary key default gen_random_uuid(),
  key text not null unique,
  provider_name text not null,
  category text not null check (category in ('WEATHER', 'SATELLITE', 'PAYMENT', 'AI_LLM', 'SMS_OTP')),
  config jsonb not null default '{}'::jsonb,
  is_enabled boolean not null default true,
  updated_by uuid references public.users(id) on delete set null,
  updated_at timestamptz not null default now()
);

create index if not exists integration_settings_updated_by_idx on public.integration_settings (updated_by);
