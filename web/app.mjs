const element = id => document.getElementById(id);
const number = new Intl.NumberFormat('en-CA');
const pageSize = 24;
let edition;
let regulators;
let operators;
let filtered = [];
let visible = pageSize;
let selected = '';
let missingLinkedProfile = false;

function node(tag, text, className) {
  const item = document.createElement(tag);
  if (text !== undefined) item.textContent = text;
  if (className) item.className = className;
  return item;
}

function profileURL(operator) {
  return './records/' + encodeURIComponent(operator.slug) + '/';
}

function sourceLink(text, url) {
  if (!url) return null;
  try {
    const address = new URL(url);
    if (!['https:', 'http:'].includes(address.protocol) || address.username || address.password) return null;
    const a = node('a', text);
    a.href = address.href;
    a.rel = 'external noreferrer';
    return a;
  } catch {
    return null;
  }
}

function localLink(text, url, className) {
  const link = node('a', text, className);
  link.href = url;
  return link;
}

function dateOnly(value) {
  return value ? String(value).split('T')[0] : '';
}

function count(n, singular, plural = singular + 's') {
  return number.format(n) + ' ' + (n === 1 ? singular : plural);
}

function normalize(value) {
  return String(value || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLocaleLowerCase('en-CA').trim();
}

function authorityName(id) {
  return regulators.get(id)?.name || id;
}

function recordsFor(operator) {
  return [...operator.licences, ...operator.actions];
}

export function otherNames(operator) {
  const names = [...(operator.identity?.names || [])];
  for (const record of recordsFor(operator)) {
    for (const key of ['entity', 'name', 'trading_name', 'brand', 'brands', 'domain', 'tribe', 'parent_company', 'domains', 'trading_names', 'websites']) {
      const value = record[key];
      if (typeof value === 'string') names.push(value);
      else if (Array.isArray(value)) names.push(...value.filter(item => typeof item === 'string'));
    }
  }
  return [...new Set(names)].filter(value => value && normalize(value) !== normalize(operator.name));
}

function membership(operator) {
  return new Set(recordsFor(operator).map(record => record.regulator));
}

function textFor(value) {
  if (typeof value === 'string') return value;
  if (Array.isArray(value)) return value.map(textFor).filter(Boolean).join(' · ');
  return '';
}

function renderRegulatorMatches(matches) {
  const section = element('regulator-matches');
  const cards = matches.map(regulator => {
    const item = node('div', undefined, 'reg-match');
    item.append(node('h3', regulator.name), node('p', [regulator.jurisdiction, regulator.role].filter(Boolean).join(' · ')));
    const sources = [sourceLink('Official register', regulator.register_url), sourceLink('Enforcement publications', regulator.enforcement_url)].filter(Boolean);
    sources.forEach((link, index) => {
      if (index) item.append(' · ');
      item.append(link);
    });
    return item;
  });
  section.replaceChildren(...cards);
}

export function matchesRecord(operator, recordType, regId = '') {
  if (!recordType) return true;
  if (recordType === 'licences' || recordType === 'actions') {
    return operator[recordType].some(record => !regId || record.regulator === regId);
  }
  if (recordType === 'foreign') {
    return operator.foreign.some(link => !regId || link.action?.regulator === regId || link.licence?.regulator === regId);
  }
  if (!regId) return operator.repeat;
  const cases = new Set(operator.actions.filter(action => action.eligible && action.regulator === regId)
    .map(action => action.case_id || action.id));
  return cases.size >= 2;
}

// Keep punctuation in licence references so distinct identifiers stay distinct.
export function licenceMatch(operator, query, regulator = '') {
  const term = normalize(query);
  if (!term) return undefined;
  return operator.licences.find(record =>
    (!regulator || record.regulator === regulator) &&
    normalize(record.licence_id).includes(term));
}

function findOperators() {
  const query = normalize(element('query').value);
  const regId = element('regulator-filter').value;
  const recordType = element('record-filter').value;
  const regulatorMatch = [...regulators.values()].filter(reg => query && [reg.id, reg.name, reg.jurisdiction].some(value => normalize(value).includes(query)));
  const matchingIds = new Set(regulatorMatch.map(reg => reg.id));
  const match = (operator, id) => {
    const authorities = membership(operator);
    if (id && !authorities.has(id)) return false;
    if (query && !normalize(operator.name).includes(query) && !otherNames(operator).some(name => normalize(name).includes(query)) &&
        ![...authorities].some(key => matchingIds.has(key)) && !licenceMatch(operator, query, id)) return false;
    return matchesRecord(operator, recordType, id);
  };
  const candidates = operators.filter(operator => match(operator, ''));
  filtered = regId ? candidates.filter(operator => match(operator, regId)) : candidates;
  renderAuthorities(candidates, match, regId, !!(query || recordType));
  renderRegulatorMatches(regulatorMatch.filter(reg => !regId || reg.id === regId));
  element('reset').hidden = !(query || regId || recordType);
  visible = pageSize;
  renderList();
}

function renderAuthorities(candidates, match, selectedId, searching) {
  const panel = element('authority-counts');
  panel.replaceChildren();
  panel.hidden = !selectedId && !searching;
  if (panel.hidden) return;
  const retained = new Set(panel.dataset.retained.split(' '));
  if (selectedId) {
    const reg = regulators.get(selectedId);
    const line = node('p', reg.jurisdiction+' · Register checked '+dateOnly(reg.checked_at)+
      (retained.has(selectedId)?' · Earlier records retained after an incomplete check. ':' · '));
    line.append(localLink('Scope and official sources', './regulators/'+reg.id+'/'));
    if (reg.certificate_checks?.some(c=>c.state!=='verified')) {
      line.append(' · ',localLink('Individual certificate checks incomplete','./regulators/'+reg.id+'/#certificates'));
    }
    const reset = node('button', 'All regulators ('+number.format(candidates.length)+')','quiet');
    reset.type = 'button';
    reset.onclick = () => searchFromOpening(element('query').value,'',element('record-filter').value);
    panel.append(line,reset);
    return;
  }
  const choices = node('div',undefined,'area-choices');
  const counts = new Map();
  for (const op of candidates) for (const id of membership(op)) {
    if (match(op,id)) counts.set(id,(counts.get(id)||0)+1);
  }
  for (const reg of regulators.values()) {
    const n = counts.get(reg.id);
    if (!n) continue;
    const button = node('button',reg.jurisdiction+' ('+number.format(n)+')','quiet');
    button.type = 'button';
    button.onclick = () => searchFromOpening(element('query').value,reg.id,element('record-filter').value);
    choices.append(button);
  }
  if (!choices.childElementCount) { panel.hidden = true; return; }
  panel.append(node('p','Narrow by jurisdiction. Counts are matching entities. One entity can appear in several places, and a brand can have different operators.'),choices);
}

function renderList() {
  const list = element('operator-list');
  const shown = filtered.slice(0, visible);
  element('result-count').textContent = count(filtered.length, 'matching operator') +
    (shown.length < filtered.length ? ' · Showing ' + number.format(shown.length) : '');
  element('more').hidden = shown.length >= filtered.length;
  element('export').disabled = !filtered.length;
  if (!shown.length) {
    list.replaceChildren(node('p', 'No operator in this edition matches those choices. Try part of the legal name or clear a filter.', 'empty'));
    return;
  }
  list.replaceChildren(...shown.map(operator => {
    const row = node('article', undefined, 'operator-row');
    const body = node('div');
    const title = node('h3');
    title.append(localLink(operator.name, profileURL(operator)));
    const regulatorNames = [...membership(operator)].map(authorityName).join(' · ');
    const counts = [count(operator.licences.length, 'register entry', 'register entries'), count(operator.actions.length, 'published action')].join(' · ');
    body.append(title, node('p', [counts, regulatorNames].filter(Boolean).join(' · ')));
    const query = normalize(element('query').value);
    const alias = query && otherNames(operator).find(name => normalize(name).includes(query));
    if (alias) body.append(node('p', 'Source-listed name or site: ' + alias));
    const licence = licenceMatch(operator, query, element('regulator-filter').value);
    if (licence) {
      const line = node('p', 'Matching licence · ', 'matched-id');
      const title = licence.licence_id + ' · ' + authorityName(licence.regulator);
      line.append(sourceLink(title, licence.url) || localLink(title, profileURL(operator)));
      body.append(line);
    }
    const button = node('button', 'Preview', 'quiet');
    button.type = 'button';
    button.setAttribute('aria-label', 'Preview records for ' + operator.name);
    button.dataset.operator = operator.slug;
    button.setAttribute('aria-controls', 'operator-preview');
    button.setAttribute('aria-expanded', String(selected === operator.slug));
    button.addEventListener('click', () => selectOperator(operator, true));
    row.append(body, button);
    return row;
  }));
}

function setURL(slug) {
  const address = new URL(location.href);
  if (slug) address.searchParams.set('operator', slug);
  else address.searchParams.delete('operator');
  history.replaceState(null, '', address);
}

function closePreview(updateURL = true) {
  const previous = selected;
  selected = '';
  missingLinkedProfile = false;
  const box = element('operator-preview');
  box.hidden = true;
  box.replaceChildren();
  if (updateURL) setURL('');
  return previous;
}

function closeButton() {
  const button = node('button', 'Close', 'quiet');
  button.type = 'button';
  button.setAttribute('aria-label', 'Close operator preview');
  button.addEventListener('click', () => {
    const previous = closePreview();
    renderList();
    const rowButton = [...element('operator-list').querySelectorAll('button')].find(b => b.dataset.operator === previous);
    (rowButton || element('query')).focus();
  });
  return button;
}

function displayRecords(container, heading, records, formatter, linkText) {
  if (!records.length) return;
  const list = node('ul');
  container.append(node('h4', heading), list);
  const byDate = [...records].sort((a, b) => String(b.date || '').localeCompare(String(a.date || '')));
  for (const record of byDate.slice(0, 2)) {
    const item = node('li', formatter(record));
    const link = sourceLink(linkText, record.url);
    if (link) item.append(' · ', link);
    list.append(item);
  }
  if (records.length > 2) container.append(node('p', 'Showing the two most recent dated entries where available. The full profile contains all ' + number.format(records.length) + '.', 'meta'));
}

function selectOperator(operator, focus, updateURL = true) {
  selected = operator.slug;
  missingLinkedProfile = false;
  const box = element('operator-preview');
  const header = node('div', undefined, 'preview-heading');
  header.append(node('h3', operator.name), closeButton());
  box.replaceChildren(header);
  const names = otherNames(operator);
  if (names.length) box.append(node('p', 'Names, sites and organizations in the source records · ' + names.join(' · '), 'meta'));
  displayRecords(box, 'Register entries', operator.licences, licence =>
    [authorityName(licence.regulator), licence.name, licence.status, regulators.get(licence.regulator)?.lookup && licence.scope, licence.date && [licence.date_basis, dateOnly(licence.date)].filter(Boolean).join(' '), licence.licence_id].filter(Boolean).join(' · '),
  'Official record');
  for(const lic of operator.licences) {
    if(lic.regulator==='cga' && regulators.get('cga')?.certificate_checks?.some(c=>c.licence_id===lic.licence_id && c.state!=='verified')) {
      box.append(node('p','The register entry is dated. The separate certificate status is unknown.','meta'));
      break;
    }
  }
  displayRecords(box, 'Published actions', operator.actions, action =>
    [dateOnly(action.date), action.title || action.type, authorityName(action.regulator), action.status].filter(Boolean).join(' · '),
  'Official publication');
  if (operator.repeat) box.append(node('p', count(operator.case_count, 'distinct eligible case') + ' for this entity across the included authorities.', 'meta'));
  if (operator.foreign.length) box.append(node('p', 'A current operator licence in this edition is linked to an earlier eligible penalty in another jurisdiction. The full profile gives both sources.', 'meta'));
  if (operator.delays?.length) box.append(node('p', 'Time from documented start to effective revocation: ' + intervalText(operator.delays) + '.', 'meta'));
  box.append(localLink('Read the full operator profile →', profileURL(operator), 'profile'));
  box.hidden = false;
  if (updateURL) setURL(operator.slug);
  renderList();
  if (focus) {
    box.focus({preventScroll: true});
    box.scrollIntoView({block: 'start'});
  }
}

function invalidProfile() {
  const preview = element('operator-preview');
  const header = node('div', undefined, 'preview-heading');
  header.append(node('h3', 'Operator profile unavailable'), closeButton());
  preview.replaceChildren(header, node('p', 'This link does not match a legal operator in the published edition. Search the directory below.'));
  preview.hidden = false;
  missingLinkedProfile = true;
}

function comparisonRow(body, title, first, second, format) {
  const row = node('tr');
  const heading = node('th', title);
  heading.scope = 'row';
  row.append(heading);
  for (const reg of [first, second]) {
    const cell = node('td');
    if (reg) {
      const text = format(reg);
      if (text instanceof Node) cell.append(text);
      else cell.textContent = typeof text === 'number' ? number.format(text) : text == null || text === '' ? 'Not available' : text;
    } else cell.textContent = '—';
    row.append(cell);
  }
  body.append(row);
}

function officialLinks(reg) {
  const links = node('div');
  const register = sourceLink('Licence or official register', reg.register_url);
  const actions = sourceLink('Enforcement publications', reg.enforcement_url);
  if (register) links.append(register);
  const context = sourceLink(reg.context_label, reg.context_url);
  if (context) links.append(context);
  if (actions && (!register || register.href !== actions.href)) links.append(actions);
  if (!links.childElementCount) links.textContent = 'No source link provided';
  return links;
}

export function intervalText(intervals) {
  const values = (intervals || []).map(item => item.days).filter(days => Number.isFinite(days) && days >= 0).sort((a,b) => a-b);
  if (!values.length) return 'No documented interval in this edition';
  const middle = Math.floor(values.length / 2);
  const median = values.length % 2 ? values[middle] : (values[middle-1] + values[middle]) / 2;
  if (values.length === 1) return count(values[0], 'day') + ' (one documented case interval)';
  return count(median, 'day') + ' median across ' + count(values.length, 'documented interval');
}

function publishedRate(reg) {
  const rate = reg.rate;
  if (!rate || !Number.isFinite(rate.value)) return 'No comparable rate supplied';
  const detail = node('div');
  const label = [rate.label, rate.year].filter(Boolean).join(' · ');
  detail.append(node('strong', number.format(rate.value) + (label ? ' · ' + label : ' per 100')));
  if (rate.numerator != null && rate.denominator != null) detail.append(node('p', number.format(rate.numerator) + ' / ' + number.format(rate.denominator), 'meta'));
  if (rate.basis) detail.append(node('p', rate.basis, 'meta'));
  const link = sourceLink('Rate source', rate.url);
  if (link) detail.append(link);
  return detail;
}

function renderComparison() {
  const first = regulators.get(element('compare-a').value);
  const second = regulators.get(element('compare-b').value);
  if (!first) return;
  const table = element('comparison');
  const header = node('thead');
  const row = node('tr');
  for (const label of ['Public records', first.name, second?.name || 'No second regulator']) {
    const heading = node('th', label);
    heading.scope = 'col';
    row.append(heading);
  }
  header.append(row);
  const body = node('tbody');
  const each = (name, fn) => comparisonRow(body, name, first, second, fn);
  each('Jurisdiction', r => r.jurisdiction);
  each('Role', r => r.role);
  each('Named entities in this edition', r => r.operator_count);
  each('Register entries included', r => r.listing_label ? r.licence_count + ' · ' + r.listing_label : r.licence_count);
  each('Published action records', r => r.lookup ? 'Outside this collection' : r.action_count);
  each('Distinct eligible cases', r => r.lookup ? 'Outside this collection' : r.case_count);
  each('Operators with repeat cases', r => r.lookup ? 'Outside this collection' : r.repeat_count);
  each('Current licensed entities with an earlier foreign penalty', r => r.lookup ? 'Outside this collection' : r.foreign_count);
  each('Time to effective revocation', r => intervalText(r.delays));
  each('Rate per 100, where available', publishedRate);
  each('Coverage', r => textFor(r.coverage));
  each('Official sources', officialLinks);
  table.replaceChildren(header, body);
  element('comparison-note').textContent = 'Repeat counts use distinct eligible cases for the same entity. Documented intervals use the dates available for individual cases. Source periods and denominators can differ, so these figures cannot establish which regulator acts faster or more often.';
}

function downloadResults() {
  const fields = [['Profile name', 'Regulators', 'Included register entries', 'Included action records', 'Operator profile']];
  for (const operator of filtered) {
    fields.push([operator.name, [...membership(operator)].map(authorityName).join(' | '), operator.licences.length, operator.actions.length,
      new URL(profileURL(operator), 'https://coolcode.ca/gamblingregulatorwatch/').href]);
  }
  const quote = value => {
    const str = String(value);
    const safe = /^[\s]*[=+@-]/.test(str) ? "'" + str : str;
    return '"' + safe.replaceAll('"', '""') + '"';
  };
  const csv = fields.map(row => row.map(quote).join(',')).join('\r\n') + '\r\n';
  const url = URL.createObjectURL(new Blob(['\uFEFF', csv], {type:'text/csv;charset=utf-8'}));
  const a = localLink('Download CSV', url);
  a.download = 'gambling-regulator-watch-operators.csv';
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 30000);
}

