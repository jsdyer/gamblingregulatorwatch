import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {byName} from '../web/site-names.mjs';
const rows = JSON.parse(readFileSync(new URL('../config/alberta-sites.json', import.meta.url))).rows;
test('53 saved site rows fold into 34 credited names, with 28 under nine',()=>{
  const groups=byName(rows);
  assert.equal(groups.length,34);
  assert.equal(new Set(groups.flatMap(g=>g.sites.map(r=>r.domain))).size,53);
  assert.equal(groups[0].name,'Apollo Entertainment Ltd.');
  assert.equal(groups[0].sites.length,6);
  const many=groups.filter(g=>g.sites.length>1);
  assert.equal(many.length,9);
  assert.equal(many.reduce((n,g)=>n+g.sites.length,0),28);
});
test('only match identical printed entities, reject partial rows',()=>{
  const a={...rows[0],entity:'A Inc.'}, b={...rows[1],entity:'A Inc'};
  assert.equal(byName([a,b]).length,2);
  assert.equal(byName([a,{...b,entity:a.entity}])[0].sites.length,2);
  assert.deepEqual(byName([b,{...a,domain:''}]),[]);
  assert.deepEqual(byName([]),[]);
});
