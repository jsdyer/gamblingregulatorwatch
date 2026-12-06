"use strict";
{
  const panel = document.querySelector(".directory-search");
  const input = document.querySelector("#operator-filter");
  const authority = document.querySelector("#authority-filter");
  const terms = text => text.normalize("NFKD").toLowerCase().replace(/\p{M}/gu, "")
    .split(/[^\p{L}\p{N}]+/u).filter(Boolean);
  const rows = Array.from(document.querySelectorAll(".record-index > li"), item => ({
    item, text: terms(Array.from(item.children, child => child.textContent).join(" ")).join(" "),
    authorities: item.dataset.authorities.split(" ")
  }));
  function filter() {
    const words = terms(input.value);
    let count = 0;
    for (const {item, text, authorities} of rows) {
      item.hidden = !!((authority?.value && !authorities.includes(authority.value)) ||
        !words.every(word => text.includes(word)));
      if (!item.hidden) count++;
    }
    document.querySelector("#directory-total").textContent = count
      ? count.toLocaleString("en-CA") + " of " + rows.length.toLocaleString("en-CA") + " companies shown."
      : "No match in this collection. Try a shorter legal name or check the official register.";
  }
  panel.hidden = false;
  input.addEventListener("input", filter);
  authority?.addEventListener("change", filter);
  document.querySelector("#clear-directory").addEventListener("click", () => {
    input.value = "";
    if (authority) authority.value = "";
    filter();
    input.focus();
  });
  window.addEventListener("pageshow", filter);
  filter();
}
