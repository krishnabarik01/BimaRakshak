-- ============================================================================
-- BimaRakshak AI - Migration 004: Evidence Hashing, Plot/Identity Overlap & Audit Chain
-- ============================================================================
-- Safe & idempotent alongside 001..003 and 005_sum_insured_ledger.sql.
-- ============================================================================

-- 1. Perceptual hash (pHash) on claim_evidence
alter table public.claim_evidence
  add column if not exists phash text;

create index if not exists claim_evidence_phash_idx on public.claim_evidence (phash);

-- 2. Plot identity fields on farms (normalized survey_number + landowner_ref)
alter table public.farms
  add column if not exists survey_number text,
  add column if not exists landowner_ref text;

update public.farms
set survey_number = upper(regexp_replace(trim(survey_khasra_no), '\s+', '', 'g'))
where survey_number is null;

create index if not exists farms_village_survey_idx
  on public.farms (lower(village), survey_number);

-- 3. Reporting window on policies (days from incident_date)
alter table public.policies
  add column if not exists claim_window_days integer not null default 7;

-- 4. Tamper-evident hash chain columns on audit_logs (Phase 4 ready)
alter table public.audit_logs
  add column if not exists prev_hash text,
  add column if not exists hash text;

-- 5. SECURITY DEFINER: Cross-tenant exact SHA-256 & near-duplicate pHash check
-- Returns ONLY aggregate counts/boolean (never leaks another insurer's rows).
create or replace function public.check_evidence_duplicate(
  p_sha256 text,
  p_phash text default null,
  p_max_hamming integer default 8,
  p_exclude_claim_id uuid default null
)
returns table (
  exact_match_count integer,
  near_match_count integer,
  has_duplicate boolean
)
language plpgsql
security definer
set search_path = public
as $$
declare
  v_exact integer := 0;
  v_near integer := 0;
begin
  select count(*)::integer into v_exact
  from public.claim_evidence ce
  where ce.sha256_hash = p_sha256
    and (p_exclude_claim_id is null or ce.claim_id <> p_exclude_claim_id);

  if p_phash is not null and length(trim(p_phash)) = 16 and p_phash ~ '^[0-9a-fA-F]{16}$' then
    select count(*)::integer into v_near
    from public.claim_evidence ce
    where ce.phash is not null
      and length(trim(ce.phash)) = 16
      and ce.phash ~ '^[0-9a-fA-F]{16}$'
      and (p_exclude_claim_id is null or ce.claim_id <> p_exclude_claim_id)
      and bit_count(('x' || ce.phash)::bit(64) # ('x' || p_phash)::bit(64)) <= p_max_hamming;
  end if;

  return query select v_exact, v_near, (v_exact > 0 or v_near > 0);
end;
$$;

revoke all on function public.check_evidence_duplicate(text, text, integer, uuid) from public;
grant execute on function public.check_evidence_duplicate(text, text, integer, uuid) to authenticated;

-- 6. SECURITY DEFINER: Cross-insurer plot overlap & shared identity count
-- Returns ONLY aggregate counts (never exposes other farmers' or insurers' details).
create or replace function public.check_plot_and_identity_overlap(
  p_village text,
  p_survey_number text,
  p_farmer_id uuid,
  p_phone text default null,
  p_bank_last4 text default null,
  p_insurer_id uuid default null
)
returns table (
  cross_insurer_plot_overlap_count integer,
  shared_identity_farmer_count integer
)
language plpgsql
security definer
set search_path = public
as $$
declare
  v_plot_insurers integer := 0;
  v_shared_farmers integer := 0;
  v_norm_survey text := upper(regexp_replace(trim(coalesce(p_survey_number, '')), '\s+', '', 'g'));
  v_norm_village text := lower(trim(coalesce(p_village, '')));
begin
  if v_norm_survey <> '' and v_norm_village <> '' then
    select count(distinct fp.insurer_id)::integer into v_plot_insurers
    from public.farmer_policies fp
    join public.farms f on f.id = fp.farm_id
    where fp.status = 'ACTIVE'
      and lower(trim(f.village)) = v_norm_village
      and upper(regexp_replace(trim(coalesce(f.survey_number, f.survey_khasra_no)), '\s+', '', 'g')) = v_norm_survey
      and (p_insurer_id is null or fp.insurer_id <> p_insurer_id);
  end if;

  select count(*)::integer into v_shared_farmers
  from public.users u
  where u.id <> p_farmer_id
    and u.role = 'FARMER'
    and (
      (p_phone is not null and trim(p_phone) <> '' and u.phone = trim(p_phone))
      or (
        p_bank_last4 is not null and trim(p_bank_last4) <> ''
        and u.bank_account_last4 = trim(p_bank_last4)
        and lower(trim(coalesce(u.village, ''))) = v_norm_village
      )
    );

  return query select v_plot_insurers, v_shared_farmers;
end;
$$;

revoke all on function public.check_plot_and_identity_overlap(text, text, uuid, text, text, uuid) from public;
grant execute on function public.check_plot_and_identity_overlap(text, text, uuid, text, text, uuid) to authenticated;
