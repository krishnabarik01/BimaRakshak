-- BimaRakshak AI - Row Level Security Policies & Storage Buckets

-- Enable RLS on all public tables
alter table public.insurers enable row level security;
alter table public.users enable row level security;
alter table public.farms enable row level security;
alter table public.policies enable row level security;
alter table public.farmer_policies enable row level security;
alter table public.claims enable row level security;
alter table public.claim_evidence enable row level security;
alter table public.claim_status_history enable row level security;
alter table public.payments enable row level security;
alter table public.complaints enable row level security;
alter table public.notifications enable row level security;
alter table public.audit_logs enable row level security;
alter table public.integration_settings enable row level security;

-- Grant table privileges to authenticated role (RLS enforces row-level tenant isolation)
grant usage on schema public to authenticated;
grant select, insert, update, delete on all tables in schema public to authenticated;
grant select on public.insurers, public.policies to anon;

-- =========================================================================
-- 1. INSURERS
-- =========================================================================
create policy insurers_select_policy on public.insurers
  for select to authenticated, anon
  using (
    status = 'ACTIVE'
    or (select current_setting('app.current_role', true)) = 'PLATFORM_ADMIN'
    or id::text = (select current_setting('app.current_insurer_id', true))
  );

create policy insurers_admin_insert on public.insurers
  for insert to authenticated
  with check ((select current_setting('app.current_role', true)) = 'PLATFORM_ADMIN');

create policy insurers_admin_update on public.insurers
  for update to authenticated
  using ((select current_setting('app.current_role', true)) = 'PLATFORM_ADMIN')
  with check ((select current_setting('app.current_role', true)) = 'PLATFORM_ADMIN');

-- =========================================================================
-- 2. USERS
-- =========================================================================
create policy users_select_policy on public.users
  for select to authenticated
  using (
    (select current_setting('app.current_role', true)) in ('PLATFORM_ADMIN', 'AUTH_SYSTEM')
    or id::text = (select current_setting('app.current_user_id', true))
    or (
      (select current_setting('app.current_role', true)) in ('INSURER_ADMIN', 'INSURER_OFFICER', 'INVESTIGATOR')
      and (
        insurer_id::text = (select current_setting('app.current_insurer_id', true))
        or exists (
          select 1 from public.farmer_policies fp
          where fp.farmer_id = users.id
            and fp.insurer_id::text = (select current_setting('app.current_insurer_id', true))
        )
      )
    )
  );

create policy users_insert_policy on public.users
  for insert to authenticated
  with check (
    (select current_setting('app.current_role', true)) in ('PLATFORM_ADMIN', 'AUTH_SYSTEM')
    or (
      (select current_setting('app.current_role', true)) = 'INSURER_ADMIN'
      and insurer_id::text = (select current_setting('app.current_insurer_id', true))
    )
  );

create policy users_update_policy on public.users
  for update to authenticated
  using (
    (select current_setting('app.current_role', true)) = 'PLATFORM_ADMIN'
    or id::text = (select current_setting('app.current_user_id', true))
    or (
      (select current_setting('app.current_role', true)) = 'INSURER_ADMIN'
      and insurer_id::text = (select current_setting('app.current_insurer_id', true))
    )
  )
  with check (
    (select current_setting('app.current_role', true)) = 'PLATFORM_ADMIN'
    or id::text = (select current_setting('app.current_user_id', true))
    or (
      (select current_setting('app.current_role', true)) = 'INSURER_ADMIN'
      and insurer_id::text = (select current_setting('app.current_insurer_id', true))
    )
  );

-- =========================================================================
-- 3. FARMS
-- =========================================================================
create policy farms_select_policy on public.farms
  for select to authenticated
  using (
    (select current_setting('app.current_role', true)) = 'PLATFORM_ADMIN'
    or farmer_id::text = (select current_setting('app.current_user_id', true))
    or (
      (select current_setting('app.current_role', true)) in ('INSURER_ADMIN', 'INSURER_OFFICER', 'INVESTIGATOR')
      and exists (
        select 1 from public.farmer_policies fp
        where fp.farm_id = farms.id
          and fp.insurer_id::text = (select current_setting('app.current_insurer_id', true))
      )
    )
  );

create policy farms_insert_policy on public.farms
  for insert to authenticated
  with check (
    (select current_setting('app.current_role', true)) = 'PLATFORM_ADMIN'
    or farmer_id::text = (select current_setting('app.current_user_id', true))
  );

create policy farms_update_policy on public.farms
  for update to authenticated
  using (
    (select current_setting('app.current_role', true)) = 'PLATFORM_ADMIN'
    or farmer_id::text = (select current_setting('app.current_user_id', true))
  )
  with check (
    (select current_setting('app.current_role', true)) = 'PLATFORM_ADMIN'
    or farmer_id::text = (select current_setting('app.current_user_id', true))
  );

-- =========================================================================
-- 4. POLICIES
-- =========================================================================
create policy policies_select_policy on public.policies
  for select to authenticated, anon
  using (
    status = 'PUBLISHED'
    or (select current_setting('app.current_role', true)) = 'PLATFORM_ADMIN'
    or insurer_id::text = (select current_setting('app.current_insurer_id', true))
  );

