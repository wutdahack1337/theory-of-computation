import test from "node:test";
import assert from "node:assert/strict";

import {
  computeNodePositions,
  computeSelfLoopGeometry,
  filterGraphEdges,
  parseSequenceInput,
} from "../graph.js";

test("computeNodePositions handles 5, 11, and 21 states without overlap", () => {
  const width = 620;
  const height = 380;

  for (const count of [5, 11, 21]) {
    const states = Array.from({ length: count }, (_, i) => `${i * 5}k`);
    const pos = computeNodePositions(states, width, height);
    assert.equal(Object.keys(pos).length, count);

    for (const s of states) {
      assert.ok(pos[s].x >= 30 && pos[s].x <= width - 30, `x out of bounds for ${s}`);
      assert.ok(pos[s].y >= 30 && pos[s].y <= height - 30, `y out of bounds for ${s}`);
    }

    for (let i = 0; i < states.length; i++) {
      for (let j = i + 1; j < states.length; j++) {
        const a = pos[states[i]];
        const b = pos[states[j]];
        const dist = Math.hypot(a.x - b.x, a.y - b.y);
        assert.ok(dist >= 36, `states ${states[i]} and ${states[j]} too close: ${dist}`);
      }
    }
  }
});

test("filterGraphEdges supports compact, by_symbol, and all modes", () => {
  const tableData = {
    states: ["0k", "5k", "10k"],
    alphabet: ["COIN_5K", "BUY_COCA", "REFUND"],
    initial_state: "0k",
    current_state: "10k",
    rows: [
      {
        state: "0k",
        is_start: true,
        is_current: false,
        cells: {
          COIN_5K: { next_state: "5k", output: { code: "COIN_ACCEPTED" } },
          BUY_COCA: { next_state: "0k", output: { code: "INSUFFICIENT_FUNDS" } },
          REFUND: { next_state: "0k", output: { code: "NO_BALANCE_TO_REFUND" } },
        },
      },
      {
        state: "5k",
        is_start: false,
        is_current: false,
        cells: {
          COIN_5K: { next_state: "10k", output: { code: "COIN_ACCEPTED" } },
          BUY_COCA: { next_state: "5k", output: { code: "INSUFFICIENT_FUNDS" } },
          REFUND: { next_state: "0k", output: { code: "REFUNDED" } },
        },
      },
      {
        state: "10k",
        is_start: false,
        is_current: true,
        cells: {
          COIN_5K: { next_state: "10k", output: { code: "MAX_BALANCE_EXCEEDED" } },
          BUY_COCA: { next_state: "10k", output: { code: "OUT_OF_STOCK" } },
          REFUND: { next_state: "0k", output: { code: "REFUNDED" } },
        },
      },
    ],
  };

  const lastStep = {
    prev_state: "10k",
    symbol: "BUY_COCA",
    next_state: "10k",
    output: { code: "OUT_OF_STOCK" },
  };

  const compact = filterGraphEdges(tableData, "compact", "COIN_5K", lastStep);
  assert.ok(compact.some((e) => e.from === "10k" && e.to === "10k" && e.symbol === "BUY_COCA" && e.isLast));
  assert.ok(compact.some((e) => e.from === "10k" && e.to === "0k" && e.symbol === "REFUND"));
  assert.ok(compact.some((e) => e.from === "0k" && e.to === "5k" && e.symbol === "COIN_5K"));
  // Không trùng lặp cùng (from, symbol)
  const keys = new Set(compact.map((e) => `${e.from}|${e.symbol}`));
  assert.equal(keys.size, compact.length);

  const bySym = filterGraphEdges(tableData, "by_symbol", "COIN_5K", lastStep);
  assert.equal(bySym.length, 3);
  assert.ok(bySym.every((e) => e.symbol === "COIN_5K"));

  const all = filterGraphEdges(tableData, "all", "", lastStep);
  assert.equal(all.length, 9);
});

test("parseSequenceInput normalizes separators and handles empty input", () => {
  assert.deepEqual(parseSequenceInput("coin_10k, buy_coca\n refund "), [
    "COIN_10K",
    "BUY_COCA",
    "REFUND",
  ]);
  assert.deepEqual(parseSequenceInput("   \n , \t "), []);
});

test("computeSelfLoopGeometry keeps arrowhead outside node circle and label inside viewBox", () => {
  const width = 620;
  const height = 380;
  for (const count of [5, 11, 21]) {
    const states = Array.from({ length: count }, (_, i) => `${i * 5}k`);
    const pos = computeNodePositions(states, width, height);
    const nodeRadius = count > 13 ? 16 : 21;
    for (const s of states) {
      const g = computeSelfLoopGeometry(pos[s], nodeRadius, width, height);
      const endDist = Math.hypot(g.eX - pos[s].x, g.eY - pos[s].y);
      assert.ok(endDist >= nodeRadius + 2, `arrowhead occluded for ${s}: ${endDist}`);
      assert.ok(g.labelX >= 40 && g.labelX <= width - 40, `labelX clipped for ${s}: ${g.labelX}`);
      assert.ok(g.labelY >= 12 && g.labelY <= height - 8, `labelY clipped for ${s}: ${g.labelY}`);
    }
  }
});
