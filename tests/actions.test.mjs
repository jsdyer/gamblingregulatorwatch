import assert from 'node:assert/strict';
import test from 'node:test';
import {actionCSV, actionIndex, actionSource, filterActions, yearCounts} from '../web/actions-model.mjs';

const base = {
  regulators: [{id:'one', jurisdiction:'Québec', name:'First regulator'}],
  operators: [{
    name:'Example Co.', slug:'example-co',
    actions:[
      {id:'a', regulator:'one', case_id:'alpha', date:'2021-11-01', date_basis:'Published', title:'Proposal',
        status:'Proposed', entity:'Example Company', url:'https://example.org/first'},
      {id:'b', regulator:'one', case_id:'alpha', date:'2022-11-01', date_basis:'Signed', title:'Decision',
        status:'Withdrawn', entity:'Example Company', url:'https://example.org/second'},
      {id:'c', regulator:'one', title:'Notice', status:'Unknown', date:'2023-02-29'}
    ]
  }]
};

test('actions preserve multiple entries for one case and keep missing dates outside year counts',()=>{
  const {rows, cases} = actionIndex(base);
  assert.deepEqual(rows.map(row => row.action.id), ['b','a','c']);
  assert.equal(rows[2].year,'undated');
  assert.deepEqual(yearCounts(rows),[['2021',1],['2022',1],['undated',1]]);
  assert.deepEqual(cases.get(rows[0].key).map(row=>row.action.id),['a','b']);
  assert.equal(rows[0].profile,'./records/example-co/#action-b');
  assert.equal(rows[0].source,'https://example.org/second');
  assert.equal(filterActions(rows,{search:'  QUEBEC   withdrawn  company '})[0].action.id,'b');
  assert.deepEqual(filterActions(rows,{year:'2022',search:'proposed'}),[]);
  assert.equal(filterActions(rows,{year:'undated'}).length,1);
});

test('an added regulator expands the data and reused case IDs stay regulator-specific',()=>{
  const edition = structuredClone(base);
  edition.regulators.push({id:'two',name:'Additional authority',jurisdiction:'Elsewhere'});
  edition.operators.push({slug:'extra', name:'Added',actions:[
    {id:'d',regulator:'two',case_id:'alpha',date:'2028-04-21',licence_id:'XXX/12-1',status:'Proposed'}
  ]});
  const {rows,cases} = actionIndex(edition);
  assert.equal(yearCounts(rows).length,4);
  assert.equal(cases.size,2);
  assert.equal(cases.get(rows[0].key).length,1);
  assert.equal(filterActions(rows,{regulator:'two',search:'XXX/12-1'})[0].entity,'Added');
  assert.deepEqual(filterActions(rows,{regulator:'one',search:'Added'}),[]);
});

test('CSV includes the exact action link, survives quotes and protects formula-like values',()=>{
  const {rows} = actionIndex(base);
  const csv = actionCSV([{...rows[0],entity:' =a,"b"'}],'2026-11-01','https://example.org/project/');
  assert.ok(csv.includes(' =a,""b""'));
  assert.ok(csv.includes("' =a"));
  assert.ok(csv.includes('"Signed"'));
  assert.ok(csv.includes('https://example.org/project/records/example-co/#action-b'));
  assert.equal(csv.split('\r\n').length,3);
  for (const input of ['javascript:alert(1)','https://user:pass@example.org','/missing-source',null]) {
    assert.equal(actionSource(input),'');
  }
});
