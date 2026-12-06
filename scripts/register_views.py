"""Show what each authority's saved licence rows can establish about dates."""
from collections import defaultdict
from datetime import date
from html import escape
from model import url


# "end_date" in the Dutch register is the end of the permission term.
# In the British register it can instead record when a particular activity stopped.
DATE_FIELDS = {
    "tobique": ("expiry_date", "Listed expiries", "See expiry months and holders"),
    "cga": ("expiry_date", "Listed expiries", "See expiry years and holders"),
    "ksa": ("end_date", "Permission term ends", "See term-end years and holders"),
}

DATE_NOTES = {
    "kahnawake": "This edition records the permit list observation. It has no individual permit expiries.",
    "agco": "The iGaming Ontario directory supplies a roster date. This edition has no individual operator expiries.",
    "ukgc": "The export records activity start and end dates. An activity can end by surrender, revocation or lapse.",
    "acma": "These records identify services and their licensing authorities. This edition has no individual licence expiries.",
    "mga": "The included verification seals record licence status on observation. This edition has no individual licence expiries.",
}


def licence_rows(operators):
    by_regulator = defaultdict(list)
    for operator in operators:
        for row in operator["licences"]:
            by_regulator[row["regulator"]].append((row, operator["slug"]))
    return by_regulator


def source_date(regulator):
    version = regulator.get("source_versions", {}).get("licences", {})
    if version.get("as_of"):
        return "Register dated " + version["as_of"]
    return "Source checked " + (version.get("observed") or regulator["checked_at"])


def register_picker(regulators, rows, link, schedules=()):
    options, panels = [], []
    # Keep the Canadian sources together and first, including Indigenous authorities.
    def order(reg):
        region = 0 if reg["id"] in {"aglc","agco","kahnawake","tobique"} else 1 if "United States" in reg["jurisdiction"] else 2
        return region, reg["jurisdiction"].casefold()
    previous = None
    for regulator in sorted(regulators, key=order):
        group = order(regulator)[0]
        if group != previous:
            options.append('<strong class="region-label">'+["Canada","United States","Other jurisdictions"][group]+'</strong>')
            previous = group
        rid = regulator["id"]
        route = "./regulators/" + rid + "/"
        region = regulator["jurisdiction"].removesuffix(", Canada").removesuffix(", United States")
        key = escape(rid, quote=True)
        is_first = not panels
        selected = ' aria-current="true"' if is_first else ''
        hidden = '' if is_first else ' hidden'
        options.append(f'<a href="{escape(route, quote=True)}" data-source="{key}"{selected}>{escape(region)}</a>')
        counts = "".join(f'<div><dt>{caption}</dt><dd>{regulator[field]:,}</dd></div>'
                         for field, caption in [("operator_count", "Named entities"), ("licence_count", escape(regulator.get("listing_label", "Licence entries"))),
                                                ("action_count", "Action records")])
        if rid in DATE_FIELDS:
            field, label, chart_label = DATE_FIELDS[rid]
            count = sum(bool(row.get(field)) for row, _ in rows.get(rid, []))
            total = len(rows.get(rid, []))
            text = f'{label} appear on {count:,} of {total:,} included entries.'
            anchor = "#calendar-title" if rid == "tobique" else "#licence-dates"
            more = link(route + anchor, chart_label) if total else link(route, "Open authority profile")
        else:
            text = DATE_NOTES.get(rid, "See the authority profile for the dates and scope of these records.")
            more = link(route, "Open authority profile")
        if regulator.get("lookup"):
            text = regulator["role"] + " This collection covers listings only. No enforcement review is included."
            more = link(route, regulator["lookup"])
        if key in schedules:
            more += " · " + link("./licence-fees/#"+key, "Explore licence fees")
        if key == "ukgc":
            more += " · " + link("./remote-gaming-duty/", "Compare UK casino duty")
        panels.append(f'<div data-source-panel="{key}"{hidden}><h3>{escape(regulator["name"])}</h3>'
                      f'<dl>{counts}</dl><p>{escape(text)}</p><div class="source-links">{more}'
                      f' · {link(regulator["register_url"], "Official register")}</div>'
                      f'<p class="source-edition">{escape(source_date(regulator))}</p></div>')
    return ('<section class="source-picker" aria-labelledby="source-title"><h2 id="source-title">Explore a register</h2>'
            '<p>Choose a jurisdiction. Each directory counts different things.</p>'
            '<nav aria-label="Choose a jurisdiction">' + "".join(options) + '</nav>'
            '<div class="source-panel" aria-live="polite">' + "".join(panels) + '</div></section>')


def year_chart(reg, rows, link):
    rid = reg["id"]
    field, label, _ = DATE_FIELDS[rid]
    if not rows:
        return ""
    groups = defaultdict(list)
    for row, slug in rows:
        day = row.get(field)
        year = str(date.fromisoformat(day).year) if day else ""
        groups[year].append((row, slug))
    dated = len(rows) - len(groups.get("", []))
    high = max((len(entries) for year, entries in groups.items() if year), default=1)
    source = reg.get("source_versions", {}).get("licences", {}).get("url") or reg["register_url"]
    hint = ("The Curaçao roster includes past and ongoing statuses. A recorded expiry does not establish current status."
            if rid == "cga" else "The Kansspelwijzer lists permission terms for multiple activities, including online games, lotteries and land-based permissions.")
    chunks = [f'<section id="licence-dates" class="register-years"><h2>{escape(label)} by year</h2>'
              f'<p>{dated:,} of {len(rows):,} included entries have a date in this field. {escape(hint)}</p>'
              f'<p>{escape(source_date(reg))} · {link(url(source), "Official register")}.</p>'
              '<p>Select a year to see its holders, dates and source records.</p>']
    for year, entries in sorted(groups.items(), key=lambda item: (not item[0], item[0])):
        heading = year or "No listed date"
        # Rows without dates stay outside the time scale.
        length = f'{len(entries) / high:.1%}' if year else '0%'
        marker = f'<span class="year-track" aria-hidden="true"><i style="width:{length}"></i></span>' if year else '<span></span>'
        unit = "entry" if len(entries) == 1 else "entries"
        chunks.append(f'<details><summary><span>{escape(heading)}</span>'
                      f'{marker}<span>{len(entries):,} {unit}</span></summary><ul id="register-year-{year or "undated"}">')
        for row, slug in sorted(entries, key=lambda item: (item[0].get(field) or "", item[0]["entity"].casefold())):
            title = row["entity"] + (" · " + str(row["licence_id"]) if row.get("licence_id") else "")
            day = row.get(field) or "No listed date"
            href = row.get("register_record_url") or row["url"]
            chunks.append('<li>' + link("../../records/" + slug + "/", title) + ' · ' + escape(day)
                          + ' · ' + escape(row["status"]) + ' · ' + link(url(href), "Source") + '</li>')
        chunks.append('</ul></details>')
    return ''.join(chunks) + '</section>'
