import { createClient } from "https://esm.sh/@supabase/supabase-js@2";
import webpush from "npm:web-push@3.6.7";

const cors = { "Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "authorization, x-client-info, apikey, content-type, x-job-radar-secret", "Access-Control-Allow-Methods": "POST, OPTIONS", "Content-Type": "application/json" };

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response("ok", { headers: cors });
  if (req.method !== "POST") return new Response(JSON.stringify({ error: "POST required" }), { status: 405, headers: cors });
  const secret = Deno.env.get("JOB_RADAR_PUSH_SECRET");
  if (!secret || req.headers.get("x-job-radar-secret") !== secret) return new Response(JSON.stringify({ error: "Unauthorized" }), { status: 401, headers: cors });
  try {
    const { job_id } = await req.json();
    if (!job_id) return new Response(JSON.stringify({ error: "job_id required" }), { status: 400, headers: cors });
    const client = createClient(Deno.env.get("SUPABASE_URL")!, Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!);
    const { data: job, error: jobErr } = await client.from("job_radar_jobs").select("*").eq("id", job_id).eq("status", "active").eq("is_verified", true).single();
    if (jobErr || !job) throw new Error("Job is not verified and active");
    webpush.setVapidDetails(Deno.env.get("VAPID_SUBJECT")!, Deno.env.get("VAPID_PUBLIC_KEY")!, Deno.env.get("VAPID_PRIVATE_KEY")!);
    const { data: subs, error: subErr } = await client.from("job_radar_push_subscriptions").select("id,subscription,failure_count");
    if (subErr) throw subErr;
    let sent = 0;
    for (const row of subs ?? []) {
      const { error: priorErr, data: prior } = await client.from("job_radar_notification_log").select("id").eq("job_id", job.id).eq("subscription_id", row.id).maybeSingle();
      if (priorErr || prior) continue;
      try {
        await webpush.sendNotification(row.subscription, JSON.stringify({ title: "发现新的匹配岗位", body: job.company + " · " + job.title + (job.salary ? " · " + job.salary : ""), url: job.apply_url || job.source_url }));
        await client.from("job_radar_notification_log").insert({ job_id: job.id, subscription_id: row.id });
        await client.from("job_radar_push_subscriptions").update({ last_success_at: new Date().toISOString(), failure_count: 0 }).eq("id", row.id);
        sent++;
      } catch (_e) {
        await client.from("job_radar_push_subscriptions").update({ failure_count: (row.failure_count ?? 0) + 1 }).eq("id", row.id);
      }
    }
    return new Response(JSON.stringify({ success: true, sent }), { status: 200, headers: cors });
  } catch (e) {
    return new Response(JSON.stringify({ error: String(e) }), { status: 500, headers: cors });
  }
});
