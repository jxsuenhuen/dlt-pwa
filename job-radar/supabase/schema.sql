-- 苏州职聘雷达数据库；在现有 Supabase 项目 SQL Editor 中单独执行。
create extension if not exists pgcrypto;

create table if not exists public.job_radar_jobs (
 id uuid primary key default gen_random_uuid(),
 company text not null,
 title text not null,
 location text,
 salary text,
 category text,
 tags text[] not null default '{}',
 description text,
 requirements text,
 published_at date,
 source_url text not null,
 apply_url text,
 source_name text,
 status text not null default 'unverified' check (status in ('active','closed','unverified')),
 is_verified boolean not null default false,
 content_hash text not null unique,
 first_seen_at timestamptz not null default now(),
 last_checked_at timestamptz,
 updated_at timestamptz not null default now(),
 created_at timestamptz not null default now()
);
create index if not exists job_radar_jobs_active_idx on public.job_radar_jobs(status,is_verified,published_at desc);
create index if not exists job_radar_jobs_location_idx on public.job_radar_jobs(location);
alter table public.job_radar_jobs enable row level security;
drop policy if exists "Public can read verified active jobs" on public.job_radar_jobs;
create policy "Public can read verified active jobs" on public.job_radar_jobs for select to anon, authenticated using (status='active' and is_verified=true);

create table if not exists public.job_radar_push_subscriptions (
 id uuid primary key default gen_random_uuid(),
 endpoint text not null unique,
 subscription jsonb not null,
 created_at timestamptz not null default now(),
 updated_at timestamptz not null default now(),
 last_success_at timestamptz,
 failure_count integer not null default 0
);
alter table public.job_radar_push_subscriptions enable row level security;
-- No client policies: subscription writes are performed only by the Edge Function using service_role.

create table if not exists public.job_radar_notification_log (
 id uuid primary key default gen_random_uuid(),
 job_id uuid not null references public.job_radar_jobs(id) on delete cascade,
 subscription_id uuid not null references public.job_radar_push_subscriptions(id) on delete cascade,
 sent_at timestamptz not null default now(),
 unique(job_id,subscription_id)
);
alter table public.job_radar_notification_log enable row level security;
-- No client policies.

create table if not exists public.job_radar_applications (
 id uuid primary key default gen_random_uuid(),
 device_key text not null,
 job_id uuid not null references public.job_radar_jobs(id) on delete cascade,
 status text not null default 'saved' check(status in ('saved','applied','interview','rejected','closed')),
 notes text,
 updated_at timestamptz not null default now(),
 unique(device_key,job_id)
);
alter table public.job_radar_applications enable row level security;
-- Application notes are private to the device via local storage in v1; no public table policies.

grant select on public.job_radar_jobs to anon, authenticated;

-- Edge Functions use the service_role client for trusted ingestion and Web Push delivery.
grant usage on schema public to service_role;
grant select, insert, update, delete on public.job_radar_jobs to service_role;
grant select, insert, update, delete on public.job_radar_push_subscriptions to service_role;
grant select, insert, update, delete on public.job_radar_notification_log to service_role;
grant select, insert, update, delete on public.job_radar_applications to service_role;
