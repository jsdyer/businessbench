import test from "node:test";
import assert from "node:assert/strict";
import { findProfiles, inSector } from "../web/directory.mjs";

const rows = [
  { code: "722511", search: "full-service restaurants 722511", areas: { "00": 41 } },
  { code: "7225", search: "restaurants 7225", areas: { "00": 85, "59": 9 } },
  { code: "54192", search: "photographic services 54192 541920", areas: { "00": 17 } },
  { code: "44111", search: "new car dealers 44111", areas: { "00": 56, "59": 8 } },
  { code: "4591", search: "sporting goods 4591", areas: { "00": 25 } },
];

test("combined NAICS sectors include all prefixes and their own summary", () => {
  for (const code of ["31-33", "311", "321991", "33"])
    assert.ok(inSector(code, "31-33"));
  assert.ok(!inSector("44", "31-33"));
  assert.ok(!inSector("311", "32"));
  assert.equal(findProfiles(rows, "", "44-45", "00").matches.length, 2);
});

test("code priority preserves search order, including six-digit aliases", () => {
  const { exact, matches } = findProfiles(rows, "7225", "", "00");
  assert.equal(exact, rows[1]);
  assert.deepEqual(matches, [rows[0], rows[1]]);
  assert.equal(findProfiles(rows, "541920", "", "00").exact, rows[2]);
  assert.equal(findProfiles(rows, "photography", "54", "00").matches[0], rows[2]);
});

test("search only returns profiles with published benchmarks in the selected region and sector", () => {
  assert.deepEqual(findProfiles(rows, "restuants", "72", "59").matches, [rows[1]]);
  const retail = findProfiles(rows, "", "44-45", "59");
  assert.deepEqual(retail.matches, [rows[3]]);
  assert.equal(retail.coverage.get("00"), 2);
  assert.equal(retail.coverage.get("59"), 1);
  assert.deepEqual(findProfiles(rows, "722511", "", "59").matches, []);
  assert.deepEqual(findProfiles(rows, "7225", "54", "59").matches, []);
  assert.deepEqual(findProfiles(rows, "", "", "00").matches, rows);
});
