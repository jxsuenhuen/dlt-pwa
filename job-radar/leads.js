/* Local lead inbox: user-provided text and links never leave the device. */
(()=>{
 const $=s=>document.querySelector(s);
 const storage="jr_private_leads_v1";
 const read=()=>{try{return JSON.parse(localStorage.getItem(storage)||"[]")}catch(_){return []}};
 const cleanUrl=v=>{try{const u=new URL(v);return u.protocol==="https:"?u.href:""}catch(_){return ""}};
 const el=(tag,text)=>{const n=document.createElement(tag);if(text)n.textContent=text;return n};
 const link=(url,label)=>{const a=el("a",label);a.href=url;a.target="_blank";a.rel="noopener noreferrer";return a};
 function render(){
   const list=$("#leadList");list.replaceChildren();
   const rows=read();if(!rows.length){list.append(el("p","尚无待核实线索。"));return}
   rows.forEach(row=>{
     const card=el("article");card.className="history-item";
     card.append(el("b",row.title||"未命名线索"),el("small",row.source+" · 待核实 · "+new Date(row.created).toLocaleDateString()));
     if(row.text){const p=el("p",row.text);p.style.whiteSpace="pre-wrap";card.append(p)}
     if(row.url)card.append(link(row.url,"打开原始信息 ↗"));
     const b=el("button","删除线索");b.type="button";b.className="ghost";b.onclick=()=>{try{localStorage.setItem(storage,JSON.stringify(read().filter(x=>x.id!==row.id)));render()}catch(e){alert("无法保存："+e.message)}};card.append(b);
     list.append(card);
   })
 }
 $("#leadForm").addEventListener("submit",e=>{
   e.preventDefault();
   const raw=$("#leadUrl").value.trim(),url=cleanUrl(raw),text=$("#leadText").value.trim(),title=$("#leadTitle").value.trim(),source=$("#leadSource").value;
   if(raw&&!url){alert("请使用有效 HTTPS 招聘链接。");return}
   if(!url&&!text){alert("请至少填写招聘链接或正文。");return}
   const rows=read();
   if(rows.some(x=>x.url===url&&x.text===text)){alert("此线索已存在。");return}
   if(rows.length>=200){alert("线索箱已满，请先清理旧线索。");return}
   try{localStorage.setItem(storage,JSON.stringify([{id:globalThis.crypto?.randomUUID?.()||Date.now()+"-"+Math.random(),title,source,url,text,created:new Date().toISOString()},...rows]));e.target.reset();render()}catch(err){alert("无法保存："+err.message)}
 });
 render();
 async function loadEmployers(){
   const target=$("#employerList");
   const urls=["./employers.json?v=20261213-1","https://raw.githubusercontent.com/jxsuenhuen/dlt-pwa/main/job-radar/employers.json"];
   let lastError="未知错误",data=null;
   for(const url of urls){
     try{
       const res=await fetch(url,{cache:"no-store",headers:{"Accept":"application/json"}});
       if(!res.ok)throw Error("HTTP "+res.status+" · "+url);
       const body=await res.text();
       try{data=JSON.parse(body)}catch(_){throw Error("返回内容不是有效 JSON · "+url)}
       if(!Array.isArray(data))throw Error("企业库格式不正确 · "+url);
       break;
     }catch(err){lastError=err&&err.message?err.message:String(err)}
   }
   if(!data){
     target.replaceChildren(el("p","企业库加载失败："+lastError+"。这不一定是本机网络问题；可先查看岗位列表，稍后重试。"));
     const retry=el("button","重新加载企业库");retry.type="button";retry.onclick=loadEmployers;target.append(retry);return;
   }
   target.replaceChildren(el("p","已收录 "+data.length+" 家企业；企业存在不代表目前招聘。"));
   for(const e of data){
     const card=el("article");card.className="history-item";
     card.append(el("b",e.name+" · "+e.country),el("small",e.local+" · "+(e.kind==="known"?"已接入指定岗位监测":"候选企业，规模及职位待核验")));
     if(cleanUrl(e.evidence))card.append(link(e.evidence,"苏州机构依据 ↗"));
     if(cleanUrl(e.careers))card.append(link(e.careers,"官方招聘页面 ↗"));
     target.append(card)
   }
 }
 loadEmployers();
})();
