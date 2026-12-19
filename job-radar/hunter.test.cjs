const assert=require('node:assert/strict'), fs=require('node:fs'),vm=require('node:vm')
const src=fs.readFileSync(__dirname+'/app.js','utf8')
const ctx={}
vm.runInNewContext(src.slice(0,src.indexOf('async function load()')),ctx)
const now=Date.now()
const today=ctx.shDay(now)
const j={title:'制造业订单助理',tags:['小众外企'],company:'德国示例',location:'苏州工业园区',salary:'8–12K',status:'已核实在招',url:'https://example.org',date:today,lastChecked:new Date(now).toISOString()}
assert(ctx.eligibleJob(j))
assert(ctx.eligibleJob({...j,tags:[]}), 'eligible order-support jobs must not be excluded solely because employer-size tags are missing')
assert(!ctx.eligibleJob({...j,tags:['大型外企']}), 'large-company tag must remain excluded from default recommendations')
assert(!ctx.eligibleJob({...j,tags:['不推荐']}), 'explicit not-recommended tag must remain excluded')
for(const title of ['外贸经理','电话销售订单专员','生产操作员','技术专员','技术支持专员','工程技术助理'])assert(!ctx.eligibleJob({...j,title}))
const assess=(patch={},r)=>ctx.assessRole({...j,...patch},r,now)
assert.equal(assess().group,'ready')
assert(assess().recent&&!assess({date:ctx.shDay(now-7*86400000)}).recent)
assert(assess().rank>assess({salary:'7-10K',location:'相城'}).rank)
for(const patch of [{url:'javascript:test'},{lastChecked:'2026-12-08'},{lastChecked:null}])assert.equal(assess(patch).group,'check')
const r={status:'已投递',appliedAt:'2026-12-04T23:00:00+08:00'}
assert.equal(assess({},r).due,'2026-12-11')
assert.equal(assess({},{...r,followDate:'2026-12-17'}).due,'2026-12-17')
assert.equal(assess({},{...r,status:'已录用'}).group,'closed')
for(const title of ['销售专员','Sales Specialist','Salesperson','Sales Agent'])assert(!ctx.eligibleJob({...j,title,description:'SAP order processing'}), 'frontend must reject pure-sales title: '+title)
assert.equal(ctx.jobLink({applyUrl:'https://company.example/apply',sourceUrl:'https://company.example/jobs',url:'https://company.example/apply'}).url,'https://company.example/apply')
assert.equal(ctx.jobLink({applyUrl:'https://company.example/apply',sourceUrl:'https://company.example/jobs',url:'https://company.example/apply'}).label,'官方投递 ↗')
assert.equal(ctx.jobLink({sourceUrl:'https://company.example/jobs',url:'https://company.example/jobs'}).url,'https://company.example/jobs')
assert.equal(ctx.jobLink({sourceUrl:'https://company.example/jobs',url:'https://company.example/jobs'}).label,'查看招聘来源 ↗')
assert.equal(ctx.jobLink({url:'https://board.example/post/1'}).url,'https://board.example/post/1')
assert.equal(ctx.jobLink({url:'https://board.example/post/1'}).label,'查看岗位来源 ↗')
assert.equal(ctx.jobLink({}),null)
const restored=ctx.restoreTrackedApplications([{id:'active-1',title:'当前岗位'}],{
  'active-1':{status:'已投递',title:'当前岗位'},
  'archived-2':{status:'已投递',company:'历史企业',title:'历史订单助理',location:'苏州工业园区',url:'https://example.org/job/2',appliedAt:'2026-12-01T09:00:00+08:00',notes:'待回访'},
  'closed-3':{status:'已录用',company:'已录用企业',title:'已录用订单专员',appliedAt:'2026-12-02T09:00:00+08:00'}
});
assert.equal(restored.length,3,'locally tracked applications missing from active API feed must be restored');
assert.equal(restored.find(x=>x.id==='archived-2').title,'历史订单助理');
assert.equal(restored.find(x=>x.id==='archived-2').status,'历史记录');
assert.equal(restored.find(x=>x.id==='archived-2').archived,true);
assert.equal(restored.find(x=>x.id==='closed-3').company,'已录用企业');
assert.equal(restored.filter(x=>x.id==='active-1').length,1,'active jobs must not be duplicated');
const savedRestored=ctx.restoreTrackedApplications([],{}, {'saved-9':{company:'收藏企业',title:'收藏的订单助理',location:'苏州工业园区',url:'https://example.org/saved',tags:['小众外企']}});
assert.equal(savedRestored.length,1,'saved jobs missing from active feed must remain visible');
assert.equal(savedRestored[0].status,'历史收藏');
assert(savedRestored[0].archived && savedRestored[0].tags.includes('不推荐'));
assert(!ctx.eligibleJob(savedRestored[0]),'restored saved job must not re-enter recommendations');