function filtersChanged() {
  if (selected || missingLinkedProfile) closePreview();
  findOperators();
}

function searchFromOpening(query, regulator, recordType) {
  element('query').value = query;
  element('regulator-filter').value = regulator;
  element('record-filter').value = recordType;
  filtersChanged();
  element('operators-title').tabIndex = -1;
  element('operators-title').focus({preventScroll:true});
  element('operators').scrollIntoView({block:'start'});
}

// Never navigate to the visitor's URL or put it into browser history.
export function websiteHost(value) {
  const raw = String(value || '').trim();
  if (!raw || /[\\\s]/.test(raw)) return '';
  try {
    const url = new URL(raw.includes('://') ? raw : 'https://'+raw);
    if (!['http:','https:'].includes(url.protocol) || url.username || url.password) return '';
    const host = url.hostname.toLowerCase().replace(/\.$/,'').replace(/^www\./,'');
    if (host.length>253 || !host.includes('.') || /^\d+(\.\d+)+$/.test(host)) return '';
    return host.split('.').every(label=>/^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$/.test(label)) ? host : '';
  } catch { return ''; }
}

export function listedWebsites(people) {
  const rows = [];
  for (const operator of people) for (const record of operator.licences) {
    const host = websiteHost(record.domain);
    if (host) rows.push({host,operator,record});
  }
  return rows;
}

