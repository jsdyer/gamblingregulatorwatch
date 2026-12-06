import {fees} from './fee-model.mjs';

function element(tag,text) {
  const el=document.createElement(tag);
  el.textContent=text;
  return el;
}

for (const card of document.querySelectorAll('.fee-card')) {
  const input=card.querySelector('input');
  const result=card.querySelector('.fee-result');
  const rates=JSON.parse(card.dataset.rates);
  const money=new Intl.NumberFormat('en-CA',{
    style:'currency', currency:card.dataset.currency, currencyDisplay:'code',
    minimumFractionDigits:0, maximumFractionDigits:2
  });
  const buttons=card.querySelectorAll('button[data-value]');
  function draw() {
    const n=input.valueAsNumber;
    const rows=input.validity.valid && fees(card.id,rates,n);
    input.setAttribute('aria-invalid',String(!rows));
    for (const button of buttons) button.classList.toggle('chosen',Number(button.dataset.value)===n);
    if (!rows) {
      result.textContent='Enter a whole number of at least '+input.min+' within the calculator’s precision.';
      return;
    }
    const max=Math.max(...rows.map(r=>r.value));
    result.replaceChildren(...rows.map(({title,value,detail})=>{
      const block=document.createElement('div');
      const bar=document.createElement('span');
      bar.className='fee-bar';
      bar.style.setProperty('--share',100*value/max+'%');
      bar.setAttribute('aria-hidden','true');
      block.append(element('span',title),element('strong',money.format(value)));
      if (rows.length>1) block.append(bar);
      block.append(element('small',detail));
      return block;
    }));
  }
  for (const button of buttons) button.addEventListener('click',()=>{
    input.value=button.dataset.value;
    draw();
  });
  input.addEventListener('input',draw);
  draw();
  card.querySelector('.fee-demo').hidden=false;
}
