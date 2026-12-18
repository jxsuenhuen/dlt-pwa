const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");

const files = [
  "supabase/functions/ingest-job/index.ts",
  "supabase/functions/send-push/index.ts",
];

function loadPolicy(path) {
  const source = fs.readFileSync(require("node:path").join(__dirname, path), "utf8");
  const match = source.match(/function eligibleTitle[\\s\\S]*?(?=function eligibleJob)/);
  assert(match, `eligibleTitle not found in ${path}`);
  const js = match[0].replace("title: unknown", "title");
  return vm.runInNewContext(`(${js}; eligibleTitle)`);
}

for (const path of files) {
  const eligibleTitle = loadPolicy(path);
  for (const title of [
    "Business Development Assistant",
    "Telesales Representative",
    "Sales Executive",
    "Sales Specialist",
    "Account Executive",
    "Foreign Trade Manager",
    "Finance Specialist",
    "Engineering Coordinator",
  ]) {
    assert.equal(eligibleTitle(title), false, `${path}: must reject ${title}`);
  }

  assert.equal(eligibleTitle("Order Management Assistant"), true);
  assert.equal(eligibleTitle("Manufacturing Order Coordinator"), true);
  assert.equal(eligibleTitle("Sales Support Specialist", "SAP order processing"), true);
  assert.equal(eligibleTitle("Customer Service Assistant", "customer order handling"), true);
}
console.log("Edge role policy regression checks passed for ingestion and push.");
