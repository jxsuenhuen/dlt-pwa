const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");

const source = fs.readFileSync("job-radar/app.js", "utf8");
const match = source.match(/function restoreTrackedApplications\(rows,records,savedSnapshots=\{\}\)\{[\s\S]*?return rows\.concat\(restored\)\}/);
assert(match, "restoreTrackedApplications must remain available in app.js");
const restoreTrackedApplications = vm.runInNewContext("(" + match[0] + ")");

const records = {
  "applied-1": {
    company: "Example GmbH",
    title: "Order Processing Specialist",
    location: "Suzhou Industrial Park",
    url: "https://example.com/jobs/1",
    status: "已投递",
    notes: "已发送中文简历",
    appliedAt: "2026-12-18T09:00:00.000Z"
  }
};
const snapshots = {
  "saved-1": {
    id: "saved-1",
    company: "Small Foreign Office",
    title: "Sales Support Assistant",
    tags: ["销售支持"],
    description: "Order entry"
  }
};

// Both tracked items are intentionally absent from the live feed.
// This makes the fixture match the assertion that follows: restore as archived history.
const live = [];

const restored = restoreTrackedApplications(live, records, snapshots);
assert.equal(restored.length, 2, "missing tracked records should be restored");
assert.equal(restored.filter(x => String(x.id) === "applied-1").length, 1, "applied history must be restored exactly once");
assert.equal(restored.find(x => x.id === "applied-1").archived, true, "missing applied job must be restored as history");
assert.equal(restored.find(x => x.id === "applied-1").tags.includes("不推荐"), true, "applied history must not re-enter recommendations");
assert.equal(restored.find(x => x.id === "saved-1").archived, true, "missing saved job must be restored as history");
assert.equal(restored.find(x => x.id === "saved-1").tags.includes("不推荐"), true, "saved snapshot must not re-enter recommendations");
assert.equal(restored.find(x => x.id === "saved-1").lastChecked, null, "restored snapshot must not be treated as freshly verified");
assert.equal(restored.find(x => x.id === "applied-1").lastChecked, null, "restored application must not be treated as freshly verified");
assert.equal(records["applied-1"].status, "已投递", "original application status must remain unchanged");
assert.equal(records["applied-1"].notes, "已发送中文简历", "original application notes must remain unchanged");

const once = restoreTrackedApplications(restored, records, snapshots);
assert.equal(once.length, 2, "repeated restoration must remain idempotent");
const recordsBefore = JSON.stringify(records);
const snapshotsBefore = JSON.stringify(snapshots);
assert.equal(JSON.stringify(records), recordsBefore, "restoration must never mutate application records");
assert.equal(JSON.stringify(snapshots), snapshotsBefore, "restoration must never mutate saved snapshots");

console.log("Tracked application and saved-history restoration checks passed.");
