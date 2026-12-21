import {websiteHost} from "./lookup-model.mjs";

const form = document.querySelector("#warning-search");
const output = document.querySelector("#warning-results");
const input = document.querySelector("#warning-host");
const reset = document.querySelector("#reset-warnings");
const table = document.querySelector("#warning-table");
const invalid = "Enter a domain such as example.ca or paste a website URL without a username or password.";

function checkedHost() {
  const host = websiteHost(input.value);
  // Discard paths and query strings. Keep a second www label on repeat checks.
  if (host) input.value = host.startsWith("www.") ? "www." + host : host;
  return host;
}

function browseList() {
  const year = document.querySelector("#warning-year");
  const status = document.querySelector("#warning-status");
  const topLink = document.querySelector(".directory-top");
  const rows = Array.from(table.tBodies[0].rows);
  const filter = () => {
    const host = checkedHost();
    if (input.value.trim() && !host) {
      output.textContent = invalid;
      input.setAttribute("aria-invalid", "true");
      topLink.hidden = true;
      table.hidden = true;
      return;
    }
    input.removeAttribute("aria-invalid");
    let found = 0;
    for (const row of rows) {
      row.hidden = !!((host && host !== row.dataset.host) ||
        (year?.value && year.value !== row.cells[1].textContent.slice(0,4)) ||
        (status?.value && status.value !== row.cells[2].textContent));
      if (!row.hidden) found++;
    }
    table.hidden = !found;
    topLink.hidden = found < 10;
    const suffix = host ? " for "+host : "";
    output.textContent = found
      ? found+" of "+rows.length+" entries shown"+suffix+"."
      : "No matches"+suffix+" with these filters. Clear filters or check the other list. Absence does not establish licensing.";
  };
  form.addEventListener("submit", event => { event.preventDefault(); filter(); });
  input.addEventListener("input", () => {
    // Never leave old evidence visible beside a different address.
    if (!input.value.trim()) return filter();
    table.hidden = true;
    topLink.hidden = true;
    output.textContent = "Select Filter list to check this exact host.";
    input.removeAttribute("aria-invalid");
  });
  for (const select of [year,status]) select?.addEventListener("change",filter);
  reset.onclick = () => { form.reset(); filter(); input.focus(); };
  window.addEventListener("pageshow",filter);
  form.hidden = false;
  filter();
}

async function enableLookup() {
  const response = await fetch("../../data/warnings.json");
  if (!response.ok) throw new Error("Unavailable");
  const data = await response.json();
  const lists = Array.from(document.querySelectorAll("[data-warning-id]"), li => {
    const source = data[li.dataset.warningId];
    if (!source || !Array.isArray(source.items) || source.items.length !== Number(li.dataset.count) ||
        !source.items.length || source.checked_at !== li.dataset.date ||
        source.items.some(row => !row.host || !row.evidence || !row.date || !row.status || !row.published_as)) {
      throw new Error("Warning list missing or editions differ");
    }
    return {name: li.querySelector("a").textContent, source, label: li.dataset.dateLabel};
  });
  if (!lists.length || lists.length !== Object.keys(data).length) throw new Error("Source count differs");
  function clear() {
    output.replaceChildren();
    input.removeAttribute("aria-invalid");
  }
  form.addEventListener("submit", event => {
    event.preventDefault();
    clear();
    const host = checkedHost();
    if (!host) {
      output.textContent = invalid;
      input.setAttribute("aria-invalid","true");
      input.focus();
      return;
    }
    const title = document.createElement("strong");
    output.append(title);
    let found = 0;
    for (const {name,source,label} of lists) {
      for (const row of source.items.filter(item => item.host === host)) {
        found++;
        const card = document.createElement("article");
        const heading = document.createElement("h2");
        heading.textContent = name+" · "+row.status;
        const detail = document.createElement("p");
        detail.textContent = label+" "+row.date+" · Checked "+source.checked_at;
        const url = document.createElement("p");
        url.textContent = row.published_as;
        const evidence = document.createElement("a");
        evidence.href = row.evidence;
        evidence.rel = "noreferrer";
        evidence.textContent = "Read the regulator’s record";
        card.append(heading,detail,url,evidence);
        output.append(card);
      }
    }
    title.textContent = found ? found+" exact "+(found===1?"match":"matches")+" for "+host :
      "No exact published host match for "+host+" in these saved lists.";
  });
  input.addEventListener("input",clear);
  reset.onclick = () => { clear(); form.reset(); input.focus(); };
  window.addEventListener("pageshow",clear);
  form.hidden = false;
}

if (table) browseList();
else enableLookup().catch(() => {
  output.textContent = "The combined search is unavailable. Filter either saved list below.";
});
