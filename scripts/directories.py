"""Readable, source-linked pages for the authority files and review inbox."""
from html import escape
from tobique import tobique_calendar
from paused import pause_notice
from cga_profile import certificate_panel
from licence_fees import PATH as FEE_PATH
from register_views import year_chart


def independent_note(checks, rid):
    item = checks.get("independent_checks", {}).get(rid)
    if not item:
        return ""
    title = "Independent check" if item["kind"] == "direct" else "Partial check"
    return (f'<p><strong>{title} · {escape(item["checked_at"][:10])}</strong> '
            f'{escape(item["note"])}</p>')


def has_name_index(rid, reg):
    # Other registers already link their records by year, month or name.
    return (rid not in {"cga", "ksa", "tobique", "mga"} and not reg.get("lookup")
            and reg["operator_count"] > 0)


def write_directories(stage, ed, checks, render_page, link, put, register_rows, schedules, accounts):
    regs = {r["id"]: r for r in ed["regulators"]}
    urls = ["regulators/"]
    cards = []
    for rid, reg in regs.items():
        route = f"regulators/{rid}/"
        urls.append(route)
        enc = lambda value: escape(str(value),quote=True)
        title = reg["name"]+" — licence and enforcement records"
        current = reg.get("checked_at") or ed["built_at"]
        description = reg["coverage"]
        if reg.get("lookup"):
            title = reg["lookup"]
        if rid == "tobique":
            title = "Tobique gaming licence lookup by company"
            description = "Look up a Tobique gambling licence by company. Compare operator and supplier expiry dates, check website warnings and verify the listing with the Commission."
        if rid == "mga":
            title = "Malta Gaming Authority (MGA) licence lookup and enforcement records"
            description = ("Search the included Malta gaming records by company or licence number. "
                           "Read dated decisions and follow the official MGA register to verify a listing.")
        heading = title if reg.get("lookup") or rid in {"tobique", "mga"} else reg["name"]
        sections = [f'<h1>{enc(heading)}</h1><p>{enc(reg["jurisdiction"])} · Snapshot dated {enc(current)}</p>',
                    f'<p>{enc(reg["role"])}</p>',
                    f'<p>{link(reg["register_url"],"Official register")}',]
        if rid == "tobique":
            sections[1] = (f'<p>The {enc(reg["name"])} lists remote gambling operators and suppliers. '
                           'Use this dated copy to find a company, then check the official register for its current entry.</p>')
            if reg.get("enforcement_url"):
                sections[-1] += " · "+link(reg["enforcement_url"],"Official website warnings")
        elif reg.get("enforcement_url"):
            sections[-1] += " · "+link(reg["enforcement_url"],"Official enforcement source")
        if reg.get("lookup"):
            sections[1] = '<p><strong>'+enc(reg["name"])+'</strong> · '+enc(reg["role"])+'</p>'
        if reg.get("context_url"):
            sections[-1] += " · "+link(reg["context_url"], reg["context_label"])
        if has_name_index(rid, reg):
            sections[-1] += " · " + link("#profiles", "Find a name in these records")
        sections[-1] += "</p>"
        if rid in schedules:
            fee = schedules[rid]
            sections.append('<p>'+link("../../"+FEE_PATH+"#"+rid, "Explore "+fee["place"]+" licence fees")
                            +' · Fee schedule reviewed '+enc(fee["checked"])+'</p><p>'+enc(fee["summary"])+'</p>')
        if rid == "ukgc":
            sections.append('<p>'+link("../../remote-gaming-duty/", "What happens to £1 million in online casino stakes?")+'</p>')
        if rid in accounts:
            sections.append('<p>'+link("../../regulator-revenue/#"+rid, "Where does this regulator’s income come from?")+'</p>')
        if rid in checks.get("failed_sources",[]):
            sections.append('<p>The latest automated register check failed. The snapshot date above tells you when these records were last checked.</p>')
        sections.append(independent_note(checks, rid))
        if rid == "cga":
            sections.append(certificate_panel(reg, link))
        if rid == "mga":
            sections.append('<p>This collection covers selected companies. A missing result cannot establish licence status.</p>'
                            '<p><a href="#decisions">Jump to decisions and notices</a></p>'
                            + operator_directory(ed["operators"], regs, link, "../../records/", only=rid))
        if rid == "tobique":
            sections.append(tobique_calendar(ed["operators"], reg, link))
        elif rid in {"cga", "ksa"}:
            sections.append(year_chart(reg, register_rows.get(rid, []), link))
        sections.append(f'<p>{enc(reg["coverage"])}</p>')
        if reg.get("lookup"):
            sections.append('<p><strong>'+enc(reg["listing_label"])+' · '+str(reg["licence_count"])+'</strong> · '
                            +str(reg["operator_count"])+' distinct profile names. Dates show when we checked the list. '
                            'We have no enforcement collection here. A missing name cannot establish status.</p>')
            sections.append(operator_directory(ed["operators"], regs, link, "../../records/", only=rid))
            sections.append('<p>'+link("../../#regulators","Compare coverage")+' · '+link("../","Browse all authorities")+'</p>')
            put(stage/route/"index.html",render_page(route,title,description,"".join(sections)))
            cards.append('<li>'+link("./"+rid+"/",reg["name"])+' — '+enc(reg["jurisdiction"])+'. '
                         +enc(reg["listing_label"])+' · '+str(reg["licence_count"])+'. Listings only.</li>')
            continue
        rows = [("Included licence records",reg["licence_count"]),("Published enforcement records",reg["action_count"]),
                ("Distinct qualifying entity–case pairs",reg["case_count"]),("Entities with multiple qualifying cases from this regulator",reg["repeat_count"]),
                ("Entities with later licensing evidence here after a confirmed foreign penalty",reg["foreign_count"])]
        sections.extend(['<h2>What this edition covers</h2><dl>',
                         ''.join(f'<dt>{enc(label)}</dt><dd>{value:,}</dd>' for label,value in rows),'</dl>'])
        rate = reg["rate"]
        if rate:
            sections.append(f'<h2>Enforcement rate within the documented population</h2><p><strong>{rate["value"]:.2f}</strong> {enc(rate["label"])}. The calculation uses {rate["numerator"]} divided by {rate["denominator"]:,}, multiplied by 100. The reporting period is {enc(rate["year"])}.</p><p>{enc(rate["basis"])} {link(rate["url"],"Population and reporting source")}</p>')
        else:
            sections.append('<p>A comparable enforcement rate is unavailable. This edition lacks a verified count of actions and licensed entities for the same population and reporting period.</p>')
        if reg["delays"]:
            sections.append('<h2>Documented revocation intervals</h2><ul>')
            for d in reg["delays"]:
                a=d["action"]
                sections.append(f'<li>{enc(a["entity"])} — {d["days"]} days from {enc(a["start_basis"])} ({enc(a["start_date"])}) to the effective date ({enc(a["effective_date"])}). {link(a["url"],"Decision")}</li>')
            sections.append('</ul>')
        rows=[]
        for op in ed["operators"]:
            for a in op["actions"]:
                if a["regulator"]==rid:
                    rows.append((a["date"],op,a))
        if rows:
            sections.append('<h2 id="decisions">Included decisions and notices</h2><ul>')
            for _,op,a in sorted(rows,key=lambda item:item[0],reverse=True):
                sections.append(f'<li>{enc(a["date"])} · {link("../../records/"+op["slug"]+"/",op["name"])} · {enc(a["title"])} · {link(a["url"],"Official record")}</li>')
            sections.append('</ul>')
        else:
            sections.append('<p id="decisions">This edition contains no reviewed named-entity action for this authority. Enforcement activity may also be unpublished or reported elsewhere.</p>')
        if has_name_index(rid, reg):
            sections.append('<h2 id="profiles">Browse names in '+enc(reg["jurisdiction"])+'</h2>'
                            '<p>Includes register entries and published notices. Appearing here does not establish '
                            'an enforcement action or a current licence. Open a profile for its dated sources.</p>'
                            + operator_directory(ed["operators"], regs, link, "../../records/", only=rid))
        sections.append(f'<p>{link("../../#regulators","Open the interactive comparison")} · {link("../","Browse all authorities")}</p>')
        put(stage/route/"index.html",render_page(route,title,description,"".join(sections)))
        cards.append(f'<li>{link("./"+rid+"/",reg["name"])} — {enc(reg["jurisdiction"])}. {reg["licence_count"]:,} licence records and {reg["action_count"]:,} published enforcement records.</li>')
    desc = "Compare licence records, enforcement coverage, reporting periods and official sources."
    body = '<h1>Gambling regulators and their public records</h1><p>'+desc+'</p><p>'+link('../'+FEE_PATH,'Compare public licence fees')+'</p><ul>'+''.join(cards)+'</ul>'
    put(stage/"regulators/index.html",render_page("regulators/","Gambling regulator records by jurisdiction",desc,body + pause_notice()))
    return urls


