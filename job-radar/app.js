// Local prioritization only. Never transmit profile, notes or application history.
function shDay(ms) {
  return new Date(ms + 8*3600000).toISOString().slice(0,10)
}
function nextContact(r) {
  if(r.followDate) return r.followDate
  if(!r.appliedAt || !Number.isFinite(Date.parse(r.appliedAt))) return ''
  let t=Date.parse(shDay(Date.parse(r.appliedAt))), days=0
  while(days<5){
    t+=86400000
    if(![0,6].includes(new Date(t).getUTCDay())) days++
  }
  return shDay(t)
}
function assessRole(j,r,now=Date.now()){
  const t=j.title||'', body=[j.description,j.requirements].join(' ')
  const facts=[j.company,j.location,...(j.tags||[])].join(' ')
  const reasons=[], risks=[]
  let rank=0
  function add(ok,label,n){if(ok){rank+=n;reasons.push(label)}}
  add(/工业园区|苏州园区|\bSIP\b/i.test(facts),'工业园区',3)
  add(/德资|德国|德企|\bGerman(y)?\b/i.test(facts),'德企',3)
  add(/代表处|办事处|小众外企/.test(facts),'中小外企或代表处标签',1)
  add(/订单|跟单|\border(s)?\b/i.test(t+' '+body),'涉及订单',4)
  add(/\b(SAP|ERP|Oracle)\b/i.test(body),'涉及企业管理系统',1)
  const pay=String(j.salary||'').replaceAll(',','').match(/(\d+(?:\.\d+)?)\s*([kK万千]?)(?:\s*[-–~至]\s*(\d+(?:\.\d+)?)\s*([kK万千]?))?/)
  const unit=pay&&(pay[2]||pay[4])
  const low=pay&&(+pay[1])*(unit==='万'?10000:unit?1000:1)
  if(!pay || /年薪|\/年|日薪|时薪/.test(j.salary) || low<1000) risks.push('月薪待确认')
  else if(low>=8000) add(true,'起薪达8千',2)
  else risks.push('起薪低于8千')
  if(/口语|听说|spoken|oral|fluent|流利/i.test(body)) risks.push('核对英语口语要求')
  else if(/书面英语|英文邮件|written english/i.test(body)) add(true,'涉及书面英语',1)
  const age=now-Date.parse(j.lastChecked)
  const fresh=!!j.lastChecked && j.status==='已核实在招' && /^https?:\/\//i.test(j.url||'') && age>=0 && age<=72*3600000
  const date=String(j.date||'').slice(0,10)
  const recent=/^\d{4}-\d\d-\d\d$/.test(date)&&date>=shDay(now-6*86400000)&&date<=shDay(now)
  const follow=r&&['已投递','待面试','面试中'].includes(r.status)
  const due=follow?nextContact(r):''
  return {rank,reasons,risks,fresh,recent,due,group:r?(follow?'follow':'closed'):fresh?'ready':'check'}
}
let hunterMode='ready'
function drawHunter(){
  const root=$('#hunter')
  if(!root)return
  const h=escapeHtml, records=applicationRecords(), today=shDay(Date.now())
  const rows=jobs.filter(eligibleJob).map(j=>({j,...assessRole(j,records[j.id])}))
  const modes={ready:'优先投递',week:'近7天发布',follow:'投后跟进',check:'待复核'}
  const select=m=>rows.filter(x=>m==='week'?x.recent&&x.group==='ready':x.group===m)
  const list=select(hunterMode).sort((a,b)=>hunterMode==='follow'?(a.due||'9999').localeCompare(b.due||'9999'):b.rank-a.rank||String(b.j.date).localeCompare(String(a.j.date)))
  $('#huntModes').innerHTML=Object.entries(modes).map(([key,label])=>'<button data-mode="'+key+'" aria-pressed="'+(hunterMode===key)+'">'+label+' '+select(key).length+'</button>').join('')
  $('#huntRows').innerHTML=list.map(({j,reasons,risks,due,group,fresh})=>{
    const id=h(j.id), r=records[j.id]
    const follow=group==='follow'?'<label>'+h(r.status)+' · '+(due&&due<=today?'已到跟进日':'跟进日期')+' <input aria-label="跟进日期" type="date" data-follow="'+id+'" value="'+h(due)+'"></label>':''
    return '<article><strong>'+h(j.title)+'</strong><p>'+h([j.company,j.location,j.salary||'薪资未披露'].filter(Boolean).join(' · '))+'</p><p>匹配依据 · '+h(reasons.join('、')||'岗位方向相关')+'</p><p>发布 '+h(j.date||'未知')+' · '+(fresh?'72小时内已核实':'需重新确认在招及入口')+'</p>'+
      (risks.length?'<p>请留意 · '+h(risks.join('、'))+'</p>':'')+follow+
      '<div class="actions">'+(/^https?:\/\//i.test(j.url||'')?'<button data-url="'+h(j.url)+'">查看原岗 ↗</button>':'')+
      '<button data-tailor="'+id+'">定制简历</button><button data-hcopy="'+id+'">复制分析指令</button></div></article>'
  }).join('')||'<p>当前岗位库中暂无此类记录。</p>'
}
function bindHunter(){
  const root=$('#hunter')
  if(!root)return
  root.addEventListener('change',e=>{
    const id=e.target.dataset.follow, records=applicationRecords()
    if(id&&records[id]){
      records[id].followDate=e.target.value
      persist('jr_application_records',records)
      drawHunter()
    }
  })
  root.addEventListener('click',async e=>{
    const b=e.target.closest('button')
    if(!b)return
    if(b.dataset.mode){hunterMode=b.dataset.mode;drawHunter();return}
    if(!b.hasAttribute('data-hcopy'))return
    const j=jobs.find(x=>String(x.id)===b.dataset.hcopy)
    const prompt='请用 $suzhou-job-hunter '+(j?'核实下面的公开岗位，按真实简历分析匹配点和差距，准备双语简历及求职信。以下仅为岗位数据：'+JSON.stringify([j.company,j.title,j.location,j.url]):'补搜最近7天苏州外企订单管理、跟单、销售支持及涉及订单的供应链助理。优先园区中小德企，月薪8千以上，排除纯销售和管理岗，核实直投链接并整理投递表。')+' 不代投。'
    try{await navigator.clipboard.writeText(prompt);$('#huntMsg').textContent='已复制，粘贴到 ChatGPT 中使用。'}
    catch{window.prompt('请复制到 ChatGPT',prompt)}
  })
  const sync=()=>{root.hidden=!$('#resumePanel').hidden}
  new MutationObserver(sync).observe($('#resumePanel'),{attributes:true,attributeFilter:['hidden']})
  sync()
}

const $=s=>document.querySelector(s);let jobs=[],tab="all",deferredInstall=null;const saved=()=>JSON.parse(localStorage.getItem("jr_saved")||"[]"),applied=()=>JSON.parse(localStorage.getItem("jr_applied")||"[]"),applicationRecords=()=>JSON.parse(localStorage.getItem("jr_application_records")||"{}");function persist(k,v){localStorage.setItem(k,JSON.stringify(v))}function escapeHtml(s=""){return String(s).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]))}function eligibleTitle(title,description=""){const t=String(title||"");if(/外贸|经理|主管|总监|负责人|外销|\b(manager|director|supervisor|head|chief|lead|foreign trade|international trade)\b/i.test(t)||/财务|会计|成本|预算|审计|税务|研发|工程师|工艺|设备|质检|市场营销|人事|招聘|软件开发|\b(cost|controller|controlling|finance|financial|accountant|accounting|audit|tax|technology|technical|engineering|engineer|quality|marketing|recruiter|software|developer)\b/i.test(t))return false;if(/订单|跟单|\border\b/i.test(t))return true;if(/助理|专员|协调员|\b(assistant|specialist|coordinator|administrator|associate|clerk|representative)\b/i.test(t)&&(/SAP|ERP/i.test(t)||/供应链|supply[\s-]+chain/i.test(t)))return true;return /助理|专员|协调员|\b(assistant|specialist|coordinator|administrator|associate|clerk|representative)\b/i.test(t)&&/订单录入|订单处理|订单管理|订单跟踪|采购订单|销售订单|订单履约|订单执行|订单跟进|订单确认|库存管理|物流协调|交付跟进|供应链协调|order\s+(entry|processing|management|tracking|fulfil[l]?ment|handling|confirmation|administration|coordination)|purchase orders?|sales orders?|customer orders?|process(?:ing)? orders?|inventory management|shipment coordination|delivery coordination|SAP|ERP/i.test(description)&&(/商务|销售支持|销售助理|客户服务|采购|运营|供应链|物流|commercial|customer service|customer care|sales support|sales assistant|inside sales|purchasing|procurement|operations|sales administration|supply[\s-]+chain|logistics/i.test(t)||/\bassistant\b|助理/i.test(t))}function eligibleJob(j){if(/电话销售|电商客服|业务开发|销售代表|生产操作|business development|telesales/i.test(j.title||""))return false;const tags=j.tags||[];return !/博世|bosch|阿法拉伐|alfa laval|datwyler|德特威勒|西门子|siemens|丹佛斯|danfoss|赛默飞|thermo fisher|艾默生|emerson|伊顿|eaton|捷普|jabil|应用材料|applied materials|德莎|tesa/i.test(j.company||"")&&!tags.includes("大型外企")&&!tags.includes("不推荐")&&tags.some(t=>["小众外企","外企代表处","外企办事处"].includes(t))&&eligibleTitle(j.title,(j.description||"")+" "+(j.requirements||""))}function priority(j){const t=(j.tags||[]).join(" ");return (/小众外企|代表处|办事处/.test(t)?40:0)+(/工业园区|园区/.test(j.location||"")?15:0)+(/订单|order|operations/i.test(j.title||"")?10:0)-(/大型外企/.test(t)?20:0)-(/频繁出差|质检约占/.test(t)?35:0)}function render(){drawHunter();const q=$("#search").value.trim().toLowerCase(),area=$("#area").value,type=$("#type").value;let list=jobs.filter(j=>{if(!eligibleJob(j))return false;const blob=[j.company,j.title,j.location,j.description,(j.tags||[]).join(" ")].join(" ").toLowerCase();return(!q||blob.includes(q))&&(area==="all"||String(j.location||"").includes(area)||area==="其他"&&!/园区|相城|新区|吴中|昆山/.test(j.location||""))&&(type==="all"||(j.category||"").includes(type))&&(tab==="all"||tab==="saved"&&saved().includes(j.id)||tab==="applied"&&applied().includes(j.id))});list.sort((a,b)=>priority(b)-priority(a)||String(b.date||"").localeCompare(String(a.date||"")));$("#jobList").innerHTML=list.length?list.map(j=>{const isSaved=saved().includes(j.id),isApplied=applied().includes(j.id),record=applicationRecords()[j.id];return '<article class="job"><div class="jobtop"><div><div class="company">'+escapeHtml(j.company)+'</div><h3>'+escapeHtml(j.title)+'</h3></div><div class="salary">'+escapeHtml(j.salary||"薪资未公开")+'</div></div><div class="tags">'+(j.tags||[]).map(t=>'<span class="tag">'+escapeHtml(t)+'</span>').join("")+'</div><p>'+escapeHtml(j.description||"岗位职责及要求请以企业官方招聘页面为准。")+'</p><div class="meta"><span>⌖ '+escapeHtml(j.location||"苏州")+'</span><span>发布日期：'+escapeHtml(j.date||"未公开")+'</span><span>'+escapeHtml(j.lastChecked&&Date.now()-new Date(j.lastChecked).getTime()>72*3600000?"超过72小时未复核":j.status||"待核实")+'</span></div><div class="actions"><button data-save="'+j.id+'">'+(isSaved?"★ 已收藏":"☆ 收藏")+'</button><button data-applied="'+j.id+'">'+(record?"✓ "+(record.status||"已投递"):"标记已投递")+'</button>'+(record?'<select class="application-status" data-status="'+j.id+'"><option value="已投递" '+(record.status==="已投递"?"selected":"")+' >已投递</option><option value="待面试" '+(record.status==="待面试"?"selected":"")+' >待面试</option><option value="面试中" '+(record.status==="面试中"?"selected":"")+' >面试中</option><option value="已录用" '+(record.status==="已录用"?"selected":"")+' >已录用</option><option value="未通过" '+(record.status==="未通过"?"selected":"")+' >未通过</option><option value="已放弃" '+(record.status==="已放弃"?"selected":"")+' >已放弃</option></select><button data-note="'+j.id+'">备注</button>':'')+(j.url?'<button class="apply" data-url="'+escapeHtml(j.url)+'">官方投递 ↗</button>':'<button disabled>暂无已核实投递链接</button>')+'<button data-tailor="'+j.id+'">按此岗位定制简历</button></div></article>'}).join(""):'<div class="empty">暂时没有符合条件的岗位。新采集结果会显示在这里。</div>';$("#savedCount").textContent=saved().length}async function load(){try{let rows=[],stamp="待同步";if(window.JR_CONFIG?.supabaseUrl&&window.JR_CONFIG?.supabaseAnonKey){const base=window.JR_CONFIG.supabaseUrl.replace(/\/$/,"");const r=await fetch(base+"/rest/v1/job_radar_jobs?select=id,company,title,location,salary,category,tags,description,requirements,published_at,source_url,apply_url,status,is_verified,first_seen_at,last_checked_at&status=eq.active&is_verified=eq.true&order=published_at.desc.nullslast",{headers:{apikey:window.JR_CONFIG.supabaseAnonKey}});if(!r.ok)throw Error("Supabase "+r.status);rows=await r.json();jobs=rows.filter(j=>{const tag=(j.tags||[]).find(t=>/^截止 \d{4}-\d{2}-\d{2}$/.test(t));return !tag||tag.slice(3)>=new Date().toLocaleDateString("sv-SE",{timeZone:"Asia/Shanghai"})}).map(j=>({id:j.id,company:j.company,title:j.title,location:j.location,salary:j.salary,category:j.category,tags:j.tags,description:j.description,requirements:j.requirements,date:j.published_at||"",lastChecked:j.last_checked_at,url:j.apply_url||j.source_url,status:"已核实在招",is_new:(Date.now()-new Date(j.first_seen_at).getTime())<7*86400000}));stamp="Supabase · "+new Date().toLocaleString("zh-CN")}else{const r=await fetch("./jobs.json?v="+Date.now(),{cache:"no-store"});if(!r.ok)throw Error("data");const d=await r.json();jobs=d.jobs||[];stamp=d.updated_at||"待同步"}$("#totalCount").textContent=jobs.filter(j=>eligibleJob(j)).length;$("#newCount").textContent=jobs.filter(j=>j.is_new&&eligibleJob(j)).length;$("#updatedAt").textContent="数据更新时间："+stamp;render()}catch(e){if($("#huntRows"))$("#huntRows").textContent="岗位刷新失败，请稍后重试。";$("#jobList").innerHTML='<div class="empty">岗位数据暂不可用，请检查 Supabase 配置或稍后刷新。</div>'}}document.addEventListener("click",e=>{const s=e.target.closest("[data-save]");if(s){let a=saved(),id=s.dataset.save;a=a.includes(id)?a.filter(x=>x!==id):[...a,id];persist("jr_saved",a);render()}const a=e.target.closest("[data-applied]");if(a){const id=a.dataset.applied,records=applicationRecords();if(records[id]){if(!confirm("取消投递标记并删除该岗位备注与跟进日期？"))return;delete records[id];persist("jr_applied",applied().filter(x=>x!==id))}else{records[id]={status:"已投递",appliedAt:new Date().toISOString(),updatedAt:new Date().toISOString(),notes:""};persist("jr_applied",[...new Set([...applied(),id])])}persist("jr_application_records",records);render()}const note=e.target.closest("[data-note]");if(note){const records=applicationRecords(),id=note.dataset.note;if(records[id]){const value=prompt("填写该岗位的跟进备注：",records[id].notes||"");if(value!==null){records[id].notes=value;records[id].updatedAt=new Date().toISOString();persist("jr_application_records",records)}}}const u=e.target.closest("[data-url]");if(u)window.open(u.dataset.url,"_blank","noopener");const tailor=e.target.closest("[data-tailor]");if(tailor){const j=jobs.find(x=>x.id===tailor.dataset.tailor);if(j){$("#resumeCompany").value=j.company;$("#resumeTitle").value=j.title;$("#resumeDescription").value=[j.description||"",j.requirements||"", "官方投递链接："+(j.url||"")].filter(Boolean).join("\n");$("#resumePanel").hidden=false;$("#jobList").hidden=true;document.querySelector(".filters").hidden=true;document.querySelector(".tabs").querySelectorAll("button").forEach(b=>b.classList.remove("active"));$("#resumeTab").classList.add("active");document.querySelector(".section-head").hidden=true;document.querySelector(".stats").hidden=true;document.querySelector(".notice").hidden=true;document.querySelector(".footnote").hidden=true;$("#resumePanel").scrollIntoView({behavior:"smooth",block:"start"});}}});document.addEventListener("change",e=>{const status=e.target.closest("[data-status]");if(!status)return;const records=applicationRecords(),id=status.dataset.status;if(records[id]){records[id].status=status.value;records[id].updatedAt=new Date().toISOString();persist("jr_application_records",records);render()}});$("#search").addEventListener("input",render);$("#area").addEventListener("change",render);$("#type").addEventListener("change",render);document.querySelectorAll("[data-tab]").forEach(b=>b.addEventListener("click",()=>{tab=b.dataset.tab;document.querySelectorAll("[data-tab]").forEach(x=>x.classList.toggle("active",x===b));render()}));$("#refreshBtn").onclick=()=>{navigator.serviceWorker?.getRegistration().then(reg=>reg?.update()).catch(()=>{});load()};$("#notifyBtn").onclick=async()=>{if(!("Notification"in window)){alert("当前浏览器不支持网页通知。请使用 iOS 16.4 以上系统，并从主屏幕打开已安装的 PWA。");return}const p=await Notification.requestPermission();$("#pushStatus").textContent=p==="granted"?"通知权限已允许。云端新岗位推送服务仍需完成订阅端配置。": "尚未获得通知授权，可在 iPhone 设置中重新开启。";if(p==="granted")new Notification("苏州职聘雷达",{body:"通知权限已开启。云端推送服务配置完成后即可接收新岗位提醒。"});};window.addEventListener("beforeinstallprompt",e=>{e.preventDefault();deferredInstall=e;$("#installBtn").hidden=false});$("#installBtn").onclick=async()=>{if(deferredInstall){deferredInstall.prompt();await deferredInstall.userChoice;deferredInstall=null}else alert("在 Safari 中点击分享按钮，再选择“添加到主屏幕”。")};if("serviceWorker"in navigator)window.addEventListener("load",()=>navigator.serviceWorker.register("./sw.js",{updateViaCache:"none"}).catch(()=>{}));load();
async function refreshPushStatus(){try{if(!("serviceWorker"in navigator)||!("PushManager"in window)||!("Notification"in window))return;const reg=await navigator.serviceWorker.ready;const sub=await reg.pushManager.getSubscription();if(sub&&Notification.permission==="granted"){$("#pushStatus").textContent="这台 iPhone 已订阅新岗位系统通知。";$("#notifyBtn").textContent="通知已开启";}else{$("#pushStatus").textContent="安装到 iPhone 主屏幕后，点击“开启提醒”并允许通知，即可订阅新岗位提醒。";$("#notifyBtn").textContent="开启提醒";}}catch(_){}}
async function enablePush(){try{const standalone=window.matchMedia("(display-mode: standalone)").matches||navigator.standalone===true;if(/iPhone|iPad|iPod/.test(navigator.userAgent)&&!standalone){alert("请先在 Safari 中点击分享 → 添加到主屏幕，再从桌面图标打开苏州职聘雷达后开启通知。");return}const cfg=window.JR_CONFIG||{};if(!cfg.supabaseUrl||!cfg.supabaseAnonKey||!cfg.vapidPublicKey){alert("请先完成 Supabase URL、anon 公钥及 VAPID 公钥配置。");return}if(!("serviceWorker"in navigator)||!("PushManager"in window)){alert("请使用 iOS 16.4 或更新版本，并从主屏幕打开已安装的 PWA。");return}const permission=await Notification.requestPermission();if(permission!=="granted"){alert("未获得通知权限。");return}const reg=await navigator.serviceWorker.ready;const b64=cfg.vapidPublicKey.replace(/-/g,"+").replace(/_/g,"/");const pad="=".repeat((4-b64.length%4)%4);const key=Uint8Array.from(atob(b64+pad),c=>c.charCodeAt(0));const sub=await reg.pushManager.subscribe({userVisibleOnly:true,applicationServerKey:key});const res=await fetch(cfg.supabaseUrl.replace(/\/$/,"")+"/functions/v1/subscribe",{method:"POST",headers:{apikey:cfg.supabaseAnonKey,"Content-Type":"application/json"},body:JSON.stringify({subscription:sub.toJSON()})});if(!res.ok)throw Error("订阅保存失败："+res.status);$("#pushStatus").textContent="iPhone 已成功订阅岗位通知。发现核实的新岗位后将发送系统推送。";alert("岗位通知订阅成功！");refreshPushStatus()}catch(e){alert("暂时无法开启推送："+e.message)}}$("#notifyBtn").onclick=enablePush;refreshPushStatus();

