const assert=require('node:assert/strict'), fs=require('node:fs'),vm=require('node:vm')
const src=fs.readFileSync(__dirname+'/app.js','utf8')
const ctx={}
vm.runInNewContext(src.slice(0,src.indexOf('async function load()')),ctx)
const now=Date.now()
const today=ctx.shDay(now)
const j={title:'制造业订单助理',tags:['小众外企'],company:'德国示例',location:'苏州工业园区',salary:'8–12K',status:'已核实在招',url:'https://example.org',date:today,lastChecked:new Date(now).toISOString()}
assert(ctx.eligibleJob(j))
for(const title of ['外贸经理','电话销售订单专员','生产操作员'])assert(!ctx.eligibleJob({...j,title}))
const assess=(patch={},r)=>ctx.assessRole({...j,...patch},r,now)
assert.equal(assess().group,'ready')
assert(assess().recent&&!assess({date:ctx.shDay(now-7*86400000)}).recent)
assert(assess().rank>assess({salary:'7-10K',location:'相城'}).rank)
for(const patch of [{url:'javascript:test'},{lastChecked:'2026-12-08'},{lastChecked:null}])assert.equal(assess(patch).group,'check')
const r={status:'已投递',appliedAt:'2026-12-04T23:00:00+08:00'}
assert.equal(assess({},r).due,'2026-12-11')
assert.equal(assess({},{...r,followDate:'2026-12-17'}).due,'2026-12-17')
assert.equal(assess({},{...r,status:'已录用'}).group,'closed')
console.log('Hunter checks passed')
