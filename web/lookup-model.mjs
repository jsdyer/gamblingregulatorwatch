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

export function normalize(value) {
  return String(value ?? '').normalize('NFD').replace(/[\u0300-\u036f]/g, '')
    .toLocaleLowerCase('en-CA').trim().replace(/\s+/g,' ');
}

// Do not merge companies or remove punctuation from licence references.
// Exact identifiers are stronger matches than fragments of a trading name.
export function indexRecord(operator, aliases) {
  return {
    name: normalize(operator.name),
    aliases: aliases.map(text => ({value:normalize(text), text})),
    references: operator.licences.filter(record=>record.licence_id)
      .map(record=>({value:normalize(record.licence_id), text:record.licence_id, id:record.regulator})),
    ids: new Set([...operator.actions,...operator.licences].map(record=>record.regulator))
  };
}

export function matchDetails(index, term, matchingRegulators, id='') {
  if (id && !index.ids.has(id)) return null;
  if (!term) return {rank:0};
  const numbers=index.references.filter(item=>(!id || id===item.id) && item.value.includes(term));
  const ref=numbers.find(item=>item.value===term) || numbers[0];
  const aliases=index.aliases.filter(item=>item.value.includes(term));
  const alias=aliases.find(item=>item.value===term) || aliases[0];
  let rank;
  if (ref?.value===term) rank=0;
  else if (index.name===term) rank=1;
  else if (alias?.value===term) rank=2;
  else if (index.name.startsWith(term) || ref?.value.startsWith(term)) rank=3;
  else if (alias?.value.startsWith(term)) rank=4;
  else if (ref || alias || index.name.includes(term)) rank=5;
  else if (id ? matchingRegulators.has(id) : [...index.ids].some(k=>matchingRegulators.has(k))) rank=6;
  else return null;
  return {rank, reference:ref?.text, alias:alias?.text};
}

export function pairURL(base, first, second) {
  const url=new URL(base);
  url.search=new URLSearchParams({compare:first+','+second});
  url.hash='regulators';
  return url.href;
}

export function chosenPair(value, ids) {
  const pair=(value||'').split(',');
  return pair.length===2 && pair[0]!==pair[1] && pair.every(key=>ids.has(key)) ? pair : null;
}

export function queryKind(value) {
  if (!String(value).trim()) return 'empty';
  if (websiteHost(value)) return 'host';
  if (/:\/\/|@|^www\.|[?#].*=/.test(value)) return 'invalid';
  return 'name';
}
