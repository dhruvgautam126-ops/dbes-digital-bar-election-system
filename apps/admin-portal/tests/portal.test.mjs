import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";

const pageSrc = fs.readFileSync(
  path.resolve(import.meta.dirname, "../src/app/page.tsx"),
  "utf8"
);

test("Admin portal includes dual-control corrections, audit verification, and demo certification", () => {
  assert.ok(pageSrc.includes("Verify SHA-256 Audit Chain"));
  assert.ok(pageSrc.includes("Request Non-Destructive Correction"));
  assert.ok(pageSrc.includes("Approve (Dual Control)"));
  assert.ok(pageSrc.includes("Result Certification"));
  assert.ok(pageSrc.includes("Export Audit PDF"));
});
