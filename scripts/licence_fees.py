"""Render the reviewed schedules separately from weekly licensing observations."""
from datetime import date
from html import escape
import json
import re
from model import url

PATH = "licence-fees/"


def roster_example(reg, rows, rates, link):
    """Use the roster status even where a separate certificate was observed."""
    version = reg.get("source_versions", {}).get("licences", {})
    if not version.get("as_of") or not rows:
        return ""
    groups = {"B2C": {}, "B2B": {}}
    for row, slug in rows:
        if row.get("register_status", row["status"]).casefold() != "indefinite":
            continue
        kind = re.search(r"\bB2[BC]\b", row.get("scope", ""))
        number = row.get("licence_id")
        if not kind or not number:
            return "<p>The saved register cannot support a complete split by licence class.</p>"
        receipt = url(row.get("register_record_url") or row["url"])
        entry = link("../records/"+slug+"/", row["entity"])+" · "+link(receipt,number+" (register PDF)")
        groups[kind[0]].setdefault(number, []).append(entry)
    if set(groups["B2C"]) & set(groups["B2B"]):
        return "<p>The same number occurs in both classes. The combined example is unavailable.</p>"
    if not any(groups.values()):
        return ""
    amounts = {"B2C": rates["treasury"] + rates["supervision"], "B2B": rates["supplier"]}
    total = sum(len(group)*amounts[k] for k,group in groups.items())
    source = link(url(version["url"]), "Curaçao register dated "+version["as_of"])
    body = ['<aside class="fee-roster"><h3>What if every licence marked “Indefinite” ran for a full year?</h3>',
            f'<p>At the published rates, those licences together would cost <strong>€{total:,}</strong>. '
            'This illustration assumes one full charge per distinct licence number in each class. '
            'The status alone cannot confirm current validity, months billed or money collected.</p>',
            f'<p>{source} · Only rows with the register status “Indefinite” count. '
            'A separate certificate check does not change that selection.</p>']
    for kind, group in groups.items():
        count, amount = len(group), amounts[kind]
        if not count:
            continue
        body.append(f'<details><summary>{count:,} {kind} × €{amount:,} = €{count*amount:,} · Inspect licences</summary><ul>')
        body.extend('<li>'+" / ".join(group[number])+'</li>' for number in sorted(group))
        body.append('</ul></details>')
    return "".join(body) + '</aside>'


def fee_page(schedules, regs, link, cga_rows=()):
    cards, jumps = [], []
    for rid, item in schedules.items():
        place = item["place"]
        date.fromisoformat(item["checked"])
        if rid not in regs or item["currency"] not in {"CAD", "USD", "EUR", "GBP"}:
            raise ValueError("Unknown fee authority or currency")
        presets = item["presets"]
        if not presets or any(type(n) is not int or n < item["min"] for n in presets):
            raise ValueError("Invalid fee example")
        jumps.append(link("#" + rid, place))
        buttons = "".join(f'<button type="button" class="quiet" data-value="{n}">{n:,}</button>' for n in presets)
        rates = escape(json.dumps(item["rates"], separators=(",", ":")), quote=True)
        references = " · ".join(link(url(address), label) for label,address in item.get("references", []))
        references = " · "+references if references else ""
        cohort = roster_example(regs[rid], cga_rows, item["rates"], link) if rid == "cga" and cga_rows else ""
        cards.append(f'''<section class="fee-card" id="{escape(rid)}" data-rates="{rates}" data-currency="{item["currency"]}">
<p class="fee-place">{escape(place)} · {item["currency"]}</p>
<h2>{escape(item["title"])}</h2><p>{escape(item["summary"])}</p>
<p>{escape(item["note"])}</p>
<div class="fee-demo" hidden>
<div><label for="units-{rid}">{escape(item["label"])}</label>
<input type="number" id="units-{rid}" min="{item["min"]}" step="1" required value="{presets[0]}">
<div class="fee-presets"><span>Try</span>{buttons}</div></div>
<div class="fee-result" aria-live="polite" aria-atomic="true"></div></div>
{cohort}
<p class="fee-source">{link(url(item["url"]), item["source"])}{references} · Reviewed <time>{item["checked"]}</time></p>
<p>{link("../regulators/"+rid+"/", "Explore "+place+" records")} · {link("#compare", "Other schedules ↑")}</p>
</section>''')
    return '''<div class="fees"><p class="fee-place">Public fee schedules</p>
<h1>What does a gambling licence cost?</h1>
<p>Alberta charges an application fee and an annual registration. Ontario charges by registered site. Nevada collects two years up front. Choose a place to see what the payment covers and what can cost extra.</p>
<nav id="compare" aria-label="Choose a fee schedule">''' + "".join(jumps) + '''</nav>
<p><a href="../remote-gaming-duty/">How much UK tax does an online casino pay?</a> Try changing cash prizes or carrying a loss forward.</p>
<p><a href="../regulator-revenue/">How much money do regulators make?</a> Explore two years of accounts for Ontario, Malta and Great Britain.</p>
<p>Each total includes <strong>only the named charges</strong> in the currency shown. Multi-year examples hold rates constant and assume successful approvals. Taxes, professional services and other business costs are extra. A register entry cannot tell us what a company paid. Bars share a scale only within each example.</p>
<p>We review fees separately from the weekly register checks. Follow the dated sources for changes. Your inputs stay in this browser. For a Canadian dollar comparison, enter an amount and date in <a href="https://coolcode.ca/fxreceipt/">FX Receipt</a>.</p>
<noscript>The worked examples and official schedules are below. Enable JavaScript to change the figures.</noscript>''' + "".join(cards) + '</div><script type="module" src="../fees.mjs"></script>'
