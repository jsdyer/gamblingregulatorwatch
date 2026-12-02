(() => {
  const page = document.querySelector('.licence-calendar');
  if (!page) return;
  const search = page.querySelector('#holder-query');
  const category = page.querySelector('#holder-class');
  const month = page.querySelector('#holder-month');
  const groups = [...page.querySelectorAll('tbody[data-month]')];
  const bars = [...page.querySelectorAll('.expiry-bar')];
  function update() {
    const term = search.value.trim().toLocaleLowerCase();
    const counts = new Map();
    let visible = 0;
    for (const group of groups) {
      const byClass = new Map();
      let total = 0;
      const inMonth = !month.value || month.value === group.dataset.month;
      for (const row of group.querySelectorAll('[data-holder]')) {
        const kind = row.dataset.class;
        const matches = row.dataset.holder.toLocaleLowerCase().includes(term)
          && (!category.value || kind === category.value);
        row.hidden = !matches;
        if (matches) {
          byClass.set(kind, (byClass.get(kind) || 0) + 1);
          total += 1;
        }
      }
      counts.set(group.dataset.month, {byClass, total});
      group.hidden = !inMonth || !total;
      if (inMonth) visible += total;
    }
    const largest = Math.max(1, ...[...counts.values()].map(value => value.total));
    for (const bar of bars) {
      const count = counts.get(bar.dataset.month);
      bar.querySelector('.bar-count').textContent = count.total;
      for (const band of bar.querySelectorAll('.band')) {
        band.style.height = (100 * (count.byClass.get(band.dataset.class) || 0) / largest) + '%';
      }
      const name = month.querySelector('option[value="'+bar.dataset.month+'"]').textContent;
      const caption = name + ', ' + count.total + ' matching licence ' + (count.total === 1 ? 'entry' : 'entries');
      bar.setAttribute('aria-label', caption);
      bar.title = caption;
      if (month.value === bar.dataset.month) bar.setAttribute('aria-current', 'true');
      else bar.removeAttribute('aria-current');
    }
    page.querySelector('#holder-status').textContent = visible
      ? visible.toLocaleString() + ' matching licence ' + (visible === 1 ? 'entry.' : 'entries.')
      : 'No matching entries. Try another name, class or month.';
  }
  function setMonthFromHash() {
    month.value = [...month.options].find(option => option.value && location.hash === '#expiry-'+option.value)?.value || '';
    update();
  }
  function storeMonth() {
    const url = new URL(location.href);
    url.hash = month.value ? 'expiry-'+month.value : 'calendar-title';
    history.replaceState(null, '', url);
  }
  for (const bar of bars) {
    bar.addEventListener('click', event => {
      if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      month.value = bar.dataset.month;
      storeMonth();
      update();
    });
  }
  search.addEventListener('input', update);
  category.addEventListener('change', update);
  month.addEventListener('change', () => { storeMonth(); update(); });
  page.querySelector('#clear-holders').addEventListener('click', () => {
    search.value = category.value = month.value = '';
    storeMonth();
    update();
    search.focus();
  });
  window.addEventListener('hashchange', setMonthFromHash);
  page.querySelector('.licence-filters').hidden = false;
  setMonthFromHash();
})();