// Direct verification pages may differ from the registry download we saved.
// These links are static. Never send the submitted host to a third party.
function verificationLink(reg) {
  if (reg.id==='ukgc') return {
    source:'https://www.gamblingcommission.gov.uk/public-register/businesses', label:'Search by domain'
  };
  if (reg.id==='agco') return {
    source:'https://igamingontario.ca/en/player/regulated-igaming-market', label:'Search iGaming Ontario'
  };
  if (reg.id==='njccc' && reg.context_url) return {source:reg.context_url,label:'Check online approvals'};
  return {source:reg.register_url,label:'Open register'};
}

// Every result uses the same rows as its coverage table. Counting valid host
// fields separately shows how many rows lack a searchable domain.
export function websiteCoverage(authorities, sites, retained, expected, warnings, searched) {
  const registers=authorities.map(reg=>{
    const rows=sites.filter(item=>item.record.regulator===reg.id);
    const total=reg.licence_count;
    return {
      id:reg.id, jurisdiction:reg.jurisdiction, kind:'Register',
      checked:dateOnly(reg.checked_at), retained:retained.has(reg.id),
      ...verificationLink(reg),
      total, scanned:rows.length, hits:rows.filter(row=>row.host===searched)
    };
  });
  const lists=Object.entries(expected).map(([id,meta])=>{
    const list=warnings?.[id];
    const usable=list && meta.checked_at && list.checked_at===meta.checked_at &&
      Array.isArray(list.items) && list.items.length>0 && list.items.length===meta.total &&
      list.items.every(item=>item && typeof item.host==='string' && item.host && item.evidence);
    const rows=usable?list.items.map(item=>({id,item,host:websiteHost(item.host)})).filter(row=>row.host):[];
    const dates=rows.map(row=>row.item.date).filter(Boolean).sort();
    return {
      id, jurisdiction:authorities.find(reg=>reg.id===id)?.jurisdiction || id,
      kind:'Warning list', source:meta.source, label:'Open warning list', checked:dateOnly(meta.checked_at),
      state:warnings===undefined?'Loading':rows.length?'Checked':'Unavailable',
      total:meta.total, scanned:rows.length, hits:rows.filter(row=>row.host===searched),
      period:dates.length?(id==='tobique'?'Discovery dates':'Notice dates')+' · '+dates[0]+' to '+dates.at(-1):''
    };
  });
  return {
    checked:registers.filter(row=>row.scanned),
    other:registers.filter(row=>!row.scanned),
    lists
  };
}

