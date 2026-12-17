import test from "node:test";
import assert from "node:assert/strict";
import { perHundred, industryGap, amount, comparison, marginScale, matching, money, pct } from "../web/model.mjs";

test("personal margin compares with the ratio of peer means", () => {
  const peer = { mean: [100000, 79000, 20000] };
  assert.deepEqual(comparison(120000, 84000, peer), {
    margin: 30,
    diff: 10,
    outside: false,
  });
  assert.deepEqual(comparison(30000, 33000, peer), {
    margin: -10,
    diff: -30,
    outside: false,
  });
  assert.equal(comparison(5000001, 0, peer).outside, true);
});
test("retains true zero and missing margins as distinct", () => {
  assert.equal(
    comparison(25000, 25000, { mean: [50000, 50000, null] }).diff,
    null,
  );
  assert.equal(comparison(35000, 35000, { mean: [50000, 50000, 0] }).diff, 0);
  for (const values of [
    [0, 2],
    [-20, 5],
    [10, -1],
    [NaN, 2],
    [10, Infinity],
  ]) {
    assert.equal(comparison(...values, { mean: [100, 100, 0] }), null);
  }
  assert.equal(pct(0), "0.0%");
  assert.equal(money(null), "Unavailable");
});
test("finds complete and equivalent industry codes or multiple search terms", () => {
  const firms = [
    { code: "54192", name: "Photographic services", aliases: ["541920"] },
    { code: "12345", name: "Other services", aliases: [] },
  ];
  for (const query of ["541920", "SERVICES photo"])
    assert.deepEqual(matching(firms, query), [firms[0]]);
  assert.deepEqual(matching(firms, "unlisted"), []);
});

test("an exact industry code beats a longer prefix match", () => {
  const rows = ["722511","722512","7225"].map(code => ({code,name:"Restaurants",aliases:[]}));
  assert.equal(matching(rows,"7225")[0].code,"7225");
  assert.equal(rows[0].code,"722511");
});
test("accepts pasted dollar amounts and rejects ambiguous or malformed values", () => {
  for (const input of ["$120,000.50"," CAD $120 000.50 ","120000.5","120\u202f000.50"])
    assert.equal(amount(input),120000.5);
  assert.equal(amount(".75"),0.75);
  assert.equal(amount("0"),0);
  for (const input of ["", "1,23","1,200,00","2.999","1e4","1 23","-4","$","Infinity"])
    assert.ok(Number.isNaN(amount(input)),input);
});

test("margin chart shares zero, labels losses and omits missing benchmarks", () => {
  assert.deepEqual(marginScale(-10, 30), {
    zero:25, bars:[{start:0,width:25},{start:25,width:75}],
  });
  assert.deepEqual(marginScale(0, null), {zero:0,bars:[{start:0,width:0},null]});
  assert.equal(marginScale(-10, -20).zero,100);
});

import { gapText } from "../web/model.mjs";
test("regional comparison handles loss, ties, missing estimates and quality flags", () => {
  assert.match(gapText(-2, 4, true), /6.0 percentage points below.*grade E/);
  assert.match(gapText(1.01, 1, false), /less than 0.1 percentage points above/);
  assert.match(gapText(0, 0, false), /same net margin/);
  assert.match(gapText(null, 2, false), /needs published/);
});

test("finds restaurant spellings, service types and photography", () => {
  const rows = [
    {code:"7225",name:"Full-service restaurants and limited-service eating places",aliases:[]},
    {code:"722511",name:"Full-service restaurants",aliases:[]},
    {code:"722512",name:"Limited-service eating places",aliases:[]},
    {code:"54192",name:"Photographic services",aliases:[]},
  ];
  assert.deepEqual(matching(rows,"restuants").map(r=>r.code),["7225","722511","722512"]);
  assert.equal(matching(rows,"full service restuants")[0].code,"722511");
  assert.equal(matching(rows,"fast food")[0].code,"722512");
  assert.equal(matching(rows,"photography")[0].code,"54192");
});

