-- Run once in the Supabase SQL Editor for project jqyphhdbzrnmjftaqfws.
-- This only grants the Edge Functions service role access to Job Radar tables.
grant usage on schema public to service_role;
grant select, insert, update, delete on public.job_radar_jobs to service_role;
grant select, insert, update, delete on public.job_radar_push_subscriptions to service_role;
grant select, insert, update, delete on public.job_radar_notification_log to service_role;
grant select, insert, update, delete on public.job_radar_applications to service_role;
