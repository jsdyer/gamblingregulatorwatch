// All outputs use a single regulator's native currency. Keep different periods separate.
const number = n => n.toLocaleString('en-CA');
export function fees(id, r, n) {
  if (!Number.isSafeInteger(n) || n < (['ukgc','mga'].includes(id) ? 0 : 1)) return null;
  const row = (title, value, detail) => ({title, value, detail});
  const times = amount => number(n) + ' × ' + number(amount);
  let rows;
  const period = n === 1 ? 'year 1' : 'years 1–'+number(n);
  const later = (years,rate) => number(years)+' × '+number(rate);
  if (id === 'aglc') {
    rows = [row('Total for '+period,r.application+n*r.annual,
      number(r.application)+' application + '+times(r.annual)+' annual registration')];
  } else if (id === 'mgcb') {
    rows = [row('Total for '+period,r.application+r.issue+(n-1)*r.annual,
      number(r.application)+' application + '+number(r.issue)+' issue fee'+
      (n>1?' + '+later(n-1,r.annual)+' for later years':''))];
  } else if (id === 'ngc') {
    const renewals=Math.max(0,n-2);
    rows = [row('Amount due for '+period,r.issue+renewals*r.annual,
      number(r.issue)+' covers years 1 and 2'+(renewals?' + '+later(renewals,r.annual)+' for renewals':''))];
  } else if (id === 'njccc') {
    const balance=r.issueMinimum-r.deposit;
    rows = [row('Minimum total for '+period,r.deposit+balance+(n-1)*r.renewalMinimum+n*r.responsible,
      number(r.deposit)+' deposit + '+number(balance)+' issuance balance'+
      (n>1?' + '+later(n-1,r.renewalMinimum)+' for renewals':'')+
      ' + '+times(r.responsible)+' for responsible gaming')];
  } else if (id === 'cga') {
    rows = [
      row('Consumer licences · full year', n * (r.treasury + r.supervision),
        number(n*r.treasury)+' to the Treasury + '+number(n*r.supervision)+' to the regulator'),
      row('Supplier licences · full year', n*r.supplier, times(r.supplier)+' for supervision')
    ];
  } else if (id === 'agco') {
    rows = [
      row('Selected sites · annual registration', n*r.site, times(r.site)),
      row('One more site · annual registration', (n+1)*r.site, number(n+1)+' × '+number(r.site))
    ];
  } else if (id === 'kahnawake') {
    rows = [
      row('Apply under the 2026 schedule', r.old+n*r.oldPermit, number(r.old)+' + '+times(r.oldPermit)),
      row('Apply from January 1, 2027', r.new+n*r.newPermit, number(r.new)+' + '+times(r.newPermit)),
      row('Ordinary later year · either schedule', r.annual+n*r.annualPermit, number(r.annual)+' + '+times(r.annualPermit))
    ];
  } else if (id === 'mga') {
    // Whole euros times basis points. Round only after summing all marginal slices.
    let rest=n, sum=0;
    const parts=[];
    for (const [width,bps] of r.slices) {
      if (!rest) break;
      const slice=Math.min(width ?? rest,rest);
      sum+=slice*bps;
      parts.push(number(slice)+' × '+(bps/100)+'%');
      rest-=slice;
    }
    const raw=sum/10000, contribution=Math.min(r.cap,Math.max(r.floor,raw));
    const bound=raw<r.floor?' · minimum applies':raw>r.cap?' · cap applies':'';
    rows=[
      row('Annual fee plus contribution',r.fixed+contribution,number(r.fixed)+' fixed + '+number(contribution)+' contribution'),
      row('Contribution alone',contribution,(parts.join(' + ')||'Zero qualifying revenue')+bound)
    ];
  } else if (id === 'ukgc') {
    const [threshold,band,application,base]=r.bands.filter(([min])=>n>=min).at(-1);
    const steps=threshold===r.bands.at(-1)[0]?Math.floor((n-threshold)/r.step):0;
    const annual=base+steps*r.extra;
    rows=[
      row('Standard annual fee · '+band,annual,number(base)+(steps?' + '+number(steps)+' × '+number(r.extra):'')),
      row('Application plus first annual fee',application+annual*r.firstPercent/100,
        number(application)+' application + '+r.firstPercent+'% of '+number(annual))
    ];
  } else throw Error('Unknown fee authority');
  return rows.every(({value})=>Number.isSafeInteger(Math.round(value*100))) ? rows : null;
}