create policy policies_insert_policy on public.policies
  for insert to authenticated
  with check (
    (select current_setting('app.current_role', true)) = 'PLATFORM_ADMIN'
    or (
      (select current_setting('app.current_role', true)) in ('INSURER_ADMIN', 'INSURER_OFFICER')
      and insurer_id::text = (select current_setting('app.current_insurer_id', true))
    )
  );

create policy policies_update_policy on public.policies
  for update to authenticated
  using (
    (select current_setting('app.current_role', true)) = 'PLATFORM_ADMIN'
    or (
      (select current_setting('app.current_role', true)) in ('INSURER_ADMIN', 'INSURER_OFFICER')
      and insurer_id::text = (select current_setting('app.current_insurer_id', true))
    )
  )
  with check (
    (select current_setting('app.current_role', true)) = 'PLATFORM_ADMIN'
    or (
      (select current_setting('app.current_role', true)) in ('INSURER_ADMIN', 'INSURER_OFFICER')
      and insurer_id::text = (select current_setting('app.current_insurer_id', true))
    )
  );

-- =========================================================================
-- 5. FARMER POLICIES
-- =========================================================================
create policy farmer_policies_select_policy on public.farmer_policies
  for select to authenticated
  using (
    (select current_setting('app.current_role', true)) = 'PLATFORM_ADMIN'
    or farmer_id::text = (select current_setting('app.current_user_id', true))
    or insurer_id::text = (select current_setting('app.current_insurer_id', true))
  );

create policy farmer_policies_insert_policy on public.farmer_policies
  for insert to authenticated
  with check (
    (select current_setting('app.current_role', true)) = 'PLATFORM_ADMIN'
    or farmer_id::text = (select current_setting('app.current_user_id', true))
  );

create policy farmer_policies_update_policy on public.farmer_policies
  for update to authenticated
  using (
    (select current_setting('app.current_role', true)) = 'PLATFORM_ADMIN'
    or insurer_id::text = (select current_setting('app.current_insurer_id', true))
  )
  with check (
    (select current_setting('app.current_role', true)) = 'PLATFORM_ADMIN'
    or insurer_id::text = (select current_setting('app.current_insurer_id', true))
  );

-- =========================================================================
-- 6. CLAIMS (Strict tenant isolation by insurer_id + farmer ownership)
-- =========================================================================
create policy claims_select_policy on public.claims
  for select to authenticated
  using (
    (select current_setting('app.current_role', true)) = 'PLATFORM_ADMIN'
    or farmer_id::text = (select current_setting('app.current_user_id', true))
    or insurer_id::text = (select current_setting('app.current_insurer_id', true))
  );

create policy claims_insert_policy on public.claims
  for insert to authenticated
  with check (
    (select current_setting('app.current_role', true)) = 'PLATFORM_ADMIN'
    or farmer_id::text = (select current_setting('app.current_user_id', true))
  );

create policy claims_update_policy on public.claims
  for update to authenticated
  using (
    (select current_setting('app.current_role', true)) = 'PLATFORM_ADMIN'
    or insurer_id::text = (select current_setting('app.current_insurer_id', true))
    or farmer_id::text = (select current_setting('app.current_user_id', true))
  )
  with check (
    (select current_setting('app.current_role', true)) = 'PLATFORM_ADMIN'
    or insurer_id::text = (select current_setting('app.current_insurer_id', true))
    or farmer_id::text = (select current_setting('app.current_user_id', true))
  );

-- =========================================================================
-- 7. CLAIM EVIDENCE & STATUS HISTORY
-- =========================================================================
create policy claim_evidence_select_policy on public.claim_evidence
  for select to authenticated
  using (
    (select current_setting('app.current_role', true)) = 'PLATFORM_ADMIN'
    or insurer_id::text = (select current_setting('app.current_insurer_id', true))
    or uploaded_by::text = (select current_setting('app.current_user_id', true))
  );

create policy claim_evidence_insert_policy on public.claim_evidence
  for insert to authenticated
  with check (
    (select current_setting('app.current_role', true)) = 'PLATFORM_ADMIN'
    or uploaded_by::text = (select current_setting('app.current_user_id', true))
    or insurer_id::text = (select current_setting('app.current_insurer_id', true))
  );

create policy claim_status_history_select_policy on public.claim_status_history
  for select to authenticated
  using (
    (select current_setting('app.current_role', true)) = 'PLATFORM_ADMIN'
    or insurer_id::text = (select current_setting('app.current_insurer_id', true))
    or exists (
      select 1 from public.claims c
      where c.id = claim_status_history.claim_id
        and c.farmer_id::text = (select current_setting('app.current_user_id', true))
    )
  );

create policy claim_status_history_insert_policy on public.claim_status_history
  for insert to authenticated
  with check (
    (select current_setting('app.current_role', true)) = 'PLATFORM_ADMIN'
    or insurer_id::text = (select current_setting('app.current_insurer_id', true))
    or exists (
      select 1 from public.claims c
      where c.id = claim_status_history.claim_id
        and c.farmer_id::text = (select current_setting('app.current_user_id', true))
    )
  );

