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
  const titleMatch = source.match(/function eligibleTitle[\\s\\S]*?(?=function eligibleJob)/);
  const jobMatch = source.match(/function eligibleJob\\(j: \\{[^}]*\\}\\)[\\s\\S]*?(?=\\nDeno\\.serve)/);
  assert(titleMatch, `eligibleTitle not found in ${file}`);
  assert(jobMatch, `eligibleJob not found in ${file}`);
  const titleFn = titleMatch[0].replace("title: unknown", "title");
  const jobFn = jobMatch[0].replace("function eligibleJob(j: {company?:string;title?:string;tags?:string[];description?:string;requirements?:string})", "function eligibleJob(j)");
  return vm.runInNewContext(`${titleFn}\\n${jobFn}\\n({eligibleTitle, eligibleJob})`);
}

for (const file of files) {
  const { eligibleTitle, eligibleJob } = loadPolicy(file);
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
  assert.equal(eligibleJob(approved({ tags: ["本地机构"], title: "Sales Support Specialist", description: "SAP order processing" })), true, `${file}: verified local sales-support role should pass`);
  assert.equal(eligibleJob(approved({ tags: ["不推荐"] })), false, `${file}: archived recommendation must stay excluded`);
  assert.equal(eligibleJob(approved({ tags: ["大型外企"] })), false, `${file}: large-company tag must stay excluded`);
  assert.equal(eligibleJob(approved({ company: "Bosch Suzhou" })), false, `${file}: excluded large employer must stay excluded`);
}
console.log("Edge role title and recommendation-policy regression checks passed for ingestion and push.");
