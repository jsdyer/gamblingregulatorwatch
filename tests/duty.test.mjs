import test from 'node:test';
import assert from 'node:assert/strict';
import {compare} from '../web/duty-model.mjs';

test('compare duties in pence on stakes after prizes', () => {
  const {rates} = compare([1000000,950000,0]);
  assert.deepEqual(rates,[{rate:21,tax:1050000,remaining:3950000},{rate:40,tax:2000000,remaining:3000000}]);
  assert.equal(compare([1,0,0]).rates[0].tax,21);
});
test('loss offsets the duty base without reducing cash twice', () => {
  const period = compare([1000000,1030000,0]);
  assert.equal(period.rates[1].tax,0);
  assert.equal(period.carry,30000);
  const next = compare([1000000,950000,period.carry]);
  assert.equal(next.rates[1].tax,800000);
  assert.equal(next.rates[1].remaining,4200000);
  assert.equal(next.carry,0);
  assert.equal(compare([0,5,10]).carry,15);
  assert.equal(compare([7,3,12]).carry,8);
});
test('invalid inputs never turn into a zero duty estimate', () => {
  for(const n of [-1,NaN,'',1.1,1e12+1]) assert.equal(compare([1,2,n]),null);
  assert.equal(compare([1]),null);
});
