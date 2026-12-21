import test from "node:test";
import assert from "node:assert/strict";
import { adjust, scenario } from "../web/scenario.mjs";

test("a 10% sales reduction changes both the profit and the margin denominator", () => {
  const trial = scenario(120000, 84000, 108000, 84000);
  assert.deepEqual(trial, {
    before:36000, after:24000, margin:30, nextMargin:100 * 24000 / 108000,
    annual:-12000, monthly:-1000,
  });
});

test("sales and cost changes can move a loss to break-even or profit", () => {
  const even = scenario(50000, 53000, 52000, 52000);
  assert.equal(even.after, 0);
  assert.equal(even.nextMargin, 0);
  assert.equal(even.monthly, 250);
  const profit = scenario(50000, 53000, 52000, 51000);
  assert.equal(profit.after, 1000);
  assert.equal(profit.annual, 4000);
  assert.equal(profit.monthly, 4000 / 12);
});

test("amounts are compared in cents, and invalid trials are rejected", () => {
  assert.equal(scenario(12.32, 3.11, 12.31, 3.09).annual, .01);
  assert.equal(scenario(12.32, 3.11, 12.32, 3.11).annual, 0);
  assert.equal(scenario(200, 0, 180, 0).nextMargin, 100);
  for (const trial of [[0, 0, 1, 1], [1, -1, 1, 0], [1, 0, 0, 0], [1, 2, 3, -1],
    [1, null, 1, 0], [1, 0, NaN, 0], [1, 3, 2, Infinity], [1, 1e13, 9e13, 0]]) {
    assert.equal(scenario(...trial), null);
  }
});

test("steps stay relative to the baseline, including after a direct edit", () => {
  const first = adjust(120000, 120000, -1);
  assert.equal(adjust(120000, first, -1), 108000);
  assert.equal(adjust(120000, first, 1), 120000);
  assert.equal(adjust(100.11, 33.33, 1), 38.34);
  assert.equal(adjust(100.11, 38.34, -1), 33.33);
  assert.equal(adjust(100, 5, -1), 0);
  assert.equal(adjust(100, 4, -1), null);
  assert.equal(adjust(100, 4, 2), null);
  assert.equal(adjust(0, 0, 1), null);
});
