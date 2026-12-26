import {test} from 'node:test';
import assert from 'node:assert/strict';
import {unpack,readView,surprises} from '../web/books.mjs';

const music = [334,80.2,-8400,'A',[110400,'C'],[-490600,'B']];
const noLoss = [50,90,-2700,'A',[111500,'B'],null];
const profiles = {'51223':['Music publishers',{'00':music}],
  '518':['Hosting',{'12':noLoss}],
  'extra':['Other',{'10':[24,45,500,'B',[5200,'A'],[-2800,'A']]}]};
test('actual means are not recomputed from rounded shares',()=>{
  const data=unpack(music);
  assert.equal(data.mean,-8400);
  assert.notEqual(data.mean, .802*110400-.198*490600);
  assert.equal(data.peak,490600);
  assert.equal(unpack(noLoss).minus,null);
  assert(!unpack([42,null,120,'C',null,null]).surprising);
  assert(!unpack([22,51,null,'',null,null]).surprising);
});
test('other examples require both means, include additional industries and omit grade E',()=>{
  assert.deepEqual(surprises(profiles),[['51223','00'],['extra','10']]);
  assert.deepEqual(surprises({foo:['Foo',{'00':[...music.slice(0,5),[-490600,'E']]}]}),[]);
});
test('restore only public industry, region and revealed state',()=>{
  assert.deepEqual(readView(profiles,'51223','518.12.full'),['518','12',true]);
  for (const q of ['518.35.full','toString.00','51223.__proto__','bad',null])
    assert.deepEqual(readView(profiles,'51223',q),['51223','00',false]);
});
