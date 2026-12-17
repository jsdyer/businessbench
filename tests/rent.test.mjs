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

import {estimate} from '../web/rent-history.mjs';
const annual={
  bounds:[30000,100000,200000,350000,5000000],
  sales:[60000,150000,300000,700000],
  wages:[3000,20000,30000,120000],labour:[10000,10000,60000,60000],
  rent:[6000,15000,24000,65000],profit:[-8000,1500,30000,40000],
};
test('fixed sales select each year’s band and rent is replaced exactly once',()=>{
  const m=estimate(annual,250000,45000);
  assert.equal(m.margin,10);
  assert.equal(m.payroll,30);
  assert.equal(m.referenceRent,8);
  assert.equal(m.limit,45000);
  assert.equal(m.net,0);
  assert.equal(estimate(annual,250000,46000).net,-1000);
  assert.equal(estimate(annual,60000,0).limit,-2000);
  assert.equal(estimate({...annual,bounds:[30000,100000,260000,350000,5000000]},250000,45000).net,-17500);
});
test('rounded limits, suppression, invalid means and missing regions stay distinct',()=>{
  assert.equal(estimate(annual,100999,0).status,'boundary');
  assert.equal(estimate(null,155000,0).status,'missing');
  assert.equal(estimate(annual,29999,0).status,'invalid');
  assert.equal(estimate(annual,150000,-1).status,'invalid');
  assert.equal(estimate({...annual,rent:[0,null,0,0]},150000,0).status,'unreliable');
  assert.equal(estimate({...annual,sales:[60000,900000,0,0]},150000,0).status,'unreliable');
  assert.equal(estimate({...annual,wages:[100,null,0,0]},150000,0).payroll,null);
});
