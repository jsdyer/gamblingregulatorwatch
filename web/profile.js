// A citation identifies the dated collection and directs the reader to its sources.
// Use the published canonical URL so arbitrary query strings never enter the text.
(() => {
  const root = document.querySelector('.dossier');
  if (!root) return;
  const print = root.querySelector('#print-record');
  const copy = root.querySelector('#copy-citation');
  const status = root.querySelector('#citation-response');
  print.onclick = () => window.print();
  copy.onclick = async () => {
    const canonical = document.querySelector('link[rel=canonical]').href;
    const lines = [
      root.querySelector('h1').textContent + ' — Gambling Regulator Watch, CoolCode.ca.',
      'Collection dated ' + root.querySelector('.file-meta time').dateTime + '.',
      canonical
    ];
    for (const check of root.querySelectorAll('.source-check')) {
      const warning = check.querySelector('.file-alert');
      lines.push(check.querySelector('h3').textContent + ' · ' +
        check.querySelector('.check-date').textContent + '.' +
        (warning ? ' ' + warning.textContent.trim() : ''));
    }
    for (const item of root.querySelectorAll('.certificate-panel li')) {
      lines.push('Individual certificate · ' + item.textContent);
    }
    const text = lines.join('\n');
    try {
      await navigator.clipboard.writeText(text);
      status.textContent = 'Citation copied with the collection date, profile link and source checks.';
    } catch {
      const field = document.createElement('textarea');
      field.readOnly = true;
      field.setAttribute('aria-label', 'Operator record citation');
      field.value = text;
      status.replaceChildren('Select and copy this citation.', field);
      field.focus();
      field.select();
    }
  };
  copy.hidden = print.hidden = false;
})();
