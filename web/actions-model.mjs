// An entry is one action row for a named entity, not a unique decision or case.
const fold = value => String(value ?? '').normalize('NFD').replace(/\p{M}/gu, '')
  .toLowerCase().replace(/\s+/g, ' ').trim();
const dated = value => {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) return '';
  const time = Date.parse(value);
  return Number.isFinite(time) && new Date(time).toISOString().slice(0, 10) === value ? value : '';
};

export function actionSource(url) {
  try {
    const parsed = new URL(url);
    return ['https:', 'http:'].includes(parsed.protocol) && !parsed.username && !parsed.password ? url : '';
  } catch {
    return '';
  }
}

export function actionIndex(edition) {
  const authorities = new Map(edition.regulators.map(r => [r.id, r]));
  const cases = new Map(), rows = [];
  for (const operator of edition.operators) {
    for (const action of operator.actions || []) {
      const reg = authorities.get(action.regulator);
      if (!reg) continue;
      const date = dated(action.date);
      const key = action.case_id ? JSON.stringify([reg.id, action.case_id]) : '';
      const path = './records/' + encodeURIComponent(operator.slug) + '/';
      const profile = action.id ? path + '#action-' + encodeURIComponent(action.id) : path;
      const row = {
        action, reg, profile, date, year: date.slice(0, 4) || 'undated',
        entity: action.entity || operator.name, source: actionSource(action.url),
        operator: operator.name,
        text: fold([operator.name, action.entity, action.title, action.status, action.type, action.licence_id,
          action.account_id, action.summary, reg.id, reg.name, reg.jurisdiction].join(' ')),
        key
      };
      rows.push(row);
      if (key) {
        if (!cases.has(key)) cases.set(key, []);
        cases.get(key).push(row);
      }
    }
  }
  rows.sort((a,b) => b.date.localeCompare(a.date) || a.entity.localeCompare(b.entity, 'en-CA'));
  for (const group of cases.values()) group.sort((a,b) => (a.date || 'z').localeCompare(b.date || 'z'));
  return {rows, cases};
}

export function yearCounts(rows) {
  const years = new Map();
  for (const {year} of rows) years.set(year, (years.get(year) || 0) + 1);
  return [...years].sort(([a],[b]) => a.localeCompare(b));
}

export function filterActions(rows, {regulator = '', search = '', year = ''}) {
  const words = fold(search).split(' ').filter(Boolean);
  return rows.filter(row => (!regulator || row.reg.id === regulator) &&
    (!year || row.year === year) && words.every(word => row.text.includes(word)));
}

export function actionCSV(rows, editionDate, base) {
  const table = [['Edition', 'Record date', 'Date basis', 'Effective date', 'Jurisdiction', 'Regulator',
    'Source checked', 'Entity named', 'Operator profile name', 'Title', 'Status', 'Summary', 'Record ID',
    'Case key in collection', 'Official record', 'Operator evidence']];
  for (const {action, reg, date, source, entity, operator, profile} of rows) {
    table.push([editionDate, date, action.date_basis, action.effective_date, reg.jurisdiction, reg.name,
      reg.checked_at, entity, operator, action.title, action.status, action.summary, action.id, action.case_id,
      source, new URL(profile, base).href]);
  }
  const cell = value => {
    const text = String(value ?? '');
    return '"' + (/^\s*[=+@-]/.test(text) ? "'" : '') + text.replaceAll('"', '""') + '"';
  };
  return table.map(row => row.map(cell).join(',')).join('\r\n') + '\r\n';
}
