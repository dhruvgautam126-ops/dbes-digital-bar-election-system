import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";

const tokensSource = fs.readFileSync(
  path.resolve(import.meta.dirname, "../src/tokens.ts"),
  "utf8"
);
const i18nSource = fs.readFileSync(
  path.resolve(import.meta.dirname, "../src/i18n.ts"),
  "utf8"
);
const simSource = fs.readFileSync(
  path.resolve(import.meta.dirname, "../src/simulation.tsx"),
  "utf8"
);

test("STATUS_REGISTRY defines all six required advocate statuses", () => {
  for (const statusKey of [
    "submitted:",
    "under_review:",
    "verified:",
    "rejected:",
    "additional_info_required:",
    "appeal_pending:",
  ]) {
    assert.ok(tokensSource.includes(statusKey), `Missing status ${statusKey}`);
  }
});

test("Bilingual dictionary defines English and Hindi institutional demo disclaimers", () => {
  assert.ok(i18nSource.includes("DEMONSTRATION ENVIRONMENT ONLY"));
  assert.ok(i18nSource.includes("केवल प्रदर्शन परिवेश"));
});

test("SevenSeatSimulationBoard supports interactive 7-seat sandbox and 28K benchmark telemetry", () => {
  assert.ok(simSource.includes("export function SevenSeatSimulationBoard"));
  assert.ok(simSource.includes("Target Voters (4K/Seat)"));
  assert.ok(simSource.includes("Reset Sandbox to 0"));
  assert.ok(simSource.includes("Fill All 7 Seats (4,000 Each = 28K)"));
});