-- =========================================================================
-- 8. PAYMENTS & COMPLAINTS
-- =========================================================================
create policy payments_select_policy on public.payments
  for select to authenticated
  using (
    (select current_setting('app.current_role', true)) = 'PLATFORM_ADMIN'
    or farmer_id::text = (select current_setting('app.current_user_id', true))
    or insurer_id::text = (select current_setting('app.current_insurer_id', true))
  );

create policy payments_insert_policy on public.payments
  for insert to authenticated
  with check (
    (select current_setting('app.current_role', true)) = 'PLATFORM_ADMIN'
    or farmer_id::text = (select current_setting('app.current_user_id', true))
    or insurer_id::text = (select current_setting('app.current_insurer_id', true))
  );

create policy complaints_select_policy on public.complaints
  for select to authenticated
  using (
    (select current_setting('app.current_role', true)) = 'PLATFORM_ADMIN'
    or farmer_id::text = (select current_setting('app.current_user_id', true))
    or insurer_id::text = (select current_setting('app.current_insurer_id', true))
  );

create policy complaints_insert_policy on public.complaints
  for insert to authenticated
  with check (
    (select current_setting('app.current_role', true)) = 'PLATFORM_ADMIN'
    or farmer_id::text = (select current_setting('app.current_user_id', true))
  );

create policy complaints_update_policy on public.complaints
  for update to authenticated
  using (
    (select current_setting('app.current_role', true)) = 'PLATFORM_ADMIN'
    or farmer_id::text = (select current_setting('app.current_user_id', true))
    or insurer_id::text = (select current_setting('app.current_insurer_id', true))
  )
  with check (
    (select current_setting('app.current_role', true)) = 'PLATFORM_ADMIN'
    or farmer_id::text = (select current_setting('app.current_user_id', true))
    or insurer_id::text = (select current_setting('app.current_insurer_id', true))
  );

-- =========================================================================
-- 9. NOTIFICATIONS, AUDIT LOGS, INTEGRATION SETTINGS
-- =========================================================================
create policy notifications_select_policy on public.notifications
  for select to authenticated
  using (
    (select current_setting('app.current_role', true)) = 'PLATFORM_ADMIN'
    or user_id is null
    or user_id::text = (select current_setting('app.current_user_id', true))
    or insurer_id::text = (select current_setting('app.current_insurer_id', true))
  );

create policy notifications_insert_policy on public.notifications
  for insert to authenticated
  with check (
    (select current_setting('app.current_role', true)) in ('PLATFORM_ADMIN', 'INSURER_ADMIN', 'INSURER_OFFICER')
    or user_id::text = (select current_setting('app.current_user_id', true))
  );

create policy notifications_update_policy on public.notifications
  for update to authenticated
  using (
    (select current_setting('app.current_role', true)) = 'PLATFORM_ADMIN'
    or user_id::text = (select current_setting('app.current_user_id', true))
  )
  with check (
    (select current_setting('app.current_role', true)) = 'PLATFORM_ADMIN'
    or user_id::text = (select current_setting('app.current_user_id', true))
  );

create policy audit_logs_select_policy on public.audit_logs
  for select to authenticated
  using (
    (select current_setting('app.current_role', true)) = 'PLATFORM_ADMIN'
    or actor_id::text = (select current_setting('app.current_user_id', true))
    or insurer_id::text = (select current_setting('app.current_insurer_id', true))
  );

create policy audit_logs_insert_policy on public.audit_logs
  for insert to authenticated
  with check (
    (select current_setting('app.current_user_id', true)) is not null
    or (select current_setting('app.current_role', true)) in ('PLATFORM_ADMIN', 'AUTH_SYSTEM')
  );

create policy integration_settings_policy on public.integration_settings
  for all to authenticated
  using ((select current_setting('app.current_role', true)) = 'PLATFORM_ADMIN')
  with check ((select current_setting('app.current_role', true)) = 'PLATFORM_ADMIN');

-- =========================================================================
-- 10. SUPABASE STORAGE BUCKETS & POLICIES
-- =========================================================================
insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values
  ('claim-evidence', 'claim-evidence', true, 10485760, array['image/jpeg', 'image/png', 'image/webp', 'application/pdf']),
  ('farm-documents', 'farm-documents', true, 10485760, array['image/jpeg', 'image/png', 'image/webp', 'application/pdf'])
on conflict (id) do update
  set public = excluded.public,
      file_size_limit = excluded.file_size_limit,
      allowed_mime_types = excluded.allowed_mime_types;

create policy "BimaRakshak storage select" on storage.objects
  for select to authenticated, anon
  using (bucket_id in ('claim-evidence', 'farm-documents'));

create policy "BimaRakshak storage insert" on storage.objects
  for insert to authenticated
  with check (bucket_id in ('claim-evidence', 'farm-documents'));

create policy "BimaRakshak storage update" on storage.objects
  for update to authenticated
  using (bucket_id in ('claim-evidence', 'farm-documents'))
  with check (bucket_id in ('claim-evidence', 'farm-documents'));
