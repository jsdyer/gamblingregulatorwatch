"use strict";
{
  const form = document.querySelector(".directory-search");
  const input = document.querySelector("#operator-filter");
  const authority = document.querySelector("#authority-filter");
  const evidence = document.querySelector("#evidence-filter");
  const initial = document.querySelector("#initial-filter");
  const total = document.querySelector("#directory-total");
  const source = document.querySelector("#directory-source");
  const topLink = document.querySelector(".directory-top");
  const number = new Intl.NumberFormat("en-CA");
  const fold = text => text.normalize("NFD").toLowerCase().replace(/\p{M}/gu, "").trim();
  const cols = new Set();
  const rows = Array.from(document.querySelectorAll(".record-index > li"), item => {
    const name = fold(item.firstElementChild.textContent);
    const firstLetter = name.match(/[\p{L}\p{N}]/u)?.[0] || "#";
    const first = /\d/.test(firstLetter) ? "0–9" : firstLetter.toUpperCase();
    cols.add(first);
    const kinds = item.dataset.kinds.split(" ");
    const groups = item.dataset.authorities.split(" ").map((id, i) => {
      const detail = item.children[i + 1];
      const text = fold(detail.textContent);
      return {id, detail, text, kind:kinds[i]};
    });
    return {item, name, first, groups};
  });
  const initials = Array.from(cols).sort().map(key => {
    const option = new Option(key, key);
    initial.append(option);
    return option;
  });

  function filter() {
    // Keep licence references together, including their punctuation.
    const query = fold(input.value);
    const words = query.split(/\s+/);
    const valid = !query || /[\p{L}\p{N}]/u.test(query);
    const id = authority?.value, kind = evidence?.value;
    let count = 0;
    const available = new Map();
    for (const {item, name, first, groups} of rows) {
      let included = false;
      for (const group of groups) {
        const match = valid && (!id || group.id === id) && (!kind || group.kind.includes(kind)) &&
          words.every(word => name.includes(word) || group.text.includes(word));
        // Avoid joining a notice or a number from one jurisdiction to an entry in another.
        if (groups.length > 1 && group.detail.hidden === match) group.detail.hidden = !match;
        if (match) included = true;
      }
      if (included) available.set(first, (available.get(first) || 0) + 1);
      const show = included && (!initial.value || initial.value === first);
      if (item.hidden === show) item.hidden = !show;
      if (show) count++;
    }
    for (const option of initials) {
      const n = available.get(option.value) || 0;
      option.textContent = option.value + " · " + number.format(n);
      option.disabled = !n && !option.selected;
    }
    const summary = !count ? "No match in this collection. Clear a filter or try a shorter name." :
      number.format(count) + " of " + number.format(rows.length) + " profiles shown.";
    total.textContent = summary;
    source.hidden = !id && kind !== "rn";
    source.textContent = kind === "rn" ? "Both records must come from the same authority. " : "";
    if (id) {
      const when = authority.selectedOptions[0].dataset.date;
      const link = document.createElement("a");
      link.href = "../regulators/" + encodeURIComponent(id) + "/";
      link.textContent = "Check authority coverage";
      source.append(when ? "Last successful check " + when + " · " : "", link);
    }
    topLink.hidden = count < 10;
  }
  form.hidden = false;
  document.querySelector(".directory-guide").hidden = false;
  input.addEventListener("input", filter);
  input.addEventListener("keydown", event => {
    if (event.key === "Enter" && !event.isComposing) {
      document.querySelector("#operator-results > li:not([hidden]) a")?.focus();
    }
  });
  for (const select of [authority,initial,evidence]) select?.addEventListener("change", filter);
  document.querySelector("#clear-directory").addEventListener("click", () => {
    for (const field of [input,authority,initial,evidence]) if (field) field.value = "";
    filter();
    input.focus();
  });
  window.addEventListener("pageshow", filter);
  filter();
}
