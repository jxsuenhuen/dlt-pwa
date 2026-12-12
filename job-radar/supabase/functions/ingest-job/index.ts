import { createClient } from "https://esm.sh/@supabase/supabase-js@2";
const cors = { "Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "authorization, x-client-info, apikey, content-type, x-job-radar-ingest-secret", "Access-Control-Allow-Methods": "POST, OPTIONS", "Content-Type": "application/json" };
const clean = (v: unknown, max=5000) => typeof v === "string" ? v.trim().slice(0,max) : "";
Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response("ok", { headers: cors });
  if (req.method !== "POST") return new Response(JSON.stringify({ error: "POST required" }), { status: 405, headers: cors });
  const secret = Deno.env.get("JOB_RADAR_INGEST_SECRET");
  if (!secret || req.headers.get("x-job-radar-ingest-secret") !== secret) return new Response(JSON.stringify({ error: "Unauthorized" }), { status: 401, headers: cors });
  try {
    const b = await req.json();
    if (b?.action === "sync_source") {
      if (b.source_scan_complete !== true || !Array.isArray(b.active_urls) || b.active_urls.length === 0) {
        return new Response(JSON.stringify({ error: "A completed non-empty source scan is required" }), { status: 400, headers: cors });
      }
      const sourceName = clean(b.source_name, 200);
      const urls = b.active_urls.filter((x: unknown) => typeof x === "string" && /^https:\/\//i.test(x)).slice(0, 500);
      if (!sourceName || urls.length === 0) return new Response(JSON.stringify({ error: "source_name and active_urls required" }), { status: 400, headers: cors });
      const client = createClient(Deno.env.get("SUPABASE_URL")!, Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!);
      const { data: rows, error } = await client.from("job_radar_jobs").select("id,source_url").eq("source_name", sourceName).eq("status", "active");
      if (error) throw error;
      const stale = (rows ?? []).filter((row: {id:string;source_url:string}) => !urls.includes(row.source_url)).map((row: {id:string}) => row.id);
      let closed = 0;
      if (stale.length) {
        const { error: closeError, count } = await client.from("job_radar_jobs").update({ status: "closed", is_verified: false, last_checked_at: new Date().toISOString(), updated_at: new Date().toISOString() }, { count: "exact" }).in("id", stale);
        if (closeError) throw closeError;
        closed = count ?? stale.length;
      }
      return new Response(JSON.stringify({ success: true, scanned: urls.length, closed }), { status: 200, headers: cors });
    }
    const company=clean(b.company,200), title=clean(b.title,200), source_url=clean(b.source_url,2000), apply_url=clean(b.apply_url,2000), content_hash=clean(b.content_hash,128);
    if(!company || !title || !content_hash || !/^https:\/\//i.test(source_url)) return new Response(JSON.stringify({error:"company, title, content_hash and HTTPS source_url are required"}),{status:400,headers:cors});
    if(apply_url && !/^https:\/\//i.test(apply_url)) return new Response(JSON.stringify({error:"apply_url must be HTTPS"}),{status:400,headers:cors});
    const is_verified=b.is_verified===true && b.status==="active";
    const row={company,title,location:clean(b.location,200),salary:clean(b.salary,100),category:clean(b.category,100),tags:Array.isArray(b.tags)?b.tags.filter((x:unknown)=>typeof x==="string").slice(0,20):[],description:clean(b.description,5000),requirements:clean(b.requirements,5000),published_at:/^\d{4}-\d{2}-\d{2}$/.test(clean(b.published_at,10))?b.published_at:null,source_url,apply_url:apply_url||null,source_name:clean(b.source_name,200),status:is_verified?"active":"unverified",is_verified,content_hash,last_checked_at:new Date().toISOString(),updated_at:new Date().toISOString()};
    const client=createClient(Deno.env.get("SUPABASE_URL")!,Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!);
    const {data,error}=await client.from("job_radar_jobs").upsert(row,{onConflict:"content_hash"}).select("id").single();
    if(error) throw error;
    let push={sent:0};
    if(is_verified){
      const r=await fetch(Deno.env.get("SUPABASE_URL")!+"/functions/v1/send-push",{method:"POST",headers:{"Content-Type":"application/json","x-job-radar-secret":Deno.env.get("JOB_RADAR_PUSH_SECRET")!},body:JSON.stringify({job_id:data.id})});
      if(r.ok) push=await r.json();
    }
    return new Response(JSON.stringify({success:true,job_id:data.id,push}),{status:200,headers:cors});
  } catch(e) { console.error("ingest-job failed", e); const message = e && typeof e === "object" ? JSON.stringify(e, Object.getOwnPropertyNames(e)) : String(e); return new Response(JSON.stringify({error:message}),{status:500,headers:cors}); }
});
