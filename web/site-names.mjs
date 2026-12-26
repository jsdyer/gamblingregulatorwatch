// Use the credited names on the source rows before cross-register identity
// matching. A shared profile is not proof of a shared parent company.
export function byName(rows) {
  const map = new Map();
  for (const row of rows) {
    if (!row.entity || !row.domain || !row.name) return [];
    if (!map.has(row.entity)) map.set(row.entity, []);
    map.get(row.entity).push(row);
  }
  return [...map].map(([name, sites]) => ({name, sites}))
    .sort((a,b) => b.sites.length-a.sites.length || a.name.localeCompare(b.name,'en-CA'));
}

const get = id => document.getElementById(id);
function node(tag, text) {
  const el = document.createElement(tag);
  el.textContent = text;
  return el;
}
const sites = n => n+' site'+(n===1?'':'s');

export function mountNames(operators, regulator, retained) {
  const section = get('site-names');
  if (!section?.dataset.saved) return;
  const saved = JSON.parse(section.dataset.saved);
  const editions = [saved];
  const profiles = new Map(), rows=[];
  for (const operator of operators) {
    for (const r of operator.licences) if (r.regulator === 'aglc') {
      profiles.set(r.entity,operator.slug);
      rows.push(r);
    }
  }
  if (regulator?.checked_at > saved.day && rows.length === regulator.licence_count && byName(rows).length) {
    editions.unshift({day:regulator.checked_at, rows, url:regulator.register_url});
  }
  const day = get('fold-day'), select = get('fold-select');
  const params = new URLSearchParams(location.search);
  for (const ed of editions) day.add(new Option(ed.day,ed.day));
  day.value = editions.find(ed=>ed.day===params.get('sites'))?.day || editions[0].day;
  let grouped = params.get('count') === 'names';
  let groups, shared, edition;
  function setup() {
    edition = editions.find(ed=>ed.day===day.value);
    groups = byName(edition.rows);
    shared = groups.filter(g=>g.sites.length>1);
    if (!groups.length) return;
    get('fold-date').textContent = 'Observed '+edition.day+
      (retained && edition.day===regulator?.checked_at ? ' · Last saved listing. The latest check was incomplete.' :
        edition===saved?' · Saved example':' · Latest saved listings');
    get('fold-source').href = edition.url;
    select.replaceChildren(...groups.map((g,i)=>new Option(g.name+' · '+sites(g.sites.length),i)));
    const chosen = groups.findIndex(g=>g.sites.some(r=>r.domain===params.get('host')));
    select.selectedIndex = Math.max(0,chosen);
    get('fold-next').hidden = shared.length<2;
    section.hidden = get('fold-invite').hidden = false;
    get('fold-invite').textContent = sites(edition.rows.length)+' in Alberta. How many operator names? ↓';
    get('fold-title').textContent = sites(edition.rows.length)+'. How many operator names?';
    draw();
  }
  function inspect() {
    const group = groups[select.selectedIndex];
    for (const button of get('fold-grid').children) {
      button.setAttribute('aria-pressed',String(+button.dataset.group===select.selectedIndex));
    }
    const record = get('fold-record');
    const slug = profiles.get(group.name);
    record.hidden = !slug;
    if (slug) record.href = './records/'+encodeURIComponent(slug)+'/';
    get('fold-list').replaceChildren(...group.sites.map(r=>{
      const li=node('li','');
      li.append(node('strong',r.name),node('span',r.domain));
      return li;
    }));
    const link = new URL(location.pathname,location.origin);
    link.searchParams.set('sites',edition.day);
    link.searchParams.set('count',grouped?'names':'rows');
    link.searchParams.set('host',group.sites[0].domain);
    link.hash='site-names';
    get('fold-link').href = link.href;
  }
  function draw() {
    get('fold-rows').setAttribute('aria-pressed',String(!grouped));
    get('fold-groups').setAttribute('aria-pressed',String(grouped));
    const multi = shared.reduce((n,g)=>n+g.sites.length,0);
    get('fold-reading').replaceChildren(
      node('strong',grouped?groups.length:edition.rows.length),
      node('span',grouped?'distinct operator names':'site listings'),
      node('p',grouped?'Each number counts sites under one name.':'Each square is one listing. Pick a square to find every site using the same operator name.'));
    get('fold-why').textContent = grouped
      ? shared.length+' names cover '+sites(multi)+'. '+(groups.length-shared.length)+' names appear just once.'
      : 'The highlighted listings all name '+groups[select.selectedIndex].name+'. Group the sites to see how many names recur.';
    const grid = get('fold-grid');
    const buttons = groups.flatMap((g,i)=>(grouped?[g.sites[0]]:g.sites).map(r=>{
      const b=node('button',grouped?g.sites.length:'');
      b.type='button';
      b.dataset.group=i;
      b.title=grouped?g.name+' · '+sites(g.sites.length):r.name+' · '+g.name;
      b.setAttribute('aria-label',b.title);
      b.tabIndex=-1;
      b.onclick=()=>{select.selectedIndex=i; highlight();};
      b.onkeydown=event=>{
        const moves = {ArrowRight:1,ArrowDown:1,ArrowLeft:-1,ArrowUp:-1};
        if (!Object.hasOwn(moves,event.key)) return;
        event.preventDefault();
        const next = buttons[(buttons.indexOf(b)+moves[event.key]+buttons.length)%buttons.length];
        b.tabIndex=-1;
        next.tabIndex=0;
        next.focus();
      };
      return b;
    }));
    buttons[0].tabIndex=0;
    grid.replaceChildren(...buttons);
    inspect();
  }
  function highlight() {
    inspect();
    if (!grouped) get('fold-why').textContent = sites(groups[select.selectedIndex].sites.length)+' under '+groups[select.selectedIndex].name+'. Group the sites to see how many names recur.';
  }
  day.onchange=setup;
  get('fold-rows').onclick=()=>{grouped=false;draw();};
  get('fold-groups').onclick=()=>{grouped=true;draw();};
  select.onchange=highlight;
  get('fold-next').onclick=()=>{
    select.selectedIndex=select.selectedIndex>=shared.length-1?0:select.selectedIndex+1;
    highlight();
  };
  setup();
}