function coverageTable(rows, heading, expanded=false) {
  const detail=node('details',undefined,'site-coverage');
  detail.open=expanded;
  detail.append(node('summary',heading));
  const table=node('table');
  table.setAttribute('aria-label',heading);
  const labels=['Jurisdiction','Website lookup','Saved on','Official source'];
  const row=table.createTHead().insertRow();
  for (const text of labels) {
    const th=node('th',text);
    th.scope='col';
    row.append(th);
  }
  const body=table.createTBody();
  for (const item of rows) {
    const entry=body.insertRow();
    entry.dataset.authority=item.id;
    entry.dataset.kind=item.kind;
    const name=node('th',item.jurisdiction);
    name.scope='row';
    name.append(node('small',item.kind));
    entry.append(name);
    const match=entry.insertCell();
    const status=item.scanned ? (item.hits.length?count(item.hits.length,'match','matches'):'No match')
      : item.state || 'Not searched';
    match.append(node('b',status));
    if (item.scanned) {
      match.append(node('small',number.format(item.scanned)+' of '+number.format(item.total)+' rows checked'));
      if (item.period) match.append(node('small',item.period));
    } else {
      match.append(node('small',item.state?'No warning result here':'No website field in saved records'));
    }
    const date=entry.insertCell();
    date.append(item.checked || 'Unknown');
    if (item.retained) date.append(node('small','Earlier records retained','retained-date'));
    const source=entry.insertCell();
    const url=sourceLink(item.label,item.source);
    if (url) source.append(url);
    else source.append('No direct link');
    for (const [i,cell] of [...entry.cells].entries()) cell.dataset.label=labels[i];
  }
  detail.append(table);
  return detail;
}

