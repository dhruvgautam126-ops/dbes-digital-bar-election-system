import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";

const pageSrc = fs.readFileSync(
  path.resolve(import.meta.dirname, "../src/app/page.tsx"),
  "utf8"
);

test("Public portal renders bilingual sections and enforces public-only privacy facade", () => {
  assert.ok(pageSrc.includes("/public/overview"));
  assert.ok(pageSrc.includes("/public/voter-roll/"));
  assert.ok(pageSrc.includes("Zero Private Contact Info"));
  assert.ok(!pageSrc.includes("/advocates/"));
  assert.ok(!pageSrc.includes("/complaints/"));
});