def write_notices(stage,inbox,render_page,link,put):
    nodes = ["<h1>Regulatory notices to review</h1><p>These links were found in official publication indexes. A newly listed notice can be a consultation, correction, or case update. Only reviewed evidence enters an operator’s enforcement counts.</p>"]
    nodes.append("<p>Index checked "+escape(inbox["checked_at"])+". A first observation establishes the baseline. Subsequent changes are marked when an index exposes them.</p>")
    for source in inbox.get("sources",[]):
        rid=source.get("regulator",source.get("id"))
        nodes.append("<h2>"+escape(source.get("name",rid) or "Source")+"</h2>")
        if source.get("index_url"):
            nodes.append("<p>"+link(source["index_url"],"Official publication index")+"</p>")
        nodes.append("<p>"+escape(str(source.get("coverage","")))+" "+escape(str(source.get("status","")))+"</p>")
        notices=[n for n in inbox.get("notices",[]) if n["regulator"]==rid and n.get("listed",True)]
        if notices:
            nodes.append('<ul>')
            for n in notices:
                date=n.get("published_on") or "Publication date unavailable"
                state="Linked to reviewed evidence" if n.get("reviewed") else "Awaiting review"
                if n.get("is_new"):
                    state += " · Newly discovered"
                if n.get("is_updated"):
                    state += " · Publisher updated the notice"
                nodes.append("<li>"+link(n["url"],n["title"])+" · "+escape(date)+" · "+state+"</li>")
            nodes.append('</ul>')
    put(stage/"notices/index.html", render_page("notices/","Official gambling notices to review","Browse recently listed publications in selected official regulator indexes.",''.join(nodes)))


