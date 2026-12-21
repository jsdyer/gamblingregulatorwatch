import test from 'node:test';
import assert from 'node:assert/strict';
import {chosenPair,indexRecord,matchDetails,normalize,pairURL,queryKind,websiteHost} from '../web/lookup-model.mjs';

test('Public names and reference numbers remain searchable across new sources', () => {
  const entry=indexRecord({
    name:'Coöperative Élan', licences:[
      {regulator:'next', licence_id:'NV/002-04'},
      {regulator:'later', licence_id:'NV/002'}
    ], actions:[{regulator:'old'}]
  },['Le Café', 'Élan Studio']);
  const find=(term,id)=>matchDetails(entry,normalize(term),new Set(['old']),id);
  assert.equal(find('NV/002').reference,'NV/002');
  assert.equal(find('NV/002').rank,0);
  assert.equal(find('NV/002','next').reference,'NV/002-04');
  assert.equal(find('nv002','later'),null);
  assert.equal(find('Cooperative   elan').rank,1);
  assert.equal(find('Le Cafe').alias,'Le Café');
  assert.ok(find('Elan Studio').rank < find('elan').rank);
  assert.equal(find('Old authority','old').rank,6);
  assert.equal(find('Old authority','later'),null);
  assert.equal(find('Le Cafe','unrelated'),null);
});

test('Only an exact normalized host reaches the website database', () => {
  const raw='https://WWW.Shop.Example.ca.:8080/account/?name=secret#fragment';
  assert.equal(queryKind(raw),'host');
  assert.equal(websiteHost(raw),'shop.example.ca');
  assert.equal(websiteHost('www.example.ca:9090/settings'),'example.ca');
  for (const bad of ['https://name:secret@example.ca','https://name@example.ca','ftp://example.ca','https://192.0.2.1','https://bad..example.ca']) {
    assert.equal(websiteHost(bad),'');
    assert.equal(queryKind(bad),'invalid');
  }
  for (const term of ['OGL/2023/174/0082','Dama N.V.','Curaçao','12345']) assert.equal(queryKind(term),'name');
  assert.equal(queryKind('  '),'empty');
});

test('A shared comparison includes only a distinct public pair, even for new authorities', () => {
  const ids=new Map([['first',{}],['second',{}],['another',{}]]);
  const url=pairURL('https://example.ca/project/?operator=one&source=hidden#operators','another','second');
  assert.equal(url,'https://example.ca/project/?compare=another%2Csecond#regulators');
  assert.deepEqual(chosenPair(new URL(url).searchParams.get('compare'),ids),['another','second']);
  for (const raw of ['first,first','second,missing','second,first,another','first',null]) {
    assert.equal(chosenPair(raw,ids),null);
  }
});
