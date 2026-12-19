import { createClient } from "https://esm.sh/@supabase/supabase-js@2";
import webpush from "npm:web-push@3.6.7";

const cors = { "Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "authorization, x-client-info, apikey, content-type, x-job-radar-secret", "Access-Control-Allow-Methods": "POST, OPTIONS", "Content-Type": "application/json" };

function eligibleTitle(title: unknown,description=""){const t=String(title||"");if(/电话销售|电商客服|业务开发|销售代表|销售专员|销售顾问|销售工程师|销售业务员|销售员|客户开发|\b(business development|telesales|sales representative|sales executive|sales specialist|sales consultant|account executive|salesperson)\b/i.test(t))return false;if(/外贸|经理|主管|总监|负责人|外销|\b(manager|director|supervisor|head|chief|lead|foreign trade|international trade)\b/i.test(t)||/财务|会计|成本|预算|审计|税务|研发|工程师|工艺|设备|质检|市场营销|人事|招聘|软件开发|\b(cost|controller|controlling|finance|financial|accountant|accounting|audit|tax|technology|technical|engineering|engineer|quality|marketing|recruiter|software|developer)\b/i.test(t))return false;if(/订单|跟单|\border\b/i.test(t))return true;if(/助理|专员|协调员|\b(assistant|specialist|coordinator|administrator|associate|clerk|representative)\b/i.test(t)&&(/SAP|ERP/i.test(t)||/供应链|supply[\s-]+chain/i.test(t)))return true;return /助理|专员|协调员|\b(assistant|specialist|coordinator|administrator|associate|clerk|representative)\b/i.test(t)&&/订单录入|订单处理|订单管理|订单跟踪|采购订单|销售订单|订单履约|订单执行|订单跟进|订单确认|库存管理|物流协调|交付跟进|供应链协调|order\s+(entry|processing|management|tracking|fulfil[l]?ment|handling|confirmation|administration|coordination)|purchase orders?|sales orders?|customer orders?|process(?:ing)? orders?|inventory management|shipment coordination|delivery coordination|SAP|ERP/i.test(description)&&(/商务|销售支持|销售助理|客户服务|采购|运营|供应链|物流|commercial|customer service|customer care|sales support|sales assistant|inside sales|purchasing|procurement|operations|sales administration|supply[\s-]+chain|logistics/i.test(t)||/\bassistant\b|助理/i.test(t))}function eligibleJob(j: {company?:string;title?:string;tags?:string[];description?:string;requirements?:string}){const tags=j.tags||[];const excludedTag=/外贸|经理|主管|总监|负责人|外销|财务|会计|成本|预算|审计|税务|研发|工程|技术|工艺|设备|质检|质量|纯销售|电话销售|业务开发|销售代表|销售顾问|销售专员|\b(manager|director|supervisor|head|chief|lead|foreign trade|international trade|finance|financial|accountant|accounting|audit|tax|engineering|engineer|technical|quality|business development|telesales|sales representative|sales executive|sales specialist|sales consultant|salesperson|sales agent|account executive)\b/i;if(tags.some(t=>excludedTag.test(t)))return false;return !/博世|bosch|阿法拉伐|alfa laval|datwyler|德特威勒|西门子|siemens|丹佛斯|danfoss|赛默飞|thermo fisher|艾默生|emerson|伊顿|eaton|捷普|jabil|应用材料|applied materials|德莎|tesa/i.test(j.company||"")&&!tags.includes("大型外企")&&!tags.includes("不推荐")&&tags.some(t=>["小众外企","外企代表处","外企办事处","本地机构"].includes(t))&&eligibleTitle(j.title,(j.description||"")+" "+(j.requirements||""))}
function isFreshVerifiedJob(j: {last_checked_at?:string}, now=Date.now()){const checked=Date.parse(j.last_checked_at||"");const age=now-checked;return Number.isFinite(checked)&&age>=0&&age<=72*60*60*1000}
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
    if (!isFreshVerifiedJob(job)) return new Response(JSON.stringify({ success: true, sent: 0, reason: "verification_expired" }), { status: 200, headers: cors });
    if (!eligibleJob(job)) return new Response(JSON.stringify({ success: true, sent: 0, reason: "excluded_by_recommendation_policy" }), { status: 200, headers: cors });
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
