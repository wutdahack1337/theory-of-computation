import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { extractErrorMessage } from "../api.js";
import {
  classifyOutputCode,
  computeStepDelayMs,
  formatVnd,
  buildConfigPayload,
  summarizeSequenceSteps,
} from "../app.js";

test("frontend modules avoid innerHTML for XSS-safe DOM rendering", () => {
  for (const path of ["frontend/app.js", "frontend/graph.js"]) {
    assert.equal(fs.readFileSync(path, "utf8").includes("innerHTML"), false);
  }
});

test("classifyOutputCode and formatVnd", () => {
  assert.equal(classifyOutputCode("DISPENSE"), "ok");
  assert.equal(classifyOutputCode("COIN_ACCEPTED"), "info");
  assert.equal(classifyOutputCode("REFUNDED"), "info");
  assert.equal(classifyOutputCode("INSUFFICIENT_FUNDS"), "warn");
  assert.equal(classifyOutputCode("NO_BALANCE_TO_REFUND"), "warn");
  assert.equal(classifyOutputCode("OUT_OF_STOCK"), "error");
  assert.equal(classifyOutputCode("MAX_BALANCE_EXCEEDED"), "error");
  assert.equal(formatVnd(0), "0đ");
  assert.equal(formatVnd(15000), "15.000đ");
});

test("buildConfigPayload and summarizeSequenceSteps", () => {
  const payload = buildConfigPayload({
    max_balance: "50000",
    denominations: ["5000", 10000],
    products: [{ code: "COCA", name: " Coca ", price: "10000", stock: "3", enabled: true }],
  });
  assert.deepEqual(payload, {
    max_balance: 50000,
    denominations: [5000, 10000],
    products: [{ code: "COCA", name: "Coca", price: 10000, stock: 3, enabled: true }],
  });
  assert.deepEqual(
    summarizeSequenceSteps([
      { output: { code: "COIN_ACCEPTED" } },
      { output: { code: "OUT_OF_STOCK" } },
      { output: { code: "DISPENSE" } },
    ]),
    { total: 3, accepted: 2, warnings: 1 }
  );
});

test("extractErrorMessage handles 422 detail arrays and buildConfigPayload rejects blank/decimal numbers", () => {
  assert.equal(
    extractErrorMessage({ detail: [{ msg: "Input should be a valid integer" }] }, 422),
    "Input should be a valid integer"
  );
  assert.equal(extractErrorMessage({ detail: "Lỗi cấu hình" }, 400), "Lỗi cấu hình");

  assert.throws(() =>
    buildConfigPayload({
      max_balance: "50000",
      denominations: [5000],
      products: [{ code: "COCA", name: "Coca", price: "10000", stock: "", enabled: true }],
    })
  );
  assert.throws(() =>
    buildConfigPayload({
      max_balance: "50000",
      denominations: [5000],
      products: [{ code: "COCA", name: "Coca", price: "10000.5", stock: "3", enabled: true }],
    })
  );

  assert.equal(computeStepDelayMs(0.75), 2667);
  assert.equal(computeStepDelayMs(1), 2000);
  assert.equal(computeStepDelayMs(1.25), 1600);
  assert.equal(computeStepDelayMs(1.5), 1333);
});
