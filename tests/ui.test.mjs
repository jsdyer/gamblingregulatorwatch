import test from 'node:test';
import assert from 'node:assert/strict';
import {websiteHost, listedWebsites, intervalText, matchesRecord, otherNames} from '../web/app.mjs';

const operator = {
  repeat: true,
  licences: [{regulator:'licensing'}],
  actions: [
    {regulator:'agency', id:'event-a', case_id:'case-A', eligible:true},
    {regulator:'agency', id:'event-b', case_id:'case-A', eligible:true},
    {regulator:'agency', id:'proposal', case_id:'case-B', eligible:false},
    {regulator:'other', id:'event-z', eligible:true},
  ],
  foreign:[{action:{regulator:'agency'}, licence:{regulator:'licensing'}}],
};

test('record filters distinguish issuing regulator from action issuer', () => {
  assert.equal(matchesRecord(operator,'licences','agency'), false);
  assert.equal(matchesRecord(operator,'actions','agency'), true);
  assert.equal(matchesRecord(operator,'foreign','licensing'), true);
  assert.equal(matchesRecord(operator,'foreign','other'), false);
});

test('a repeat requires distinct eligible cases when scoped to one regulator', () => {
  assert.equal(matchesRecord(operator,'repeat'), true);
  assert.equal(matchesRecord(operator,'repeat','agency'), false);
  const added = {...operator, actions:[...operator.actions,{regulator:'agency',id:'event-c',eligible:true}]};
  assert.equal(matchesRecord(added,'repeat','agency'), true);
});

test('documented intervals retain a zero-day case and distinguish missing data', () => {
  assert.match(intervalText([]), /No documented interval/);
  assert.equal(intervalText([{days:0}]), '0 days (one documented case interval)');
  assert.equal(intervalText([{days:15},{days:4},{days:3},{days:8}]), '6 days median across 4 documented intervals');
  assert.match(intervalText([{days:null},{days:-1}]), /No documented interval/);
});

test('record names and domains remain searchable aliases of the labelled legal entity', () => {
  const entity = {name:'Parent Ltd.', identity:{names:['Parent Ltd.', 'Parent Limited']},
    licences:[{entity:'Parent Ltd.', name:'Example Brand', domains:['example.test']}],
    actions:[{entity:'Parent Limited', title:'Case about a different company'}]};
  assert.deepEqual(otherNames(entity), ['Parent Limited', 'Example Brand', 'example.test']);
});

test('licence references preserve punctuation, accept partial matches and respect jurisdiction', async () => {
  const {licenceMatch} = await import('../web/app.mjs');
  const op = {licences:[{regulator:'one'}, {regulator:'two', licence_id:'OGL/123/4'}]};
  assert.equal(licenceMatch(op,' ogl/123 ','two'), op.licences[1]);
  assert.equal(licenceMatch(op,'123','one'), undefined);
  assert.equal(licenceMatch(op,'1234'), undefined);
  assert.equal(licenceMatch(op,''), undefined);
});

test('website comparison strips path, port and www but keeps regional subdomains separate',()=>{
  assert.equal(websiteHost('https://WWW.Ab.Example.ca.:443/account?private=yes#section'),'ab.example.ca');
  assert.notEqual(websiteHost('example.ca'),websiteHost('ab.example.ca'));
  for (const bad of ['https://user:pass@example.ca','javascript:alert(1)','file:///tmp/example.ca','OGL/2023/174/0082','bad..ca','localhost','127.0.0.1']) assert.equal(websiteHost(bad),'');
  assert.equal(websiteHost('école.ca'), 'xn--cole-9oa.ca');
});
test('website evidence comes only from explicit register website fields, across new jurisdictions',()=>{
  const sample={licences:[{regulator:'new',domain:'www.example.ca'},{name:'brand.ca',url:'https://regulator.ca'}]};
  assert.deepEqual(listedWebsites([sample]).map(row=>row.host),['example.ca']);
});
