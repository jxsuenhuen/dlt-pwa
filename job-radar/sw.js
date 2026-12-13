const CACHE="suzhou-job-radar-v20-pages22";
const SHELL=["./index.html","./style.css","./app.js?v=22","./config.js"];
const EXTRA=["./manifest.webmanifest?v=21","./page-180.png","./page-192.png","./page-512.png","./jobs.json","./leads.js?v=20261213-4","./employers.json"];
self.addEventListener("install",event=>event.waitUntil((async()=>{
 const c=await caches.open(CACHE);
 const request=p=>new Request(new URL(p,self.registration.scope),{cache:"reload"});
 await c.addAll(SHELL.map(request));
 await Promise.allSettled(EXTRA.map(p=>c.add(request(p))));
 await self.skipWaiting();
})()));
self.addEventListener("activate",event=>event.waitUntil((async()=>{
 await Promise.all((await caches.keys()).filter(k=>k.startsWith("suzhou-job-radar-")&&k!==CACHE).map(k=>caches.delete(k)));
 await self.clients.claim();
})()));
self.addEventListener("fetch",event=>{
 const r=event.request;
 if(r.method!=="GET"||!r.url.startsWith(self.registration.scope))return;
 const path=r.url.slice(self.registration.scope.length).split("?")[0];
 const home=r.mode==="navigate"&&["","index.html"].includes(path);
 if(!home&&![...SHELL,...EXTRA].some(p=>p.slice(2).split("?")[0]===path))return;
 event.respondWith((async()=>{
  const cache=await caches.open(CACHE);
  const key=home?"./index.html":path==="jobs.json"?"./jobs.json":r;
  let res;
  try{res=await fetch(r,{cache:"no-store"})}catch{}
  if(res?.ok){
    try{await cache.put(key,res.clone())}catch{}
    return res;
  }
  return (await cache.match(key))||res||Response.error();
 })());
});
self.addEventListener("push",e=>{let d={title:"拾页",body:"发现新的匹配岗位，点击查看。",url:"./"};try{d={...d,...e.data.json()}}catch(_){}e.waitUntil(self.registration.showNotification(d.title,{body:d.body,icon:"./page-192.png",badge:"./page-192.png",data:{url:d.url}}))});self.addEventListener("notificationclick",e=>{e.notification.close();e.waitUntil(clients.openWindow(e.notification.data?.url||"./"))});