function enableWebsiteCheck() {
  const form=element('site-form'), input=element('site-input'), output=element('site-result');
  const sources=element('site-sources');
  const sites=listedWebsites(operators);
  const retained=new Set(element('authority-counts').dataset.retained.split(' '));
  const expected=JSON.parse(sources.dataset.lists || '{}');
  let warnings, searched='';
  function example(label,host) {
    if (!host) return;
    const button=node('button',label,'quiet');
    button.type='button';
    button.onclick=()=>{input.value=host;form.requestSubmit();};
    element('site-examples').append(button);
  }
  function show() {
    if (!searched) return;
    const scope=websiteCoverage(edition.regulators,sites,retained,expected,warnings,searched);
    const checkedLists=scope.lists.filter(row=>row.scanned);
    const found=scope.checked.flatMap(row=>row.hits);
    const matches=checkedLists.flatMap(row=>row.hits);
    const cards=node('div',undefined,'host-columns');
    const listings=node('section'), notices=node('section');
    listings.append(node('h3',scope.checked.length?count(found.length,'register match','register matches'):'No searchable registers'),
      node('p',scope.checked.map(row=>row.jurisdiction).join(' · '),'note'));
    for (const {operator,record} of found) {
      const line=node('p');
      line.append(localLink(operator.name,profileURL(operator)),
        ' · '+[record.name,authorityName(record.regulator),record.status,record.date].filter(Boolean).join(' · '));
      const link=sourceLink('Official listing',record.url);
      if(link) line.append(' · ',link);
      listings.append(line);
    }
    if (!checkedLists.length) notices.append(node('h3',warnings===undefined?'Loading warning lists…':'Warning lists unavailable'));
    else {
      notices.append(node('h3',count(matches.length,'warning match','warning matches')),
        node('p',checkedLists.map(row=>row.jurisdiction).join(' · '),'note'));
      if (checkedLists.length<scope.lists.length) notices.append(node('p','Some lists are unavailable. Only loaded lists count.'));
      for (const {id,item} of matches) {
        const line=node('p',[authorityName(id),item.status,item.date].filter(Boolean).join(' · '));
        const link=sourceLink('Read the published notice',item.evidence);
        if(link) line.append(' · ',link);
        notices.append(line);
      }
    }
    cards.append(listings,notices);
    const search=node('button','Also search operator names for '+searched,'quiet');
    search.type='button';
    search.onclick=()=>searchFromOpening(searched,'','');
    output.replaceChildren(node('h3',searched),cards,
      node('p','A missing match leaves the site’s status unknown. A listing covers the named jurisdiction and date. Check the regulator’s current record before relying on it.'));
    const manualOpen=sources.querySelector('details')?.open;
    sources.replaceChildren(node('h3','Where did we look?'),
      node('p','Checked '+scope.checked.length+' of '+count(edition.regulators.length,'register')+' and '+
        checkedLists.length+' of '+count(scope.lists.length,'warning list')+' for this exact website.'));
    if (sources.dataset.incomplete==='true') sources.append(node('p','The last warning update was incomplete. Check each list’s saved date.','retained-date'));
    if (scope.other.length) sources.append(coverageTable(scope.other,count(scope.other.length,'register')+' to check separately',manualOpen));
    const rows=[...scope.checked,...scope.lists];
    if (rows.length) sources.append(coverageTable(rows,'Website fields, dates and source links',true));
    sources.append(node('p','Each register search covers one saved date. Only rows with a domain name count. Warning lists can have gaps and repeat a domain. A warning search is separate from a licence check.','note'),search);
    sources.hidden=false;
  }
  function clear() {
    searched='';
    output.replaceChildren();
    sources.replaceChildren();
    sources.hidden=true;
  }
  form.addEventListener('submit',event=>{
    event.preventDefault();
    clear();
    searched=websiteHost(input.value);
    if (!searched) output.textContent='Enter a website such as example.ca without a username or password.';
    else { input.value=searched; show(); }
    output.focus({preventScroll:true});
  });
  input.addEventListener('input',clear);
  form.hidden=false;
  example('Try a register entry',(sites.find(item=>item.record.regulator==='aglc') || sites[0])?.host);
  example('Try an unlisted example','example.invalid');
  fetch('./data/warnings.json').then(response=>{
    if (!response.ok) throw Error();
    return response.json();
  }).then(data=>{
    warnings=data || null;
    const usable=websiteCoverage(edition.regulators,sites,retained,expected,warnings,'').lists.filter(row=>row.scanned);
    const list=usable.find(row=>row.id==='tobique') || usable[0];
    if (list) example('Try a published warning',websiteHost(warnings[list.id].items.find(item=>websiteHost(item.host)).host));
    show();
  }).catch(()=>{warnings=null;show();});
}