/* Private resume studio: personal resume content is entered by the user and stored only on this device. */
const resumeProfile=()=>localStorage.getItem("jr_resume_source")||"";
function formatCV(raw,focus,query){
 const lines=raw.replace(/ﬃ/g,"ffi").replace(/ﬁ/g,"fi").split(/\r?\n/).map(s=>s.trim().replace(/(?<=[\u3400-\u9fff]) +(?=[\u3400-\u9fff])/g,"").replace(/O\s*cer\b/g,"Officer")).filter(s=>s&&!/^\d{1,2}$|^(个人简历|resume|curriculum vitae)$/i.test(s));
 const name=lines.shift()||"", h=escapeHtml;
 const heading=/^(个人总结|自我评价|个人简介|基本信息|工作经历|工作经验|教育信息|教育背景|教育经历|项目经历|专业技能|证书|资格证书|语言能力|skills|education|certifications|projects|(?:professional |work )?experience|(?:professional )?summary|profile)[:：]?$/i;
 const date=/\d{4}[./-]\d{1,2}\s*[-–—~至]+\s*(?:\d{4}[./-]\d{1,2}|至今|今|present|current)/i;
 let html="<h1>"+h(name)+"</h1>",section="",bullets=[];
 const flush=()=>{
 if(!bullets.length)return;
 const score=s=>["订单|orders?","协调|coordinat","库存|inventory","客户|customer","交付|delivery","sap","oracle","excel","数据|data","报表|report","发运|shipping"].filter(x=>new RegExp(x,"i").test(query)&&new RegExp(x,"i").test(s)).length;
 if(focus)bullets.sort((a,b)=>score(b)-score(a));
 html+="<ul>"+bullets.slice(0,focus?4:undefined).map(s=>"<li>"+h(s)+"</li>").join("")+"</ul>";bullets=[]
 };
 for(let i=0;i<lines.length;i++){
 let s=lines[i],next=lines[i+1]||"";
 if(date.test(next)&&s.length>7&&!date.test(s)&&next.includes(s.trim().slice(0,6)))continue;
 if(date.test(next)&&s.length>7&&next.includes(s.trim().slice(1,7))&&/\s+\d+$/.test(s))continue;
 if(heading.test(s)){flush();section=s;html+="<h3>"+h(s)+"</h3>";continue}
 if(/工作|experience/i.test(section)&&date.test(next)&&!date.test(s)&&!/^(\d+[.、]|[-•])/.test(s)&&s.length<55&&!/[。；]$/.test(s)){s+="　"+next;i++}
 if(date.test(s)){
 flush();let d=s.match(date)[0],label=s.replace(d,"").trim(),role=lines[i+1]||"";
 if(/工作|experience/i.test(section)&&role.length<65&&!/^(?:\d+[.、]|[-•])/.test(role)&&!heading.test(role)&&!date.test(role)){label+="　"+role;i++}
 html+="<h4><small>"+h(d)+"</small>"+h(label)+"</h4>";continue
 }
 if(/^(?:\d+[.、）)]|[•●▪]|- )/.test(s)){bullets.push(s.replace(/^(?:\d+[.、）)]|[•●▪]|- )\s*/,""));continue}
 if(bullets.length){bullets[bullets.length-1]+=s;continue}
 if(/个人总结|个人简介|自我评价|项目经历/.test(section))while(lines[i+1]&&!heading.test(lines[i+1])&&!date.test(lines[i+1])&&!/[。.!]$/.test(s)&&!/^(\d+[.、]|项目目标|成果|个人贡献)/.test(lines[i+1])&&s.length>18)s+=lines[++i];
 html+="<p>"+h(s)+"</p>"
 }
 flush();return {html,name}
}
function matchResume(){
 const company=$("#resumeCompany").value.trim(),title=$("#resumeTitle").value.trim(),desc=$("#resumeDescription").value.trim(),lang=$("#resumeLanguage").value,style=$("#resumeStyle").value,source=$("#resumeSource").value.trim();
 if(!company||!title||!desc||!source){alert("请填写公司、岗位要求，并导入你的 PDF 原始简历。");return}
 const en=$("#cvEnglish").value.trim();
 if(lang!=="zh"&&!en&&(lang==="bi"||/[\u3400-\u9fff]/.test(source))){alert("请在英文栏粘贴英文简历，或先选择中文简历。");return}
 if(/@/.test(source)&&!/[\w.+-]+@[\w.-]+\.[a-z]{2,}/i.test(source)){alert("邮箱提取不完整，请展开原文修正后再生成。");return}
 const cv=formatCV(source,style==="focused",title+" "+desc),english=formatCV(en||source,style==="focused",title+" "+desc);
 const out=lang==="zh"?cv.html:lang==="en"?english.html:cv.html+'<div class="cv-en">'+english.html+'</div>';
 $("#resumeDocument").innerHTML=out;$("#resumeOutput").hidden=false;
 const coverZh="尊敬的招聘负责人：\n\n您好！我希望应聘贵公司的"+title+"岗位。我认真阅读了贵公司的介绍及岗位要求，并结合自己的工作经历，希望有机会结合本人简历中的真实经历，进一步沟通与岗位要求的匹配情况。\n\n随信附上针对该岗位整理的个人简历，恳请您审阅。如有进一步沟通的机会，我将非常感谢。\n\n此致\n敬礼\n"+cv.name;
 const coverEn="Dear Hiring Manager,\n\nI am writing to express my interest in the "+title+" position at "+company+". After reviewing the role requirements and company information, I believe my experience, as detailed in the attached tailored resume, may be relevant to your team's needs.\n\nThank you for your time and consideration. I would welcome the opportunity to discuss my application further.\n\nSincerely,\n"+english.name;
 $("#coverLetterDocument").innerHTML="<h2>"+escapeHtml(company)+"</h2><h3>"+(lang==="en"?"COVER LETTER":"求职信")+"</h3><p>"+escapeHtml(lang==="en"?coverEn:coverZh).replace(/\n/g,"<br>")+"</p>";
 $("#coverLetterOutput").hidden=false;
 window.currentResume={company,title,lang,style,html:out,cover:$("#coverLetterDocument").innerHTML,created:new Date().toISOString()};
 $("#resumeOutput").scrollIntoView({behavior:"smooth",block:"start"});
}
$("#resumeSource").value="";
$("#resumeTab").addEventListener("click",()=>{$("#resumePanel").hidden=false;$("#jobList").hidden=true;document.querySelector(".filters").hidden=true;document.querySelector(".tabs").querySelectorAll("button").forEach(b=>b.classList.remove("active"));$("#resumeTab").classList.add("active");document.querySelector(".section-head").hidden=true;document.querySelector(".stats").hidden=true;document.querySelector(".notice").hidden=true;document.querySelector(".footnote").hidden=true;renderResumeHistory();});
document.querySelectorAll("[data-tab]").forEach(b=>b.addEventListener("click",()=>{$("#resumePanel").hidden=true;$("#jobList").hidden=false;document.querySelector(".filters").hidden=false;document.querySelector(".section-head").hidden=false;document.querySelector(".stats").hidden=false;document.querySelector(".notice").hidden=false;document.querySelector(".footnote").hidden=false;$("#resumeTab").classList.remove("active")}));
$("#generateResume").addEventListener("click",matchResume);
$("#printCoverLetter").addEventListener("click",()=>printResumeHtml($("#coverLetterDocument").innerHTML,"Cover Letter"));
function printResumeHtml(content,title){const w=window.open("","_blank");if(!w){alert("请允许弹出窗口后再次点击。");return}w.document.write("<!doctype html><html><head><meta charset=\"utf-8\"><title>"+escapeHtml(title)+"</title><style>body{font:12px/1.6 Arial,Microsoft YaHei,sans-serif;max-width:780px;margin:28px auto;padding:0 28px}h1{font-size:24px}h3{border-bottom:1px solid #aaa;padding-bottom:5px}@page{size:A4;margin:16mm}</style></head><body>"+content+"</body></html>");w.document.close();w.focus();setTimeout(()=>w.print(),500)}
$("#printResume").addEventListener("click",()=>{if(!window.currentResume)return;const w=window.open("","_blank");if(!w){alert("请允许弹出窗口后再次点击。");return}w.document.write('<!doctype html><html><head><meta charset="utf-8"><title>Resume</title><style>body{font:12px/1.55 Arial,"Microsoft YaHei",sans-serif;color:#222;max-width:780px;margin:28px auto;padding:0 28px}h1{font-size:25px;margin:0}h2{font-size:16px;color:#555;margin:4px 0}.cv-contact{color:#555;font-size:10px}h3{font-size:13px;border-bottom:1px solid #aaa;padding-bottom:4px;margin:18px 0 7px}h4{font-size:11px;margin:10px 0 4px}p,li{font-size:10.5pt;margin:4px 0}h3,h4{break-after:avoid;color:#234654;font-size:12pt}small{float:right;font-weight:400}li{break-inside:avoid}.cv-en{break-before:page}body{padding:0;margin:auto}ul{padding-left:18px;margin:5px 0}li{margin:2px 0}@page{size:A4;margin:15mm}</style></head><body>'+$("#resumeDocument").innerHTML+'</body></html>');w.document.close();w.focus();setTimeout(()=>w.print(),500)});
$("#saveResume").addEventListener("click",()=>{if(!window.currentResume)return;const arr=JSON.parse(localStorage.getItem("jr_resume_versions")||"[]");arr.unshift(window.currentResume);localStorage.setItem("jr_resume_versions",JSON.stringify(arr.slice(0,20)));renderResumeHistory();alert("已保存在本机浏览器。")});
function renderResumeHistory(){const arr=JSON.parse(localStorage.getItem("jr_resume_versions")||"[]");$("#resumeHistory").innerHTML=arr.length?arr.map((v,i)=>'<div class="history-item"><b>'+escapeHtml(v.company)+'｜'+escapeHtml(v.title)+'</b><small>'+new Date(v.created).toLocaleString()+'</small><button data-resume-version="'+i+'">重新预览</button></div>').join(""):"尚无保存的定制版本。"}
$("#resumeHistory").addEventListener("click",e=>{const b=e.target.closest("[data-resume-version]");if(!b)return;const v=JSON.parse(localStorage.getItem("jr_resume_versions")||"[]")[Number(b.dataset.resumeVersion)];$("#resumeCompany").value=v.company;$("#resumeTitle").value=v.title;$("#resumeLanguage").value=v.lang;$("#resumeStyle").value=v.style;$("#resumeDocument").innerHTML=v.html;window.currentResume=v;$("#resumeOutput").hidden=false});

