import {queryKind, websiteHost, normalize, matchDetails} from './lookup-model.mjs';

const get = key=>document.getElementById(key);
const node = (tag,text)=>{
  const item=document.createElement(tag);
  item.textContent=text;
  return item;
};

// The suggestion list contains public labels only. A pasted URL is never
// turned into a link, used as a request target or copied into page history.
export function setupFinder({index, regulators, settings, search, preview}) {
  const form=get('quick-search'), input=get('quick-query'), list=get('shortlist');
  const alert=get('quick-error'), hint=get('quick-hint');
  const all=[...regulators.values()], none=new Set();
  const fullPlaceholder=input.placeholder, small=matchMedia('(max-width:540px)');
  const sizeHint=()=>{input.placeholder=small.matches?'Name, licence or website':fullPlaceholder;};
  sizeHint();
  small.addEventListener('change',sizeHint);
  const setError=text=>{
    alert.hidden=!text;
    alert.textContent=text;
    input.setAttribute('aria-invalid',String(Boolean(text)));
  };
  let selected=-1, items=[];
  function close() {
    list.hidden=true;
    selected=-1;
    input.setAttribute('aria-expanded','false');
    input.removeAttribute('aria-activedescendant');
    list.replaceChildren();
    hint.textContent='';
  }
  function showHost(value) {
    const host=websiteHost(value);
    if (!host) return;
    close();
    input.value='';
    get('site-input').value=host;
    get('site-form').requestSubmit();
    get('website-check').scrollIntoView({block:'start'});
  }
  function choose(i) {
    const choice=items[i];
    if (!choice) return;
    close();
    if (choice.host) return showHost(choice.host);
    if (choice.regulator) {
      input.value=choice.regulator.jurisdiction;
      search('',choice.regulator.id,'');
      return;
    }
    input.value=choice.operator.name;
    search(input.value,'','');
    preview(choice.operator,true);
  }
  function suggest() {
    close();
    setError('');
    const term=normalize(input.value), kind=queryKind(input.value);
    if (kind==='invalid' || term.length<2) return;
    if (kind==='host') {
      const host=websiteHost(input.value);
      items=[{title:host, note:'Check this exact host in listings and warnings',host}];
    } else {
      const matches=[];
      const areas=all.filter(reg=>[reg.id,reg.jurisdiction,reg.name].some(text=>normalize(text).includes(term)));
      for (const [operator,record] of index) {
        const info=matchDetails(record,term,none);
        if (info) matches.push({operator,info,record});
      }
      matches.sort((a,b)=>a.info.rank-b.info.rank);
      const authorities=areas.slice(0,Math.min(settings.suggested_regulators,settings.suggestions)).map(reg=>({title:reg.jurisdiction,note:reg.name,regulator:reg}));
      items=authorities.concat(matches.slice(0,settings.suggestions-authorities.length).map(({operator,info,record})=>{
        const where=[...record.ids].map(id=>regulators.get(id).jurisdiction).join(' · ');
        const matched=info.reference || info.alias;
        return {title:operator.name, note:matched?matched+' · '+where:where, operator};
      }));
    }
    if (!items.length) {
      hint.textContent='No suggestions. Press Enter to search all included names.';
      return;
    }
    list.replaceChildren(...items.map((item,i)=>{
      const option=node('li','');
      option.id='suggestion-'+i;
      option.setAttribute('role','option');
      option.setAttribute('aria-selected','false');
      option.append(node('strong',item.title),node('small',item.note));
      option.onmousedown=e=>e.preventDefault();
      option.onclick=()=>choose(i);
      return option;
    }));
    list.hidden=false;
    input.setAttribute('aria-expanded','true');
    hint.textContent=items.length+' suggestions. Use arrow keys to choose or press Enter to search.';
  }
  input.addEventListener('input',suggest);
  input.addEventListener('focus',suggest);
  input.addEventListener('keydown',e=>{
    if (e.isComposing) return;
    if (e.key==='Escape' && !list.hidden) {e.preventDefault();close();return;}
    if (e.key!=='ArrowDown' && e.key!=='ArrowUp') return;
    if (list.hidden) suggest();
    if (list.hidden) return;
    e.preventDefault();
    const offset=e.key==='ArrowDown'?1:-1;
    selected=selected===-1 ? (offset===1?0:items.length-1) : (selected+items.length+offset)%items.length;
    Array.from(list.children).forEach((li,i)=>li.setAttribute('aria-selected',String(i===selected)));
    input.setAttribute('aria-activedescendant',list.children[selected].id);
    list.children[selected].scrollIntoView({block:'nearest'});
  });
  form.addEventListener('focusout',e=>{if (!form.contains(e.relatedTarget)) close();});
  document.addEventListener('pointerdown',e=>{if (!form.contains(e.target)) close();});
  form.onsubmit=e=>{
    e.preventDefault();
    if (!list.hidden && selected>=0) return choose(selected);
    close();
    const value=input.value.trim(), kind=queryKind(value);
    if (kind==='host') return showHost(value);
    if (kind==='invalid' || kind==='empty') {
      input.focus();
      setError(kind==='empty'?'Enter a name, licence number or website.':'Enter only the website name, without login details, or search a company or licence number.');
      return;
    }
    search(value,'','');
  };
  const ref=[...index.values()].find(row=>row.references.length)?.references[0]?.text;
  if (ref) {
    get('example-licence').hidden=false;
    get('example-licence').onclick=()=>{setError('');close();input.value=ref;search(ref,'','');};
  }
  hint.textContent='';
  if (document.activeElement===input && input.value) suggest();
  form.hidden=false;
}