function enableSearchShortcuts() {
  const quick = element('quick-search');
  quick.addEventListener('submit', event => {
    event.preventDefault();
    const value = element('quick-query').value.trim();
    if (websiteHost(value)) {
      element('site-input').value=value;
      element('quick-query').value='';
      element('site-form').requestSubmit();
      element('website-check').scrollIntoView({block:'start'});
    } else searchFromOpening(value, '', '');
  });
  quick.hidden = false;
  for (const panel of document.querySelectorAll('[data-source-panel]')) {
    const id = panel.dataset.sourcePanel;
    const actions = node('div', undefined, 'register-actions');
    const options = [['Find operators here', '']];
    if (regulators.get(id).action_count) options.push(['Operators with actions', 'actions']);
    for (const [label, type] of options) {
      const button = node('button', label);
      button.type = 'button';
      button.addEventListener('click', () => searchFromOpening('', id, type));
      actions.append(button);
    }
    panel.append(actions);
  }
}

function enableRegisterPicker() {
  const buttons = document.querySelectorAll('.source-picker [data-source]');
  const panels = document.querySelectorAll('.source-picker [data-source-panel]');
  for (const button of buttons) {
    button.addEventListener('click', event => {
      if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      for (const choice of buttons) choice.removeAttribute('aria-current');
      button.setAttribute('aria-current', 'true');
      for (const panel of panels) panel.hidden = panel.dataset.sourcePanel !== button.dataset.source;
    });
  }
}

