import { createClient } from "https://esm.sh/@supabase/supabase-js@2";
const cors = { "Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "authorization, x-client-info, apikey, content-type, x-job-radar-ingest-secret", "Access-Control-Allow-Methods": "POST, OPTIONS", "Content-Type": "application/json" };
const clean = (v: unknown, max=5000) => typeof v === "string" ? v.trim().slice(0,max) : "";
function eligibleTitle(title: unknown,description=""){const t=String(title||"");if(/电话销售|电商客服|业务开发|销售代表|销售专员|销售顾问|销售工程师|销售业务员|销售员|客户开发|\b(business development|telesales|sales representative|sales executive|sales specialist|sales consultant|account executive|salesperson)\b/i.test(t))return false;if(/外贸|经理|主管|总监|负责人|外销|\b(manager|director|supervisor|head|chief|lead|foreign trade|international trade)\b/i.test(t)||/财务|会计|成本|预算|审计|税务|研发|工程师|工艺|设备|质检|市场营销|人事|招聘|软件开发|\b(cost|controller|controlling|finance|financial|accountant|accounting|audit|tax|technology|technical|engineering|engineer|quality|marketing|recruiter|software|developer)\b/i.test(t))return false;if(/订单|跟单|\border\b/i.test(t))return true;if(/助理|专员|协调员|\b(assistant|specialist|coordinator|administrator|associate|clerk|representative)\b/i.test(t)&&(/SAP|ERP/i.test(t)||/供应链|supply[\s-]+chain/i.test(t)))return true;return /助理|专员|协调员|\b(assistant|specialist|coordinator|administrator|associate|clerk|representative)\b/i.test(t)&&/订单录入|订单处理|订单管理|订单跟踪|采购订单|销售订单|订单履约|订单执行|订单跟进|订单确认|库存管理|物流协调|交付跟进|供应链协调|order\s+(entry|processing|management|tracking|fulfil[l]?ment|handling|confirmation|administration|coordination)|purchase orders?|sales orders?|customer orders?|process(?:ing)? orders?|inventory management|shipment coordination|delivery coordination|SAP|ERP/i.test(description)&&(/商务|销售支持|销售助理|客户服务|采购|运营|供应链|物流|commercial|customer service|customer care|sales support|sales assistant|inside sales|purchasing|procurement|operations|sales administration|supply[\s-]+chain|logistics/i.test(t)||/\bassistant\b|助理/i.test(t))}function eligibleJob(j: {company?:string;title?:string;tags?:string[];description?:string;requirements?:string}){const tags=j.tags||[];const excludedTag=/外贸|经理|主管|总监|负责人|外销|财务|会计|成本|预算|审计|税务|研发|工程|技术|工艺|设备|质检|质量|纯销售|电话销售|业务开发|销售代表|销售顾问|销售专员|\b(manager|director|supervisor|head|chief|lead|foreign trade|international trade|finance|financial|accountant|accounting|audit|tax|engineering|engineer|technical|quality|business development|telesales|sales representative|sales executive|sales specialist|sales consultant|salesperson|sales agent|account executive)\b/i;if(tags.some(t=>excludedTag.test(t)))return false;return !/博世|bosch|阿法拉伐|alfa laval|datwyler|德特威勒|西门子|siemens|丹佛斯|danfoss|赛默飞|thermo fisher|艾默生|emerson|伊顿|eaton|捷普|jabil|应用材料|applied materials|德莎|tesa/i.test(j.company||"")&&!tags.includes("大型外企")&&!tags.includes("不推荐")&&tags.some(t=>["小众外企","外企代表处","外企办事处","本地机构"].includes(t))&&eligibleTitle(j.title,(j.description||"")+" "+(j.requirements||""))}
function isFreshVerifiedJob(j: {last_checked_at?:string}, now=Date.now()){const checked=Date.parse(j.last_checked_at||"");const age=now-checked;return Number.isFinite(checked)&&age>=0&&age<=72*60*60*1000}
Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response("ok", { headers: cors });
  if (req.method !== "POST") return new Response(JSON.stringify({ error: "POST required" }), { status: 405, headers: cors });
  const secret = Deno.env.get("JOB_RADAR_INGEST_SECRET");
  if (!secret || req.headers.get("x-job-radar-ingest-secret") !== secret) return new Response(JSON.stringify({ error: "Unauthorized" }), { status: 401, headers: cors });
  try {
    const b = await req.json();
    if (b?.action === "archive_recommendations") {
      const client = createClient(Deno.env.get("SUPABASE_URL")!, Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!);
      let archived=0, scanned=0;
      for(let offset=0; ; offset+=500){
        const {data: rows,error}=await client.from("job_radar_jobs").select("id,company,title,tags,description,requirements,last_checked_at").eq("status","active").eq("is_verified",true).order("id").range(offset,offset+499);
        if(error) throw error;
        for(const row of rows??[]){
          scanned++;
          if((row.tags??[]).includes("不推荐") || (eligibleJob(row) && isFreshVerifiedJob(row)))continue;
          const {error: updateError}=await client.from("job_radar_jobs").update({tags:[...(row.tags??[]),"不推荐"],updated_at:new Date().toISOString()}).eq("id",row.id);
          if(updateError)throw updateError;
          archived++;
        }
        if((rows??[]).length<500)break;
      }
      return new Response(JSON.stringify({success:true,archived,scanned}),{status:200,headers:cors});
    }
    if (b?.action === "sync_source") {
      if (b.source_scan_complete !== true || !Array.isArray(b.active_urls) || b.active_urls.length === 0) {
        return new Response(JSON.stringify({ error: "A completed non-empty source scan is required" }), { status: 400, headers: cors });
      }
      const sourceName = clean(b.source_name, 200);
      if (!sourceName) return new Response(JSON.stringify({ error: "source_name required" }), { status: 400, headers: cors });
      if (b.active_urls.some((x: unknown) => typeof x !== "string" || !/^https:\/\//i.test(x))) {
        return new Response(JSON.stringify({ error: "Every active_url must be a valid HTTPS URL; no source records were changed" }), { status: 400, headers: cors });
      }
      const urls = [...new Set(b.active_urls as string[])];
      if (urls.length === 0) return new Response(JSON.stringify({ error: "active_urls required" }), { status: 400, headers: cors });
      if (urls.length > 500) {
        return new Response(JSON.stringify({ error: "Source scan exceeds the safe 500-URL limit; no records were changed" }), { status: 413, headers: cors });
      }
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
    const tags=Array.isArray(b.tags)?b.tags.filter((x:unknown)=>typeof x==="string").slice(0,20):[];
    if(!eligibleJob({company,title,tags,description:clean(b.description,5000),requirements:clean(b.requirements,5000)})) return new Response(JSON.stringify({error:"岗位不符合职聘雷达推荐规则，已拒绝入库"}),{status:422,headers:cors});
    const is_verified=b.is_verified===true && b.status==="active";
    const row={company,title,location:clean(b.location,200),salary:clean(b.salary,100),category:clean(b.category,100),tags,description:clean(b.description,5000),requirements:clean(b.requirements,5000),published_at:/^\d{4}-\d{2}-\d{2}$/.test(clean(b.published_at,10))?b.published_at:null,source_url,apply_url:apply_url||null,source_name:clean(b.source_name,200),status:is_verified?"active":"unverified",is_verified,content_hash,last_checked_at:new Date().toISOString(),updated_at:new Date().toISOString()};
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
