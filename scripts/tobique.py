"""Build an accessible expiry calendar from the Commission's holder table."""
from collections import defaultdict
from datetime import date
from html import escape


def month_name(month):
    return date.fromisoformat(month + "-01").strftime("%B %Y") if month else "Date unavailable"


def tobique_calendar(operators, reg, link):
    months = defaultdict(list)
    holders = set()
    for op in operators:
        for row in op["licences"]:
            if row["regulator"] != "tobique":
                continue
            expiry = row.get("expiry_date", "")
            # Editions saved before licence_class was added begin scope with the published class.
            category = row.get("licence_class") or row.get("scope", "").partition(" ")[0]
            if category not in {"B2B", "B2C"}:
                category = "Unspecified"
            months[expiry[:7]].append((row["entity"], op["slug"], category, expiry))
            holders.add(row["entity"])
    if not months:
        return ""
    keys = sorted(months, key=lambda month: (not month, month))
    total = sum(len(group) for group in months.values())
    highest = max(len(group) for group in months.values())
    bars, groups, options = [], [], []
    categories = sorted({row[2] for group in months.values() for row in group})
    for month in keys:
        group = sorted(months[month], key=lambda r: (r[3], r[0].casefold(), r[2]))
        key = month or "undated"
        full = month_name(month)
        short = date.fromisoformat(month + "-01").strftime("%b") if month else "No date"
        counts = {c: sum(row[2] == c for row in group) for c in categories}
        parts = "".join(f'<i class="band band-{c}" data-class="{c}" style="height:{100*n/highest:.3f}%"></i>'
                        for c, n in counts.items())
        bars.append(f'<a class="expiry-bar" href="#expiry-{key}" data-month="{key}" aria-label="{full}, {len(group)} licence entries" title="{full}, {len(group)} entries">'
                    f'<span class="bar-count">{len(group)}</span><span class="bar-track" aria-hidden="true">{parts}</span>'
                    f'<span class="bar-month">{short}</span><small>{month[:4]}</small></a>')
        options.append(f'<option value="{key}">{full}</option>')
        rows = []
        for name, slug, category, expiry in group:
            rows.append(f'<tr data-holder="{escape(name,quote=True)}" data-class="{category}">'
                        f'<td>{link("../../records/"+slug+"/",name)}</td><td>{category}</td>'
                        f'<td>{escape(expiry or "Unavailable")}</td></tr>')
        groups.append(f'<tbody id="expiry-{key}" data-month="{key}"><tr class="month-heading"><th colspan="3" scope="rowgroup">{full}</th></tr>'
                      + "".join(rows) + '</tbody>')
    date_seen = reg.get("source_versions", {}).get("licences", {}).get("observed") or reg["checked_at"]
    legend = {"B2B": "B2B · suppliers", "B2C": "B2C · operators", "Unspecified": "Class unavailable"}
    holder_unit = "company" if len(holders) == 1 else "companies"
    legend_html = "".join(f'<li><i class="band-{c}"></i>{legend[c]}</li>' for c in categories)
    classes = "".join(f'<option value="{c}">{legend[c]}</option>' for c in categories)
    return f'''<section class="licence-calendar" aria-labelledby="calendar-title">
<div class="expiry-desk"><h2 id="calendar-title">Published licence expiries</h2>
<p>The holder list observed on <time>{escape(date_seen)}</time> contains <strong>{total:,} entries</strong> for {len(holders):,} named {holder_unit}. A company can appear under both licence classes.</p>
<p>Choose a month to see the holders whose listed expiry falls there. A published expiry is a register entry. Renewal and enforcement decisions require their own evidence. Search by legal company name here. The Commission publishes website warnings in a separate list.</p>
<ul class="chart-key">{legend_html}</ul><div class="expiry-bars">{"".join(bars)}</div></div>
<p>{link("https://coolcode.ca/field-notes/checking-a-tobique-gaming-licence/", "Compare Castle Point Limitada’s two licence entries")} to see how the B2C operator and B2B supplier rows each carry their own expiry date.</p>
<div class="licence-filters" hidden><label>Holder name<input id="holder-query" type="search" autocomplete="off" placeholder="Search the listed company names"></label>
<label>Licence class<select id="holder-class"><option value="">All classes</option>{classes}</select></label>
<label>Expiry month<select id="holder-month"><option value="">All months</option>{"".join(options)}</select></label>
<button id="clear-holders" type="button" class="quiet">Clear filters</button></div>
<p id="holder-status" role="status">{total:,} licence entries.</p>
<table class="holder-table"><thead><tr><th scope="col">Listed company</th><th scope="col">Class</th><th scope="col">Published expiry</th></tr></thead>{"".join(groups)}</table>
<p>{link(reg["register_url"],"Open the Commission’s current licence holder list")} · {link("../../records/warnings/tobique/","Check Tobique domain warnings")}</p></section>
<script defer src="../../tobique.js"></script>'''