async function start() {
  enableRegisterPicker();
  const response = await fetch('./data/edition.json');
  if (!response.ok) throw new Error('Edition unavailable');
  edition = await response.json();
  if (!Array.isArray(edition.regulators) || !Array.isArray(edition.operators)) throw new Error('Invalid edition');
  regulators = new Map(edition.regulators.map(reg => [reg.id, reg]));
  operators = [...edition.operators].sort((a, b) => a.name.localeCompare(b.name, 'en-CA'));
  const sorted = [...regulators.values()].sort((a, b) => a.name.localeCompare(b.name, 'en-CA'));
  const choices = () => sorted.map(reg => new Option(reg.name, reg.id));
  element('regulator-filter').append(...choices());
  element('compare-a').append(...choices());
  element('compare-b').append(...choices());
  const withActions = sorted.filter(reg => reg.action_count > 0);
  if (withActions.length > 1) {
    element('compare-a').value = withActions[0].id;
    element('compare-b').value = withActions[1].id;
  }
  else if (sorted.length > 1) element('compare-b').selectedIndex = 1;
  else element('compare-b').replaceChildren(new Option('No second regulator', ''));
  element('edition').textContent = [count(operators.length, 'named entity', 'named entities'), count(regulators.size, 'regulator'), edition.built_at && 'Latest source snapshot ' + dateOnly(edition.built_at)].filter(Boolean).join(' · ');
  element('query').addEventListener('input', filtersChanged);
  element('regulator-filter').addEventListener('change', filtersChanged);
  element('record-filter').addEventListener('change', filtersChanged);
  element('reset').addEventListener('click', () => {
    element('query').value = element('regulator-filter').value = element('record-filter').value = '';
    filtersChanged();
    element('query').focus();
  });
  element('more').addEventListener('click', () => { visible += pageSize; renderList(); });
  element('export').addEventListener('click', downloadResults);
  for (const [own, other] of [['compare-a', 'compare-b'], ['compare-b', 'compare-a']]) {
    element(own).addEventListener('change', () => {
      if (element(own).value === element(other).value && sorted.length > 1) {
        element(other).value = sorted.find(reg => reg.id !== element(own).value).id;
      }
      renderComparison();
    });
  }
  element('load-status').hidden = true;
  element('operator-workspace').hidden = false;
  element('comparison-workspace').hidden = !sorted.length;
  enableWebsiteCheck();
  enableSearchShortcuts();
  findOperators();
  renderComparison();
  const slug = new URLSearchParams(location.search).get('operator');
  if (slug) {
    const operator = operators.find(operator => operator.slug === slug);
    if (operator) selectOperator(operator, true, false);
    else invalidProfile();
  }
}

if (typeof document !== 'undefined') start().catch(() => {
  const status = element('load-status');
  status.hidden = false;
  status.replaceChildren('The searchable edition could not load. Open the ', localLink('published operator directory', './records/'), ' to read its source records.');
  for (const id of ['query','regulator-filter','record-filter']) element(id).disabled = true;
});
