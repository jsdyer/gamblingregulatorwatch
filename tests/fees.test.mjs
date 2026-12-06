import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {fees} from '../web/fee-model.mjs';

const schedules=JSON.parse(readFileSync(new URL('../config/licence-fees.json',import.meta.url)));
const amounts=(id,n)=>fees(id,schedules[id].rates,n).map(row=>row.value);

test('Curaçao full-year invoices stay separate from the one-time application',()=>{
  assert.deepEqual(amounts('cga',1),[47450,24490]);
  assert.deepEqual(amounts('cga',137),[137*47450,137*24490]);
});
test('Ontario charges per registered site',()=>{
  assert.deepEqual(amounts('agco',3),[300000,400000]);
});
test('Kahnawà:ke includes the first annual fee, keeps normal later costs separate',()=>{
  assert.deepEqual(amounts('kahnawake',2),[45000,52000,22000]);
  assert.deepEqual(amounts('kahnawake',3),[50000,58000,23000]);
});
test('Malta applies marginal rates to each slice before the contribution floor or cap',()=>{
  assert.deepEqual(amounts('mga',0),[40000,15000]);
  assert.deepEqual(amounts('mga',3000000),[62500,37500]);
  assert.deepEqual(amounts('mga',4000000),[72500,47500]);
  assert.deepEqual(amounts('mga',30000000),[257500,232500]);
  assert.deepEqual(amounts('mga',100000000),[400000,375000]);
});
test('British band boundaries, first-year discount and complete top-band increments',()=>{
  assert.deepEqual(amounts('ukgc',10499999),[27337,40475+27337*.75]);
  assert.deepEqual(amounts('ukgc',10500000),[51975,55060+51975*.75]);
  assert.equal(amounts('ukgc',1799999999)[0],1453949);
  assert.equal(amounts('ukgc',1800000000)[0],1453949+272324);
});
test('reject invalid units and imprecise totals',()=>{
  for(const n of [NaN,0,-1,1.1,Number.MAX_SAFE_INTEGER]) assert.equal(fees('agco',schedules.agco.rates,n),null);
});

test('Alberta applies once and pays registration each year',()=>{
  assert.deepEqual(amounts('aglc',1),[200000]);
  assert.deepEqual(amounts('aglc',5),[800000]);
});
test('Michigan charges the later annual fee only after issue',()=>{
  assert.deepEqual(amounts('mgcb',1),[150000]);
  assert.deepEqual(amounts('mgcb',2),[200000]);
});
test('Nevada January issue prepays two years, then renews annually',()=>{
  assert.deepEqual([1,2,3,5].map(n=>amounts('ngc',n)[0]),[500000,500000,750000,1250000]);
});
test('New Jersey credits the deposit and charges responsible gaming every year',()=>{
  assert.deepEqual(amounts('njccc',1),[650000]);
  assert.deepEqual(amounts('njccc',2),[1150000]);
  assert.equal(fees('njccc',{...schedules.njccc.rates,deposit:150000},1)[0].value,650000);
  assert.match(fees('njccc',schedules.njccc.rates,1)[0].title,/Minimum/);
  for(const id of ['aglc','mgcb','ngc','njccc']){
    for(const n of [0,-1,1.5,Number.MAX_SAFE_INTEGER])assert.equal(fees(id,schedules[id].rates,n),null);
  }
});
