"""Build an accessible expiry calendar from the Commission's holder table."""
from collections import defaultdict
from datetime import date
from html import escape


def month_name(month):
    return date.fromisoformat(month + "-01").strftime("%B %Y") if month else "Date unavailable"


CLASSES = {"B2B": "B2B · suppliers", "B2C": "B2C · operators", "Unspecified": "Class unavailable"}


def grouped_expiries(operators):
    months = defaultdict(list)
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
    return dict(sorted(months.items(), key=lambda item: (not item[0], item[0])))


def observation_date(reg):
    return reg.get("source_versions", {}).get("licences", {}).get("observed") or reg["checked_at"]


def expiry_bar(month, counts, highest, href, current=False):
    key = month or "undated"
    full = month_name(month)
    short = date.fromisoformat(month + "-01").strftime("%b") if month else "No date"
    total = sum(counts.values())
    unit = "entry" if total == 1 else "entries"
    bands = "".join(f'<i class="band band-{c}" data-class="{c}" style="height:{100*n/highest:.3f}%"></i>'
                    for c, n in counts.items())
    active = ' aria-current="true"' if current else ''
    label = f"{full}, {total} licence {unit}"
    return (f'<a class="expiry-bar" href="{escape(href, quote=True)}" data-month="{key}"{active} '
            f'aria-label="{label}" title="{label}"><span class="bar-count">{total}</span>'
            f'<span class="bar-track" aria-hidden="true">{bands}</span><span class="bar-month">{short}</span>'
            f'<small>{month[:4]}</small></a>')


def class_counts(group, categories):
    return {category: sum(row[2] == category for row in group) for category in categories}


def chart_key(categories):
    return '<ul class="chart-key">' + "".join(
        f'<li><i class="band-{c}"></i>{CLASSES[c]}</li>' for c in categories) + '</ul>'


def homepage_calendar(operators, reg, link):
    months = grouped_expiries(operators)
    if not months:
        return ""
    categories = sorted({row[2] for group in months.values() for row in group})
    largest = max(len(group) for group in months.values())
    # Use the most populated month, breaking ties in calendar order.
    selected = next(month for month, group in months.items() if len(group) == largest)
    bars, details = [], []
    for month, group in months.items():
        key = month or "undated"
        counts = class_counts(group, categories)
        href = "./regulators/tobique/#expiry-" + key
        bars.append(expiry_bar(month, counts, largest, href, current=month == selected))
        summary = " · ".join(f"{n} {c}" for c, n in counts.items() if n)
        holder, slug, _, _ = min(group, key=lambda row: row[0].casefold())
        hidden = " hidden" if month != selected else ""
        details.append(f'<div data-expiry-detail="{key}"{hidden}><strong>{month_name(month)}</strong> '
                       f'<span>{summary}</span> {link(href, "See holder names →")}'
                       f'<p>Listed holder · {link("./records/" + slug + "/", holder)}</p></div>')
    observed = escape(observation_date(reg))
    return f'''<section class="expiry-desk home-calendar" aria-labelledby="home-calendar-title">
<h2 id="home-calendar-title">Tobique licence expiries</h2>
<p>Choose a month to inspect the expiry dates listed by the Commission.</p>{chart_key(categories)}
<div class="expiry-bars">{"".join(bars)}</div>
<div class="expiry-detail" aria-live="polite">{"".join(details)}</div>
<p class="snapshot">{link(reg["register_url"], "Official holder list")} · Observed <time>{observed}</time>. Counts are licence entries. Renewal decisions are recorded separately.</p></section>'''


def tobique_calendar(operators, reg, link):
    months = grouped_expiries(operators)
    if not months:
        return ""
    holders = {row[0] for group in months.values() for row in group}
    total = sum(len(group) for group in months.values())
    highest = max(len(group) for group in months.values())
    bars, groups, options = [], [], []
    categories = sorted({row[2] for group in months.values() for row in group})
    for month, unsorted in months.items():
        group = sorted(unsorted, key=lambda r: (r[3], r[0].casefold(), r[2]))
        key = month or "undated"
        full = month_name(month)
        bars.append(expiry_bar(month, class_counts(group, categories), highest, "#expiry-" + key))
        options.append(f'<option value="{key}">{full}</option>')
        rows = []
        for name, slug, category, expiry in group:
            rows.append(f'<tr data-holder="{escape(name,quote=True)}" data-class="{category}">'
                        f'<td>{link("../../records/"+slug+"/",name)}</td><td>{category}</td>'
                        f'<td>{escape(expiry or "Unavailable")}</td></tr>')
        groups.append(f'<tbody id="expiry-{key}" data-month="{key}"><tr class="month-heading"><th colspan="3" scope="rowgroup">{full}</th></tr>'
                      + "".join(rows) + '</tbody>')
    date_seen = observation_date(reg)
    holder_unit = "company" if len(holders) == 1 else "companies"
    classes = "".join(f'<option value="{c}">{CLASSES[c]}</option>' for c in categories)
    return f'''<section class="licence-calendar" aria-labelledby="calendar-title">
<div class="expiry-desk"><h2 id="calendar-title">Published licence expiries</h2>
<p>The holder list observed on <time>{escape(date_seen)}</time> contains <strong>{total:,} entries</strong> for {len(holders):,} named {holder_unit}. A company can appear under both licence classes.</p>
<p>Choose a month to see the holders whose listed expiry falls there. A published expiry is a register entry. Renewal and enforcement decisions require their own evidence. Search by legal company name here. The Commission publishes website warnings in a separate list.</p>
{chart_key(categories)}<div class="expiry-bars">{"".join(bars)}</div></div>
<p>{link("https://coolcode.ca/field-notes/checking-a-tobique-gaming-licence/", "Compare Castle Point Limitada’s two licence entries")} to see how the B2C operator and B2B supplier rows each carry their own expiry date.</p>
<div class="licence-filters" hidden><label>Holder name<input id="holder-query" type="search" autocomplete="off" placeholder="Search the listed company names"></label>
<label>Licence class<select id="holder-class"><option value="">All classes</option>{classes}</select></label>
<label>Expiry month<select id="holder-month"><option value="">All months</option>{"".join(options)}</select></label>
<button id="clear-holders" type="button" class="quiet">Clear filters</button></div>
<p id="holder-status" role="status">{total:,} licence entries.</p>
<table class="holder-table"><thead><tr><th scope="col">Listed company</th><th scope="col">Class</th><th scope="col">Published expiry</th></tr></thead>{"".join(groups)}</table>
<p>{link(reg["register_url"],"Open the Commission’s current licence holder list")} · {link("../../records/warnings/tobique/","Check Tobique domain warnings")}</p></section>
<script defer src="../../tobique.js"></script>'''
