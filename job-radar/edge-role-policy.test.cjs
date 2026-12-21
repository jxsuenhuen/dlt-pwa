const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const path = require("node:path");

const files = [
  "supabase/functions/ingest-job/index.ts",
  "supabase/functions/send-push/index.ts",
];

function loadPolicy(file) {
  const source = fs.readFileSync(path.join(__dirname, file), "utf8");
  const titleMatch = source.match(/function eligibleTitle[\s\S]*?(?=function eligibleJob)/);
  const jobMatch = source.match(/function eligibleJob\(j: \{[^}]*\}\)[\s\S]*?(?=\nDeno\.serve)/);
  const freshnessMatch = source.match(/function isFreshVerifiedJob\([\s\S]*?(?=\nDeno\.serve)/);
  assert(titleMatch, `eligibleTitle not found in ${file}`);
  assert(jobMatch, `eligibleJob not found in ${file}`);
  assert(freshnessMatch, `isFreshVerifiedJob not found in ${file}`);
  const titleFn = titleMatch[0].replace("title: unknown", "title");
  const jobFn = jobMatch[0].replace("function eligibleJob(j: {company?:string;title?:string;tags?:string[];description?:string;requirements?:string})", "function eligibleJob(j)").replace("function isFreshVerifiedJob(j: {last_checked_at?:string}, now=Date.now())", "function isFreshVerifiedJob(j, now=Date.now())");
  return vm.runInNewContext(`${titleFn}\n${jobFn}\n({eligibleTitle, eligibleJob, isFreshVerifiedJob})`);
}

for (const file of files) {
  const { eligibleTitle, eligibleJob, isFreshVerifiedJob } = loadPolicy(file);
  const now = Date.parse("2026-12-19T00:00:00Z");
  assert.equal(isFreshVerifiedJob({last_checked_at:"2026-12-18T12:00:00Z"},now),true,`${file}: recent verification should pass`);
  assert.equal(isFreshVerifiedJob({last_checked_at:"2026-12-15T00:00:00Z"},now),false,`${file}: stale verification must fail`);
  assert.equal(isFreshVerifiedJob({last_checked_at:""},now),false,`${file}: missing verification timestamp must fail`);
  assert.equal(isFreshVerifiedJob({last_checked_at:"2026-12-20T00:00:00Z"},now),false,`${file}: future verification timestamp must fail`);
  for (const title of [
    "Business Development Assistant",
    "Telesales Representative",
    "Sales Executive",
    "Sales Specialist",
    "Account Executive",
    "Foreign Trade Manager",
    "Finance Specialist",
    "Engineering Coordinator",
    "Order Management Manager",
    "Supply Chain Supervisor",
    "Customer Service Manager",
    "Order Processing Director",
    "销售主管",
    "订单总监",
    "财务订单专员",
    "Quality Engineer",
  ]) {
    assert.equal(eligibleTitle(title), false, `${file}: must reject ${title}`);
  }

  assert.equal(eligibleTitle("Order Management Assistant"), true);
  assert.equal(eligibleTitle("Manufacturing Order Coordinator"), true);
  assert.equal(eligibleTitle("Sales Support Specialist", "SAP order processing"), true);
  assert.equal(eligibleTitle("Customer Service Assistant", "customer order handling"), true);

  const approved = (overrides = {}) => ({
    company: "Verified Suzhou Representative Office",
    title: "Order Management Assistant",
    tags: ["外企代表处"],
    description: "Customer order entry and SAP processing",
    requirements: "",
    ...overrides,
  });
  assert.equal(eligibleJob(approved()), true, `${file}: verified order role should pass`);
  assert.equal(eligibleJob(approved({ tags: [] })), true, `${file}: missing employer classification must not block an otherwise eligible role`);
  assert.equal(eligibleJob(approved({ tags: ["本地机构"], title: "Sales Support Specialist", description: "SAP order processing" })), true, `${file}: verified local sales-support role should pass`);
  assert.equal(eligibleJob(approved({ tags: ["不推荐"] })), false, `${file}: archived recommendation must stay excluded`);
  assert.equal(eligibleJob(approved({ tags: ["大型外企"] })), false, `${file}: large-company tag must stay excluded`);
  for (const tag of ["外贸", "经理", "主管", "总监", "财务", "工程技术", "纯销售", "Finance", "Engineering", "Sales Manager"]) {
    assert.equal(eligibleJob(approved({ tags: ["外企代表处", tag] })), false, `${file}: excluded role tag must be rejected: ${tag}`);
  }
  assert.equal(eligibleJob(approved({ tags: ["本地机构", "销售支持"], title: "Sales Support Specialist" })), true, `${file}: sales-support tag must remain eligible`);
  assert.equal(eligibleJob(approved({ company: "Bosch Suzhou" })), false, `${file}: excluded large employer must stay excluded`);
}
const ingest = fs.readFileSync(path.join(__dirname, "supabase/functions/ingest-job/index.ts"), "utf8");
assert(ingest.includes("Source scan exceeds the safe 500-URL limit; no records were changed"), "oversized source scans must fail safely instead of silently truncating URLs");
assert(ingest.includes("Every active_url must be a valid HTTPS URL; no source records were changed"), "invalid source URLs must fail before stale records can be closed");
assert(ingest.includes("[...new Set(b.active_urls as string[])]"), "source URL list must be deduplicated before reconciliation");
assert(ingest.includes("requirements,last_checked_at"), "archive scan must read verification timestamps");
assert(ingest.includes("eligibleJob(row) && isFreshVerifiedJob(row)"), "archive scan must mark stale verified roles as not recommended");

