# 24x7 official draw auto-registration setup

This feature runs on GitHub Actions servers. It does not depend on a browser, iPhone, or PC being open.

## Required one-time GitHub secrets

Open the repository:
https://github.com/jxsuenhuen/dlt-pwa/settings/secrets/actions

Choose **New repository secret** and create these two secrets:

1. `SUPABASE_URL`: the Supabase Project URL (for example, `https://YOUR-PROJECT.supabase.co`).
2. `SUPABASE_SERVICE_ROLE_KEY`: the project's **service_role** secret key from Supabase Dashboard -> Project Settings -> API Keys (or the legacy API settings page).

Never put the service role key in HTML, JavaScript, a public repository file, a screenshot, or a chat message. It bypasses Row Level Security and must remain only in GitHub Actions Secrets. Do not use the anon/publishable key for this server job.

## Database prerequisite

The existing table `public.dlt_prediction_records` must exist with columns:
- `user_id` (UUID)
- `issue` (five-character draw issue)
- `record` (JSONB)
- `updated_at` (timestamptz)

The repository's `research/dlt-prediction-sync.sql` creates this table and user-scoped RLS policies. If the table already exists, do not drop it or recreate it; just confirm these columns exist.

## Enable and test

1. Add the two repository secrets above.
2. Open GitHub -> Actions -> **24x7 Official Draw Auto Registration**.
3. Choose **Run workflow** on the `main` branch.
4. Open the run and confirm the final log says `SUCCESS`.
5. The workflow is then scheduled every 15 minutes, every day.

## Behaviour and safeguards

- The worker queries the official Sporttery lottery history API only. It deliberately has no third-party fallback.
- It validates issue, draw date, five front-zone numbers and two back-zone numbers before touching the database.
- It finds every sealed record for the same issue across all users and updates each record's `actual`, per-line hit counts, source and registration timestamp.
- Existing records that already contain `actual` are never overwritten.
- A failed or invalid official API response fails the run and leaves stored prediction records unchanged.
- Each run's output and errors are available in the GitHub Actions log.

GitHub scheduled workflows are best-effort and may start later than their cron time; this is not a guaranteed real-time service. The schedule polls every 15 minutes. It cannot register a result before the official API publishes it.
