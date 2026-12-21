import {actionCSV, actionIndex, actionSource, filterActions, yearCounts} from './actions-model.mjs';

const dateFormat = new Intl.DateTimeFormat('en-CA', {month:'short', day:'numeric', year:'numeric', timeZone:'UTC'});
const records = n => n.toLocaleString('en-CA') + (n === 1 ? ' record' : ' records');
const yearText = year => year === 'undated' ? 'Undated' : year;
const shortDate = iso => iso ? dateFormat.format(new Date(iso)) : 'Date unknown';
const node = (tag, text, className) => {
  const el = document.createElement(tag);
  if (text != null) el.textContent = text;
  if (className) el.className = className;
  return el;
};
function link(label, href, external=false) {
  const a = node('a', label);
  a.href = href;
  if (external) a.rel = 'noreferrer external';
  return a;
}
function button(label, id) {
  const b = node('button', label);
  b.type = 'button';
  if (id) b.id = id;
  return b;
}
function field(label, tag, id) {
  const wrap = node('label', label);
  const input = node(tag);
  input.id = id;
  input.autocomplete = 'off';
  wrap.append(input);
  return wrap;
}

function evidence(row, group, retained) {
  const {action, reg, entity, date, profile, source} = row;
  const item = node('details', null, 'action-row');
  const head = node('summary');
  const when = node('span', shortDate(date), 'action-date');
  when.append(node('small', reg.jurisdiction));
  const who = node('span', null, 'action-entity');
  who.append(node('strong', entity), node('span', action.title || action.type || 'Title unavailable'));
  head.append(when, who, node('span', action.status || 'Status not reported', 'action-status'));
  const body = node('div', null, 'action-body');
  const authority = link(reg.name, './regulators/' + encodeURIComponent(reg.id) + '/');
  const meta = node('p', null, 'action-meta');
  meta.append(authority);
  if (reg.checked_at) meta.append(' · Source checked ' + reg.checked_at.slice(0,10));
  if (retained.has(reg.id)) meta.append(' · Earlier records retained after an incomplete check.');
  body.append(meta);
  if (action.summary) body.append(node('p', action.summary));
  const dates = node('p', null, 'action-meta');
  dates.append(node('strong', 'Record date '), shortDate(date),
    ' · ' + (action.date_basis || 'Date basis unspecified in this collection'));
  if (action.effective_date) dates.append(' · Effective ' + action.effective_date);
  if (action.start_date) dates.append(' · ' + (action.start_basis || 'Start') + ' ' + action.start_date);
  body.append(dates);
  const refs = node('div', null, 'action-links');
  refs.append(source ? link('Official record ↗', source, true) : node('span','Official record link unavailable'),
    link('Operator evidence →', profile));
  for (const [label, url] of [['Earlier notice ↗', action.start_url], ['Decision ↗', action.decision_url], ['Court record ↗', action.court_url]]) {
    if (actionSource(url) && url !== source) refs.append(link(label, url, true));
  }
  body.append(refs);
  if (group?.length > 1) {
    const related = node('div', null, 'action-case');
    related.append(node('strong', 'Other entries in this case · all years'));
    for (const other of group) {
      if (other === row) continue;
      related.append(link([shortDate(other.date), other.entity, other.action.title].filter(Boolean).join(' · '),other.profile));
    }
    body.append(related);
  }
  item.append(head,body);
  return item;
}