test("industry comparisons keep losses, zeros, missing inputs and grade E distinct",()=>{
  const row=(profit,quality="B")=>({mean:[1000,900,profit],q:["A","B",quality]});
  assert.deepEqual(perHundred(row(-10,"E")),{value:-1,caution:true});
  assert.deepEqual(perHundred(row(0)),{value:0,caution:false});
  assert.equal(perHundred(row(null)),null);
  assert.equal(perHundred(),null);
  assert.match(industryGap(row(0),row(-10,"E")),/higher by \$1.00.*caution/);
  assert.match(industryGap(row(5),undefined),/needs published/);
});

import {expenseInputs, marginDrivers} from "../web/model.mjs";
test("cost splits distinguish empty, zero and inferred figures and reconcile cents", () => {
  assert.deepEqual(expenseInputs({total:"0"}), {total:0});
  assert.deepEqual(expenseInputs({total:"0.30", sales:"0.10", operating:"0.20"}), {
    total:.3, sales:.1, operating:.2, rent:null, derived:""
  });
  assert.equal(expenseInputs({total:"$84,000", operating:"54 000"}).sales, 30000);
  assert.equal(expenseInputs({total:"84,000", sales:"0"}).operating, 84000);
  assert.equal(expenseInputs({operating:"54,000", sales:"30000", rent:"12000"}).total, 84000);
  for(const inputs of [
    {total:"20", sales:"12", operating:"10"}, {total:"20", rent:"5"},
    {total:"20", operating:"21"}, {total:"20", sales:"10", rent:"11"},
    {total:"20", sales:"-5"}, {operating:"12"}, {sales:"X", operating:"0"}
  ]) assert.ok(expenseInputs(inputs).error);
});
test("cost mix explains equal margins without counting rent or rounding twice", () => {
  const peer = {mean:[1000,801,200,350,451,100],q:["A","A","C","B","D","E"]};
  const a = expenseInputs({sales:"30000", operating:"54000", rent:"12000"});
  const b = expenseInputs({sales:"36000", operating:"48000", rent:"8000"});
  const x = marginDrivers(120000,a,peer), y = marginDrivers(120000,b,peer);
  assert.equal(x.gap,10);assert.equal(x.gap,y.gap);
  assert.equal(x.goods.effect-y.goods.effect,5);
  assert.equal(y.overhead.effect-x.overhead.effect,5);
  assert.equal(x.lease.personal,10);assert.equal(x.lease.caution,true);assert.equal(x.caution,false);
  assert.ok(Math.abs(x.residual + .1)<1e-10);
  for(const d of [x,y])assert.ok(Math.abs(d.goods.effect+d.overhead.effect+d.residual-d.gap)<1e-10);
  assert.equal(marginDrivers(120000,expenseInputs({total:"84000"}),peer),null);
  peer.mean[4]=null;
  const z=marginDrivers(120000,a,peer);
  assert.equal(z.overhead.effect,null);assert.equal(z.residual,null);assert.equal(z.gap,10);
  peer.q[0]="E";
  const weak=marginDrivers(120000,a,peer);
  assert.ok(weak.caution && weak.goods.caution && weak.lease.caution);
  peer.mean[0]=0;
  assert.equal(marginDrivers(120000,a,peer).gap,null);
});

import { overallExplanation, sizeGroups, sizeMatch, sizeExplanation } from "../web/model.mjs";

const peers = sizeGroups({
  revenue_edges:[30000,258000,542000,1104000,5000000],
  quartiles:[135800,387000,781400,2092600],
  quartile_profits:[-13000,-6000,14600,90600]
});
test("size comparisons use published ranges and signed profit, not nearest mean revenue", () => {
  const match = sizeMatch(peers, 120000);
  assert.equal(match.index, 0);
  assert.equal(sizeMatch(peers, 260000).index, 1);
  assert.equal(match.group.margin, -1300000/135800);
  assert.match(sizeExplanation(match), /-9.6%/);
  assert.match(sizeExplanation(match,-100/12), /1.2 percentage points above/);
  assert.match(sizeExplanation(match,-12), /2.4 percentage points below/);
  assert.match(sizeExplanation(match,match.group.margin), /within/);
  assert.equal(sizeMatch(peers,30000).index,0);
  assert.equal(sizeMatch(peers,5000000).index,3);
});

