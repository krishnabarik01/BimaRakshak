-- ============================================================================
-- BimaRakshak AI - Migration 005: Per-Policy Sum Insured Ledger
-- ============================================================================
-- Tracks partial payouts across multiple claims per season/policy so total
-- approved/paid compensation never exceeds farmer_policies.sum_insured.
-- ============================================================================

-- 1. Policy deductible scope configuration ('PER_POLICY' | 'PER_CLAIM')
alter table public.policies
  add column if not exists deductible_scope text not null default 'PER_POLICY';

do $$
begin
  if not exists (
    select 1
    from pg_constraint
    where conrelid = 'public.policies'::regclass
      and contype = 'c'
      and pg_get_constraintdef(oid) ilike '%deductible_scope%'
  ) then
    alter table public.policies
      add constraint policies_deductible_scope_check
      check (deductible_scope in ('PER_POLICY', 'PER_CLAIM'));
  end if;
end $$;

-- 2. Ledger totals on farmer_policies + 'EXHAUSTED' status support
alter table public.farmer_policies
  add column if not exists total_approved numeric(12, 2) not null default 0,
  add column if not exists total_paid numeric(12, 2) not null default 0;

do $$
declare
  c_name text;
begin
  for c_name in
    select conname
    from pg_constraint
    where conrelid = 'public.farmer_policies'::regclass
      and contype = 'c'
      and pg_get_constraintdef(oid) ilike '%status%'
  loop
    execute format('alter table public.farmer_policies drop constraint %I', c_name);
  end loop;

  alter table public.farmer_policies
    add constraint farmer_policies_status_check
    check (status in ('ACTIVE', 'EXHAUSTED', 'EXPIRED', 'CANCELLED'));
end $$;

-- 3. Backfill total_approved, total_paid, and EXHAUSTED / EXPIRED statuses
with agg as (
  select
    fp.id as farmer_policy_id,
    least(
      fp.sum_insured,
      coalesce(sum(case when c.status in ('APPROVED', 'PAID') then coalesce(c.approved_payout, 0) else 0 end), 0)
    ) as calc_approved,
    least(
      fp.sum_insured,
      coalesce(sum(case when c.status = 'PAID' then coalesce(c.approved_payout, 0) else 0 end), 0)
    ) as calc_paid
  from public.farmer_policies fp
  left join public.claims c on c.farmer_policy_id = fp.id
  group by fp.id, fp.sum_insured
)
update public.farmer_policies fp
set
  total_approved = agg.calc_approved,
  total_paid = agg.calc_paid,
  status = case
    when fp.status = 'CANCELLED' then 'CANCELLED'
    when (fp.sum_insured - agg.calc_paid) <= 0 and agg.calc_paid > 0 then 'EXHAUSTED'
    when fp.end_date < current_date then 'EXPIRED'
    else fp.status
  end
from agg
where fp.id = agg.farmer_policy_id;

-- 4. Allow farmer on-read expiry sync (only setting status = 'EXPIRED' past end_date)
drop policy if exists farmer_policies_update_policy on public.farmer_policies;
create policy farmer_policies_update_policy on public.farmer_policies
  for update to authenticated
  using (
    (select current_setting('app.current_role', true)) = 'PLATFORM_ADMIN'
    or insurer_id::text = (select current_setting('app.current_insurer_id', true))
    or (
      farmer_id::text = (select current_setting('app.current_user_id', true))
      and end_date < current_date
      and status = 'ACTIVE'
    )
  )
  with check (
    (select current_setting('app.current_role', true)) = 'PLATFORM_ADMIN'
    or insurer_id::text = (select current_setting('app.current_insurer_id', true))
    or (
      farmer_id::text = (select current_setting('app.current_user_id', true))
      and end_date < current_date
      and status = 'EXPIRED'
    )
  );