export function startActions(edition, pageSize) {
  const section = document.getElementById('actions');
  const {rows, cases} = actionIndex(edition);
  if (!section || !rows.length) return;
  const retained = new Set((document.getElementById('authority-counts')?.dataset.retained || '').split(' '));
  const ids = new Set(rows.map(r => r.reg.id));
  const naming = edition.regulators.filter(reg => ids.has(reg.id))
    .sort((a,b)=>a.jurisdiction.localeCompare(b.jurisdiction, 'en-CA'));
  const dated = rows.filter(row => row.date);
  const top = node('div', null, 'action-head');
  const title = node('h2','Published actions');
  title.id = 'actions-title';
  const period = dated.length ? shortDate(dated.at(-1).date) + ' – ' + shortDate(dated[0].date) : 'Dates unavailable';
  top.append(title, node('p', 'Edition ' + (edition.built_at?.slice(0,10) || 'undated') + ' · ' + period));
  const intro = node('p', 'Open a record for dates and sources. Reporting periods vary by authority. ' +
    'A case may have several entries, from a proposed action to an appeal. Each status describes that entry.');
  const filters = node('div', null, 'action-filters');
  const find = field('Search actions','input','action-query');
  const query = find.lastElementChild;
  query.type='search';
  query.placeholder='Name, keyword or status';
  query.spellcheck=false;
  const region = field('Regulator','select','action-regulator');
  const regulator = region.lastElementChild;
  regulator.append(new Option('All with actions (' + naming.length + ')',''));
  for (const reg of naming) regulator.append(new Option(reg.jurisdiction + ' · ' + reg.name, reg.id));
  const date = field('Record year','select','action-year');
  const year = date.lastElementChild;
  const years = yearCounts(rows);
  year.append(new Option('All years',''));
  for (const [y] of years.slice().reverse()) year.append(new Option(yearText(y),y));
  filters.append(find,region,date);

  const chart = node('div',null,'action-years');
  const legend = node('p','Records by year · Select a year to filter. Only years in this edition appear.');
  legend.className='action-caption';
  const bars = node('div');
  bars.id = 'action-bars';
  bars.setAttribute('role','group');
  bars.setAttribute('aria-label','Matching records by year, before filtering on year');
  for (const [y] of years) {
    const bar = button('');
    bar.dataset.year = y;
    bar.setAttribute('aria-controls','action-list');
    bar.append(node('strong'),node('span',null,'action-meter'),node('span',yearText(y)));
    bar.onclick = () => {
      year.value = year.value === y ? '' : y;
      refresh();
    };
    bars.append(bar);
  }
  chart.append(legend,bars);
  const toolbar = node('div', null, 'action-toolbar');
  const count = node('p');
  count.id = 'action-result';
  count.setAttribute('role','status');
  count.tabIndex = -1;
  const clear = button('Clear choices','action-reset');
  const download = button('Download CSV','action-download');
  toolbar.append(count, clear, download);
  const list = node('div');
  list.id = 'action-list';
  const pages = node('div',null,'action-pages');
  const previous = button('← Previous','action-prev'), next = button('Next →','action-next');
  const label = node('span');
  pages.append(previous, label, next);
  section.replaceChildren(top,intro,filters,chart,toolbar,list,pages);
  let visible = [], offset = 0;
  function draw() {
    const end = Math.min(offset + pageSize, visible.length);
    count.textContent = records(visible.length) + (visible.length && year.value ? ' · ' + yearText(year.value) : '') +
      (visible.length > pageSize ? ' · Showing ' + (offset+1) + '–' + end : '');
    list.replaceChildren(...visible.slice(offset,end).map(row => evidence(row,cases.get(row.key),retained)));
    if (!visible.length) list.append(node('p','No matching actions in this selection. Try a shorter search or choose all years.','action-empty'));
    pages.hidden = visible.length <= pageSize;
    label.textContent = 'Page ' + (offset/pageSize + 1) + ' of ' + Math.ceil(visible.length/pageSize);
    previous.disabled = !offset;
    next.disabled = end >= visible.length;
    download.disabled = !visible.length;
  }
  function refresh() {
    const all = filterActions(rows, {regulator:regulator.value, search:query.value});
    const counts = new Map(yearCounts(all));
    const peak = Math.max(1,...counts.values());
    for (const bar of bars.children) {
      const y = bar.dataset.year, n = counts.get(y) || 0;
      const active = year.value === y;
      bar.firstElementChild.textContent = n.toLocaleString('en-CA');
      bar.setAttribute('aria-label',yearText(y) + ' · ' + records(n));
      bar.setAttribute('aria-pressed',String(active));
      bar.disabled=!active && !n;
      bar.style.setProperty('--share', (100 * n / peak)+'%');
    }
    visible = year.value ? all.filter(row => row.year === year.value) : all;
    offset = 0;
    clear.hidden = !(query.value || regulator.value || year.value);
    draw();
  }
  for (const control of [query,regulator,year]) control.addEventListener(control === query ? 'input' : 'change',refresh);
  clear.onclick = () => {
    year.value = regulator.value = query.value = '';
    refresh();
    query.focus();
  };
  function go(by) {
    offset += by;
    draw();
    count.focus({preventScroll:true});
    toolbar.scrollIntoView({block:'start'});
  }
  previous.onclick = () => go(-pageSize);
  next.onclick = () => go(pageSize);
  download.onclick = () => {
    const csv = actionCSV(visible,edition.built_at,'https://coolcode.ca/gamblingregulatorwatch/');
    const address = URL.createObjectURL(new Blob(['\uFEFF',csv],{type:'text/csv;charset=utf-8'}));
    const a = link('Download',address);
    a.download = 'public-actions-' + (edition.built_at?.slice(0,10) || 'edition') + '.csv';
    a.click();
    setTimeout(()=>URL.revokeObjectURL(address),30000);
  };
  refresh();
  section.hidden = false;
  if (location.hash === '#actions') section.scrollIntoView({block:'start'});
}