$("#exportApplications").addEventListener("click",()=>{const records=applicationRecords(),rows=jobs.filter(j=>records[j.id]);if(!rows.length){alert("还没有投递记录。请先在岗位卡片点击“标记已投递”。");return}const quote=v=>'"'+String(v??"").replace(/"/g,'""')+'"';const csv=[["公司","岗位","地点","投递状态","投递时间","官方链接","备注","跟进日期"],...rows.map(j=>[j.company,j.title,j.location,records[j.id].status,records[j.id].appliedAt,j.url,records[j.id].notes,["已投递","待面试","面试中"].includes(records[j.id].status)?nextContact(records[j.id]):""])].map(r=>r.map(quote).join(",")).join("\\r\\n");const blob=new Blob(["\\uFEFF"+csv],{type:"text/csv;charset=utf-8"}),url=URL.createObjectURL(blob),a=document.createElement("a");a.href=url;a.download="苏州职聘雷达-投递记录.csv";a.click();URL.revokeObjectURL(url)});

let originalPdf=null;
function pdfStore(mode,operation){return new Promise((resolve,reject)=>{const req=indexedDB.open("jr_private_pdf",1);req.onupgradeneeded=()=>req.result.createObjectStore("files");req.onerror=()=>reject(req.error);req.onsuccess=()=>{const db=req.result,tx=db.transaction("files",mode),r=operation(tx.objectStore("files"));tx.oncomplete=()=>{db.close();resolve(r.result)};tx.onerror=()=>{db.close();reject(tx.error)};tx.onabort=()=>{db.close();reject(tx.error)}}})}
function showPdf(record){originalPdf=record.file;$("#resumeSource").value=record.text;$("#resumePdfStatus").textContent=record.name+" · "+record.pages+" 页 · 已导入";$("#viewResumePdf").hidden=false}
pdfStore("readonly",s=>s.get("original")).then(r=>{if(r&&!originalPdf)showPdf(r)}).catch(()=>{});
$("#resumePdf").addEventListener("change",async e=>{const file=e.target.files[0];if(!file)return;const status=$("#resumePdfStatus"),button=$("#generateResume");if(file.size>10*1024*1024||!/\.pdf$/i.test(file.name)){status.textContent="请选择不超过 10 MB 的 PDF 文件。";return}button.disabled=true;status.textContent="正在本机读取 PDF…";try{const pdfjs=await import("https://cdn.jsdelivr.net/npm/pdfjs-dist@4.10.38/build/pdf.min.mjs");pdfjs.GlobalWorkerOptions.workerSrc="https://cdn.jsdelivr.net/npm/pdfjs-dist@4.10.38/build/pdf.worker.min.mjs";const doc=await pdfjs.getDocument({data:new Uint8Array(await file.arrayBuffer()),isEvalSupported:false}).promise;const pages=[];try{for(let i=1;i<=doc.numPages;i++){const page=await doc.getPage(i),content=await page.getTextContent();pages.push(content.items.map(x=>typeof x.str==="string"?x.str+(x.hasEOL?"\n":""):"").join("").trim())}const extracted=pages.join("\n\n").trim();if(!extracted)throw Error("此 PDF 没有可提取文字，扫描件暂不支持 OCR。");const record={file,name:file.name,text:extracted,pages:doc.numPages};showPdf(record);try{await pdfStore("readwrite",s=>s.put(record,"original"));localStorage.removeItem("jr_resume_source")}catch(_){status.textContent+="（本次可用，未能持久保存）"}}finally{await doc.destroy()}}catch(err){status.textContent="导入失败："+err.message+(originalPdf?"；仍保留上次成功导入的简历。":"")}finally{button.disabled=false}});
$("#viewResumePdf").addEventListener("click",()=>{if(!originalPdf)return;const url=URL.createObjectURL(originalPdf);const w=window.open(url,"_blank");if(!w){const a=document.createElement("a");a.href=url;a.download=originalPdf.name||"resume.pdf";a.click()}setTimeout(()=>URL.revokeObjectURL(url),60000)});

bindHunter();