test("avoid a false match at rounded interior cutoffs and outside the range", () => {
  for (const n of [257999.99,258000,258999,542000,1104000])
    assert.equal(sizeMatch(peers,n).status, "boundary");
  assert.equal(sizeMatch(peers,259000).index,1);
  for (const n of [0,NaN,29999.99,5000000.01])
    assert.equal(sizeMatch(peers,n).status, "outside");
});

test("missing limits, profit, or revenue stay unavailable but zero profit survives", () => {
  const groups = sizeGroups({
    revenue_edges:[30000,null,542000,1104000,5000000],
    quartiles:[null,387000,781400,2092600],
    quartile_profits:[-13000,0,null,0]
  });
  assert.equal(sizeMatch(groups,100000).status,"missing");
  assert.equal(groups[0].margin,null);
  assert.equal(groups[1].range,null);
  assert.match(sizeExplanation(sizeMatch(groups,850000)),/unavailable/);
  assert.equal(sizeMatch(groups,2000000).group.margin,0);
  const scale = marginScale(...groups.map(g=>g.margin));
  assert.equal(scale.bars.length,4);
  assert.equal(scale.bars[0],null);
  assert.equal(scale.bars[3].width,0);
});

import {annualComparison, containsIndustry} from "../web/model.mjs";

test("revenue-matched annual illustration compares like sales, including losses and actual zeros", () => {
  const matched = margin => ({status:"inside",group:{margin}});
  assert.deepEqual(annualComparison(120000,84000,matched(-100*14600/174200)),
    {actual:36000,scaled:-10057.41,delta:46057.41});
  assert.deepEqual(annualComparison(120000,130000,matched(0)),{actual:-10000,scaled:0,delta:-10000});
  assert.deepEqual(annualComparison(100000.55, 95000.05, matched(10)),{actual:5000.5,scaled:10000.06,delta:-4999.56});
  for (const status of ["boundary","outside","missing"]) {
    assert.equal(annualComparison(120000,84000,{status}),null);
  }
  assert.equal(annualComparison(120000,84000,matched(null)),null);
  assert.equal(annualComparison(0,0,matched(10)),null);
  assert.equal(annualComparison(90000,NaN,matched(10)),null);
});

test("broad NAICS groups can include narrower groups and combined sectors", () => {
  assert.equal(containsIndustry("7225","722511"),true);
  assert.equal(containsIndustry("722512","722511"),false);
  assert.equal(containsIndustry("31-33","3211"),true);
  assert.equal(containsIndustry("31-33","4111"),false);
  assert.equal(containsIndustry("54","54"),false);
});

test("plain-language searches surface official industry names", () => {
  const sample = [{code:"23821",name:"Electrical contractors",aliases:["238210"]}];
  assert.deepEqual(matching(sample,"electrician"),sample);
  assert.deepEqual(matching(sample,"electricians 238210"),sample);
});

test("the headline and the dollar illustration use the same revenue group", () => {
  const matched = {status:"inside",group:{range:"$30,000–$327,000",margin:-100*14600/174200}};
  assert.match(sizeExplanation(matched,30), /38.4 percentage points above your revenue group/);
  assert.equal(annualComparison(120000,84000,matched).delta,46057.41);
  assert.match(overallExplanation(27,true),/27.0 percentage points above the benchmark for all sizes.*grade E/);
  assert.match(overallExplanation(null,false), /unavailable/);
  assert.match(overallExplanation(-1,false), /1.0 percentage point below/);
  assert.match(overallExplanation(.03,false), /within 0.05/);
});
