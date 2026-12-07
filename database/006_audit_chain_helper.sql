-- ============================================================================
-- BimaRakshak AI - Migration 006: Tamper-Evident Audit Chain Helper
-- ============================================================================
-- Allows any authenticated transaction to read only the latest audit hash
-- (never exposing row payloads across tenants) for linking prev_hash -> hash.
-- ============================================================================

create or replace function public.get_latest_audit_hash()
returns text
language sql
security definer
set search_path = public
as $$
  select hash
  from public.audit_logs
  where hash is not null
  order by created_at desc, id desc
  limit 1;
$$;

revoke all on function public.get_latest_audit_hash() from public;
grant execute on function public.get_latest_audit_hash() to authenticated;