const app = fs.readFileSync(path.join(__dirname, "app.js"), "utf8");
const appTitle = app.match(/function eligibleTitle\(title,description=""\)[\s\S]*?(?=function isFreshJob)/);
const appFresh = app.match(/function isFreshJob\(j,now=Date\.now\(\)\)[\s\S]*?(?=function eligibleJob)/);
const appJob = app.match(/function eligibleJob\(j\)[\s\S]*?(?=function isTrackedApplication)/);
assert(appTitle && appFresh && appJob, "front-end recommendation policy functions must remain testable");
const appPolicy = vm.runInNewContext(`${appTitle[0]}\n${appFresh[0]}\n${appJob[0]}\n({eligibleTitle,isFreshJob,eligibleJob})`);
const now = Date.parse("2026-12-20T12:00:00Z");
const frontEndJob = (overrides = {}) => ({
  id:"front-end-test", company:"Verified Suzhou Representative Office",
  title:"Order Management Assistant", location:"苏州工业园区",
  tags:["外企代表处"], description:"Customer order entry and SAP processing",
  requirements:"", status:"已核实在招", url:"https://careers.example.com/jobs/1",
  lastChecked:new Date(now-60*60*1000).toISOString(), ...overrides
});
for (const title of ["Foreign Trade Assistant","Order Management Manager","Supply Chain Supervisor","Finance Specialist","Engineering Coordinator","Sales Specialist","Business Development Assistant","外贸跟单专员","订单主管","财务助理","工程技术专员","销售代表"]) {
  assert.equal(appPolicy.eligibleTitle(title),false,`front end must reject ${title}`);
}
for (const title of ["Order Management Assistant","Manufacturing Order Coordinator","Sales Support Specialist","Customer Service Assistant","供应链助理","SAP专员","销售支持专员","制造业订单跟单"]) {
  assert.equal(appPolicy.eligibleTitle(title,"SAP order processing"),true,`front end must retain ${title}`);
}
assert.equal(appPolicy.eligibleJob(frontEndJob()),true,"fresh verified niche order role should be recommended");
assert.equal(appPolicy.eligibleJob(frontEndJob({tags:["外企代表处","不推荐"]})),false,"archived roles must not return to recommendations");
assert.equal(appPolicy.eligibleJob(frontEndJob({lastChecked:"2026-12-16T00:00:00Z"})),false,"stale verification must not be recommended");
assert.equal(appPolicy.eligibleJob(frontEndJob({status:"待核实"})),false,"unverified roles must not be recommended");
assert.equal(appPolicy.eligibleJob(frontEndJob({title:"Order Management Manager"})),false,"management title must be excluded");
assert.equal(appPolicy.eligibleJob(frontEndJob({tags:["外企代表处","财务"]})),false,"excluded tags must not enter front-end recommendations");
assert.equal(appPolicy.eligibleJob(frontEndJob({title:"Sales Support Specialist",description:""})),false,"sales-support title without order/customer-operation evidence must not be recommended");
console.log("Front-end recommendation parity, freshness, and archive checks passed.");

console.log("Edge role, freshness, archive, and push-policy checks passed for ingestion and push.");