assert(ctx.matchesTrackedTab({id:"archived-2"},"applied",[],[],{"archived-2":{status:"已投递"}}),"application records must remain visible even if legacy applied ID index is missing");
assert(ctx.matchesTrackedTab({id:"9"},"saved",[9],[],{}),"saved IDs must match normalized string IDs");
assert(ctx.matchesTrackedTab({id:"legacy-1"},"applied",[],["legacy-1"],{}),"legacy applied ID index remains supported");
assert(!ctx.matchesTrackedTab({id:"untracked"},"applied",[],[],{}),"untracked jobs must not appear in applied tab");
assert(ctx.hasJobId([7],"7"),"saved IDs must normalize numeric and string forms");
assert(ctx.hasJobId(["7"],7),"numeric API IDs must match stored string IDs");
assert(!ctx.hasJobId([7],"8"),"different IDs must not match");

console.log('Hunter checks passed')
for(const title of ['外贸专员','外贸跟单经理','部门主管','运营总监','财务助理','会计专员','成本控制专员','工程师','工艺专员','质量工程师','Foreign Trade Specialist','Finance Assistant','Cost Controller','Engineering Coordinator','Quality Specialist']) {
  assert(!ctx.eligibleJob({...j,title,description:'SAP order processing'}), 'must reject excluded occupation/title: '+title)
}
for(const [title,description] of [
  ['销售支持专员','SAP订单录入、客户交付跟进'],
  ['Sales Support Specialist','SAP order processing and delivery follow-up'],
  ['Customer Service Assistant','customer order entry and shipment coordination'],
  ['Manufacturing Order Coordinator','production order tracking'],
  ['供应链助理','采购订单处理']
]) {
  assert(ctx.eligibleJob({...j,title,description}), 'must retain relevant support role: '+title)
}

for(const title of ['Account Manager','Regional Sales Manager','Order Management Manager','Supply Chain Director','Engineering Technician']) {
  assert(!ctx.eligibleJob({...j,title,description:'SAP order processing and customer coordination'}), 'must reject management/technical title: '+title)
}
assert(ctx.eligibleJob({...j,title:'Sales Order Support Specialist',description:'SAP sales order entry and delivery follow-up'}), 'must retain sales-order support, not pure sales')

const appSource=fs.readFileSync(__dirname+'/app.js','utf8')
assert(appSource.includes('!records[id]&&!eligibleJob(target||{})'), 'must block creating new applications for archived/ineligible jobs')
assert(appSource.includes('保留历史投递记录'), 'must preserve and label existing archived application records')
assert(appSource.includes('不符合推荐条件，不能新建投递'), 'must explain why archived jobs cannot start a new application')

const staleApplied={...j,lastChecked:new Date(now-5*86400000).toISOString()};
const tracked={'job-1':{status:'已投递'}};
assert(!ctx.eligibleJob(staleApplied),'stale job must not remain recommended');
assert(ctx.isTrackedApplication({...staleApplied,id:'job-1'},tracked),'stale applied job must remain in follow-up tracking');
assert(!ctx.isTrackedApplication({...staleApplied,id:'job-2'},tracked),'stale unapplied job must not enter follow-up tracking');
assert(ctx.isTrackedApplication(j,{}),'fresh eligible job remains in radar');
for(const status of ['已投递','待面试','面试中','已录用','未通过','已放弃']) { assert(ctx.isTrackedApplication({...staleApplied,id:'closed-'+status},{['closed-'+status]:{status}}), 'all historical application statuses must remain tracked: '+status) }


for(const tag of ['外贸','经理','主管','总监','财务','工程技术','纯销售','Finance','Engineering','Sales Manager']) {
  assert(!ctx.eligibleJob({...j,tags:['小众外企',tag]}), 'must reject excluded role tag: '+tag)
}
assert(ctx.eligibleJob({...j,tags:['小众外企','销售支持']}), 'sales-support tag must remain eligible')

const hunterUiSource=fs.readFileSync(__dirname+'/app.js','utf8')
assert(hunterUiSource.includes("closed:'已结束记录'"), 'closed application history must have a visible assistant tab')
assert(hunterUiSource.includes("group:r?(follow?'follow':'closed')"), 'closed application records must be routed to the closed-history tab')

const pushSource=fs.readFileSync(__dirname+'/app.js','utf8')
assert(pushSource.includes('async function enablePush()'), 'push flow must have an explicit subscription routine')
assert(pushSource.includes('reg.pushManager.subscribe({userVisibleOnly:true,applicationServerKey:key})'), 'push must create a browser PushSubscription')
assert(pushSource.includes('/functions/v1/subscribe'), 'push subscription must be persisted through the backend')
assert(pushSource.includes('$("#notifyBtn").onclick=enablePush'), 'notification control must invoke the real subscription flow')
assert(pushSource.includes('if(!res.ok)throw Error("订阅保存失败："+res.status)'), 'UI must not report subscription success when backend persistence fails')
