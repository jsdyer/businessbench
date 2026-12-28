import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
const read = (name) =>
  JSON.parse(
    readFileSync(new URL("../web/data/" + name + ".json", import.meta.url)),
  );
import { age, comparison, difference, ranked } from "../web/model.mjs";
const d = read("survival");
test("published percentages and duration bounds", () => {
  for (const groups of Object.values(d))
    for (const g of groups) {
      assert.match(g.source, /^https:/);
      const v = Object.values(g.series);
      for (const a of v) {
        assert.equal(a[0], 100);
        assert.equal(a.length, v[0].length);
        assert.ok(a.every((x) => x >= 0 && x <= 100));
      }
    }
  const r = comparison(
    d["2025"][0].series,
    "Goods-producing",
    "Services-producing",
  )[10];
  assert.deepEqual(r, [10, 52, 47.2]);
  assert.equal(difference(...r.slice(1)), "4.8");
  assert.equal(age("10", 7), 7);
  assert.equal(age("-1", 7), 0);
  assert.equal(d["2002 entrants"][0].series.Construction[7], 34);
});
test("a new industry participates in sorting", () =>
  assert.equal(
    ranked({ ...d["2002 entrants"][0].series, Extra: [100, 99] }, 1)[0][0],
    "Extra",
  ));
