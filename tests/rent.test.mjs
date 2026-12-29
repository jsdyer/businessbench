import test from 'node:test';
import assert from 'node:assert/strict';
import {rentScenario} from '../web/model.mjs';

test('already expensed rent changes profit only by its increase', () => {
  const row = {rent:76700, profit:22200};
  assert.equal(rentScenario(row,0).result,22200);
  assert.equal(rentScenario(row,20).result,6860);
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

import {leaseSummary,returnToTowns,suggestedRent,regionNotice} from '../web/rent-history.mjs';
test('annual target is subtracted once, monthly ceiling rounds down and gaps stay out',()=>{
  const rows=[
    {ed:{year:2024},model:estimate(annual,250000,40000)},
    {ed:{year:2023},model:estimate(null,250000,40000)},
    {ed:{year:2022},model:estimate({...annual,rent:[0,0,30000,0]},250000,40000)},
  ];
  assert.deepEqual(leaseSummary(rows,5000),{met:2,matched:2,monthly:3333,year:2024});
  assert.equal(leaseSummary(rows,5001).met,1);
  assert.equal(leaseSummary(rows,45001).monthly,null);
  assert.equal(leaseSummary([],0),null);
  assert.equal(leaseSummary(rows,-1),null);
});
test('return to a known employer count edition with two distinct local IDs only',()=>{
  const q=new URLSearchParams('edition=33100663&a=5915001&b=5915002&rent=98970');
  assert.deepEqual(returnToTowns(q,'7225','59'),{label:'Dec 2022',
    url:'https://coolcode.ca/mainstreetcensus/?edition=33100663&industry=7225&a=5915001&b=5915002#result'});
  assert.equal(returnToTowns(q,'722511','59'),null);
  assert.equal(returnToTowns(q,'7225','35'),null);
  q.set('edition','00000000');
  assert.equal(returnToTowns(q,'7225','59'),null);
  q.set('edition','33101176');q.set('b','5915001');
  assert.equal(returnToTowns(q,'7225','59'),null);
});

test('lease suggestions never exceed the matching year or profit target',()=>{
  // The 2019 BC computer services estimate rounds above the limit.
  const ceiling=200000*(67000+4500)/177700;
  assert.equal(suggestedRent(ceiling,0),80472);
  assert.equal(suggestedRent(ceiling,45000),35472);
  for(const goal of [0,245.92,45000,ceiling]) {
    const proposed=suggestedRent(ceiling,goal);
    assert.ok(ceiling-proposed>=goal);
    assert.ok(ceiling-(proposed+1)<goal);
  }
  for(const values of [[null,0],[0,1],[100,-1],[5000001,0],[3,NaN],[-0.1,0]])
    assert.equal(suggestedRent(...values),null);
});

test('a Canada fallback is clearly identified without echoing arbitrary inputs',()=>{
  const geos={'00':'Canada','11':'Prince Edward Island'};
  assert.match(regionNotice('11','00',geos),/Prince Edward Island.*Showing Canada/);
  assert.equal(regionNotice('11','11',geos),'');
  assert.equal(regionNotice(null,'00',geos),'');
  assert.doesNotMatch(regionNotice('arbitrary','00',geos),/arbitrary/);
});
