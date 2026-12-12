-- FINAL 1.3 prediction ledger cloud sync
-- Run once in Supabase Dashboard -> SQL Editor -> New query.
-- Uses the existing Supabase Auth account. Each user's rows are private.
create table if not exists public.dlt_prediction_records (
  user_id uuid not null references auth.users(id) on delete cascade,
  issue text not null check (issue ~ '^[0-9]{5}$'),
  record jsonb not null,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  primary key (user_id, issue)
);
alter table public.dlt_prediction_records enable row level security;
revoke all on public.dlt_prediction_records from anon;
grant select, insert, update on public.dlt_prediction_records to authenticated;
drop policy if exists "Read own prediction ledger" on public.dlt_prediction_records;
create policy "Read own prediction ledger" on public.dlt_prediction_records
 for select to authenticated using (auth.uid() = user_id);
drop policy if exists "Insert own prediction ledger" on public.dlt_prediction_records;
create policy "Insert own prediction ledger" on public.dlt_prediction_records
 for insert to authenticated with check (auth.uid() = user_id);
drop policy if exists "Update own prediction ledger" on public.dlt_prediction_records;
create policy "Update own prediction ledger" on public.dlt_prediction_records
 for update to authenticated using (auth.uid() = user_id) with check (auth.uid() = user_id);

-- Allow the server-side GitHub Actions reconciler to read and update sealed records.
GRANT SELECT, UPDATE ON public.dlt_prediction_records TO service_role;