def operator_directory(operators, regs, link, prefix, only=None):
    """Each authority has its own names, reference numbers and record types."""
    rows = []
    kinds = set()
    for op in sorted(operators, key=lambda op: op["name"].casefold()):
        grouped = {}
        for category, flag in (("licences", "r"), ("actions", "n")):
            for record in op[category]:
                rid = record["regulator"]
                if only is not None and rid != only:
                    continue
                group = grouped.setdefault(rid, {"type": "", "rows": []})
                if flag not in group["type"]:
                    group["type"] += flag
                group["rows"].append(record)
        if not grouped:
            continue
        lines = []
        for rid, group in grouped.items():
            reg, records, kind = regs[rid], group["rows"], group["type"]
            kinds.add(kind)
            fields = [] if only else [reg["name"]]
            if reg.get("lookup"):
                fields.extend(dict.fromkeys(r["name"]+" · "+r["status"]+" · "+r["scope"] for r in records))
            else:
                if "r" in kind and (only or "n" in kind):
                    fields.append("Register")
                if "n" in kind:
                    fields.append("Published notices")
                variants = []
                for record in records:
                    for key in ("entity", "name", "trading_name", "trading_names", "brand", "brands"):
                        names = record.get(key) or []
                        for name in (names if isinstance(names, list) else [names]):
                            if name and name.casefold() != op["name"].casefold() and name not in variants:
                                variants.append(name)
                fields.extend(variants)
            fields.extend(sorted({r["licence_id"] for r in records if r.get("licence_id")}))
            lines.append('<small>'+escape(" · ".join(fields))+'</small>')
        rows.append(f'<li data-authorities="{escape(" ".join(grouped))}" '
                    f'data-kinds="{" ".join(entry["type"] for entry in grouped.values())}">'
                    + link(prefix + op["slug"] + "/", op["name"]) + ''.join(lines) + '</li>')

    select = ""
    if not only:
        options = "".join(f'<option value="{escape(key)}" data-date="{escape(reg.get("checked_at") or "")}">'
                          f'{escape(reg["name"])}</option>' for key, reg in regs.items())
        select = f'<label>Authority<select id="authority-filter"><option value="">All authorities</option>{options}</select></label>'
    evidence = ""
    if len(kinds) > 1:
        entries = [("r", "Register"), ("n", "Notice"), ("rn", "Both")]
        available = "".join(f'<option value="{key}">{label}</option>' for key, label in entries
                            if any(key in kind for kind in kinds))
        evidence = ('<label>Evidence<select id="evidence-filter">'
                    '<option value="">All records</option>'+available+'</select></label>')
    script = "../" if not only else "../../"
    return ('<div class="directory-search" role="search" aria-label="Filter operator profiles" hidden>'
            '<label class="directory-input">Name, brand or licence number'
            '<input id="operator-filter" type="search" autocomplete="off" spellcheck="false" '
            'aria-controls="operator-results" placeholder="Type to filter"></label>' + select +
            '<label>Starts with<select id="initial-filter"><option value="">All initials</option></select></label>'
            + evidence +
            '<button type="button" id="clear-directory">Clear filters</button>'
            '<p id="directory-source" hidden></p>'
            '<p class="private-filter">Filters run in this browser. Select a name to read its dated sources.</p></div>'
            '<div class="directory-list"><div class="directory-guide" hidden>'
            '<p id="directory-total" role="status"></p>'
            '<a class="directory-top" href="#operator-filter">Back to filters ↑</a></div>'
            '<ul class="record-index" id="operator-results">' + "".join(rows) + '</ul></div>'
            f'<script defer src="{script}directory.js?v=2"></script>')
