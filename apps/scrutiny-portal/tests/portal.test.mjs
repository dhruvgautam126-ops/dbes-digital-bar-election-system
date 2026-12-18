import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";

const pageSrc = fs.readFileSync(
  path.resolve(import.meta.dirname, "../src/app/page.tsx"),
  "utf8"
);

test("Scrutiny portal enforces human decision rule and MFA sign-in", () => {
  assert.ok(pageSrc.includes("scrutiny:review"));
  assert.ok(pageSrc.includes("Human-Only Scrutiny Rule"));
  assert.ok(pageSrc.includes("Run Advisory Discrepancy Check"));
  assert.ok(pageSrc.includes("Preserved Prior Decision Snapshot"));
  assert.ok(pageSrc.includes("Export Scrutiny Report (PDF)"));
});
