import test from 'node:test';
import assert from 'node:assert/strict';
import {rentScenario} from '../web/model.mjs';

test('already expensed rent changes profit only by its increase', () => {
  const row = {rent:76700, profit:22200};
  assert.equal(rentScenario(row,0).result,22200);
  assert.equal(rentScenario(row,30).difference,23010);
  assert.equal(rentScenario(row,30).newRent,99710);
  assert.equal(rentScenario(row,30).result,-810);
  assert.equal(rentScenario(row,30).threshold.toFixed(1),'28.9');
});

test('loss, zero rent and missing inputs stay distinct', () => {
  assert.equal(rentScenario({rent:23000,profit:-61800},-100).result,-38800);
  assert.equal(rentScenario({rent:0,profit:100},200).threshold,null);
  assert.equal(rentScenario({rent:500,profit:-100},-20).result,0);
  for(const row of [{rent:null,profit:1},{rent:10,profit:null},{rent:-1,profit:0}])
    assert.equal(rentScenario(row,30),null);
  for(const n of [-101,201,0.5,NaN])assert.equal(rentScenario({rent:100,profit:1},n),null);
});
