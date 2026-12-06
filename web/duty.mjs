import {compare} from './duty-model.mjs';

const get = id => document.getElementById(id);
const fields = ['stakes','prizes','loss'].map(get);
const examples = [...document.querySelectorAll('[data-amounts]')];
const pounds = n => n.toLocaleString('en-GB', {style:'currency',currency:'GBP',minimumFractionDigits:Number.isInteger(n)?0:2});
const set = (id, text) => { get(id).textContent = text; };

function render() {
  const values = fields.map(f => f.valueAsNumber);
  const result = compare(values);
  for (const button of examples) button.setAttribute('aria-pressed', String(button.dataset.amounts === values.join(',')));
  document.querySelector('.duty-error').hidden = !!result;
  get('duty-results').hidden = !result;
  if (!result) return;
  const {stakes, prizes, gross, taxable, carry, rates} = result;
  const tax = rates[1].tax / 100;
  set('tax', pounds(tax));
  const pct = stakes ? tax / stakes * 100 : 0;
  const share = pct > 0 && pct < .01 ? 'Under 0.01' : pct.toLocaleString('en-GB',{maximumFractionDigits:2});
  set('effective', stakes ? share + '% of all stakes' : 'No stakes in this period');
  // If payouts exceed stakes the full rail represents prizes and the extra cost is explicit.
  const scale = Math.max(stakes, prizes, 1);
  get('paid').style.width = 100 * prizes / scale + '%';
  get('balance').style.width = 100 * Math.max(gross, 0) / scale + '%';
  set('paid-label', pounds(prizes) + ' in prizes');
  set('balance-label', gross < 0 ? pounds(-gross) + ' paid beyond stakes' : pounds(gross) + ' left after prizes');
  set('basis', pounds(taxable) + ' taxable after losses. ' + pounds(carry) + ' of loss available to carry forward.');
  const rows = rates.map(({rate,tax,remaining}, i) => {
    const row = document.createElement('div');
    const head = document.createElement('strong');
    head.textContent = i ? '40% · From 1 April 2026' : '21% · Immediately before the change';
    const track = document.createElement('div');
    track.className = 'duty-track';
    track.hidden = gross <= 0;
    track.setAttribute('aria-hidden','true');
    const part = document.createElement('i');
    part.style.width = (gross > 0 ? tax / gross : 0) + '%';
    track.append(part);
    const caption = document.createElement('div');
    caption.textContent = pounds(tax / 100) + ' duty · ' + pounds(remaining / 100) + ' operator balance before other costs';
    row.append(head, track, caption);
    return row;
  });
  get('rates').replaceChildren(...rows);
  const delta = rates[1].tax - rates[0].tax;
  set('change', delta ? 'The rate increase adds ' + pounds(delta / 100) + ' in duty for this period.' : 'Neither rate produces a duty bill here.');
}

for (const field of fields) field.addEventListener('input', render);
for (const button of examples) button.addEventListener('click', () => {
  button.dataset.amounts.split(',').forEach((n,i) => {fields[i].value = n;});
  render();
});
examples[0].click();
get('duty-lab').hidden = false;
