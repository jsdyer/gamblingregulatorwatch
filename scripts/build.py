#!/usr/bin/env python3
"""Render the explorer and source-linked, crawlable pages from local snapshots."""
from datetime import date
from html import escape
from pathlib import Path
import json
import shutil
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET
from model import PAUSED, ROOT, load_edition, read, url
from paused import pause_notice, paused_pages, split_receipts
from search_metadata import add_search_metadata
from warning_pages import render_warnings
import revenue
import duty
from licence_fees import PATH as FEE_PATH, fee_page
from tobique import holder_summary
from directories import independent_note, write_directories, write_notices, operator_directory, has_name_index
from register_views import licence_rows, register_picker, collection_overview
from cga_profile import cga_chronology, cga_summary, focus_record, certificate_panel, certificate_receipt

BASE = "https://coolcode.ca/gamblingregulatorwatch/"
NAME = "Gambling Regulator Watch"


def e(value):
    return escape(str(value), quote=True)


def link(href, label):
    return f'<a href="{e(href)}">{e(label)}</a>'


def official(value, label):
    return link(url(value), label)


def put(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def dump(path, obj):
    put(path, json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + "\n")


def shell(path, title, desc, body):
    root = "../" * path.count("/")
    styles = ["registers"]
    if 'class="dossier"' in body:
        styles.append("profile")
    elif path.startswith(("records/", "regulators/")):
        styles.append("directory")
    links = "".join(f'<link rel="stylesheet" href="{root}{name}.css?v=1">' for name in styles)
    return f'''<!doctype html>
<html lang="en-CA"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)} · {NAME}</title><meta name="description" content="{e(desc)}">
<link rel="canonical" href="{BASE}{path}"><meta property="og:url" content="{BASE}{path}"><meta property="og:type" content="website"><meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}">
<link rel="stylesheet" href="{root}style.css">{links}<link rel="icon" type="image/svg+xml" href="{root}favicon.svg?v=3"><meta name="theme-color" content="#102f39">
<script defer src="/assets/tool-metrics.js" referrerpolicy="no-referrer"></script></head>
<body data-tool-id="gamblingregulatorwatch" data-no-coolcode-discovery><a class="skip" href="#main">Skip to evidence</a>
<header class="masthead"><div class="wrap masthead-inner record-brand">{link(root, NAME)} {link("https://coolcode.ca/", "CoolCode.ca")}</div></header>
<main class="wrap profile" id="main">{body}</main>
<footer class="wrap">{link(root+"records/", "All operator records")} · {link(root+"#coverage", "Sources and coverage")} · {link("https://coolcode.ca/report/?tool=gamblingregulatorwatch", "Report a correction")}</footer></body></html>'''


def action_text(a):
    return a.get("summary") or a["title"]


def observed_seal(op):
    seals = [row for row in op["licences"] if row["regulator"] == "mga" and row.get("date_basis") == "observed"]
    return seals[0] if len(seals) == 1 else None


def profile(op, regs):
    authorities = {row["regulator"] for row in op["licences"] + op["actions"]}
    if authorities == {"cga"} and (answer := cga_summary(op, regs["cga"])):
        return answer
    if authorities == {"tobique"} and not op["actions"]:
        return holder_summary(op, regs["tobique"])
    seal = observed_seal(op)
    if len(authorities) == 1 and not op["actions"] and not seal:
        reg = regs[next(iter(authorities))]
        if reg.get("lookup"):
            return reg["jurisdiction"]+" · "+reg["listing_label"]+". "+reg["role"]
        numbers = sorted({row["licence_id"] for row in op["licences"] if row.get("licence_id")})
        reference = " · "+numbers[0] if len(numbers) == 1 else ""
        count = len(op["licences"])
        label = "1 register entry" if count == 1 else f"{count} register entries"
        checked = f' · Source checked {reg["checked_at"]}' if reg.get("checked_at") else ""
        return f'{op["name"]}{reference} · {label} from {reg["name"]}{checked}'
    summary = []
    if seal:
        ref = " (" + seal["licence_id"] + ")" if seal.get("licence_id") else ""
        summary.append(f'The Malta Gaming Authority seal for {op["name"]}{ref} '
                       f'showed “{seal["status"]}” on {seal["date"]}.')
    if op["actions"]:
        latest = op["actions"][0]
        summary.append(f'{regs[latest["regulator"]]["name"]} records an action dated {latest["date"]} — {latest["title"]}.')
    others = [row for row in op["licences"] if row != seal]
    if others:
        names = sorted({regs[l["regulator"]]["name"] for l in others})
        summary.append(f'Licence evidence appears in {", ".join(names)}.')
    return " ".join(summary)


def record_title(op, regs, authorities):
    """Specify coverage without implying a decision or a current licence."""
    regions = sorted({regs[r]["jurisdiction"].split(", ")[0] for r in authorities})
    place = " and ".join(regions) if len(regions) <= 2 else f"{len(regions)} jurisdictions"
    if len(authorities) > 1:
        return f'{op["name"]} — records from {place}'
    reg = regs[next(iter(authorities))]
    if reg.get("lookup"):
        return f'{op["name"]} — {place} {reg["listing_label"].lower()}'
    if op["actions"]:
        label = "register entries and notices" if op["licences"] else "regulatory notices"
    else:
        label = "register entries"
    return f'{op["name"]} — {label} in {place}'


def profile_page(op, regs, note, status, schedules):
    summary = profile(op, regs)
    intro = summary.removeprefix(op["name"] + " · ")
    path = "records/" + op["slug"] + "/"
    authorities = {row["regulator"] for row in op["licences"] + op["actions"]}
    title = record_title(op, regs, authorities)
    edition = status["edition_date"]
    jumps = []
    if op["actions"]:
        n = len(op["actions"])
        jumps.append(link("#notices", f"{n} enforcement record" + ("s" if n != 1 else "")))
    if op["licences"]:
        n = len(op["licences"])
        jumps.append(link("#entries", f"{n} register " + ("entry" if n == 1 else "entries")))
    if op["foreign"]:
        jumps.append(link("#cross-border", "Cross-border evidence"))
    jumps.extend([link("#verification", "Source checks"), link("#scope", "Coverage")])
    rows = [
        '<div class="dossier" data-no-coolcode-discovery>'
        '<div class="file-head">'
        f'<div class="file-meta"><span>Operator record</span><span>Collection · <time datetime="{e(edition)}">{e(edition)}</time></span></div>'
        f'<h1>{e(op["name"])}</h1><p>{e(intro)}</p>'
        '<div class="file-utilities">'
        + link("../../?operator="+op["slug"]+"#operators", "Open this operator in the explorer")
        + '<button id="copy-citation" type="button" hidden>Copy citation</button>'
          '<button id="print-record" type="button" hidden>Print record</button></div>'
          '<div id="citation-response" role="status"></div>'
          f'<p class="print-ref">{e(BASE+path)}</p></div>'
          '<nav class="file-nav" aria-label="Evidence on this page">' + ''.join(jumps) + '</nav>'
    ]
    checks = []
    for rid in sorted(authorities):
        reg = regs[rid]
        checked = reg.get("checked_at") or "date unavailable"
        warning = ""
        if rid in status.get("failed_sources", []):
            warning = f'<strong>Earlier records retained. The check on {e(status["last_attempt"][:10])} was incomplete.</strong> '
        checks.append('<div class="source-check"><h3>' + link("../../regulators/"+rid+"/", reg["name"])
                      + '</h3><p class="check-date">Last successful source check <strong>' + e(checked) + '</strong></p>')
        if warning:
            checks.append('<p class="file-alert">' + warning + '</p>')
        checks.append(independent_note(status, rid))
        checks.append('<p class="official">' + official(reg["register_url"], "Open official register") + '</p>')
        if reg.get("context_url"):
            checks.append('<p>'+official(reg["context_url"],reg["context_label"])+'</p>')
        checks.append('</div>')
    rows.append('<div class="file-columns"><aside class="verify-register" id="verification" aria-label="Verify the dated evidence">'
                '<h2>Source checks</h2><p>Check the official source for current status. Dates here describe this collection.</p>'
                + ''.join(checks) + '</aside><div class="file-evidence">')
    further = []
    applicable = {row["regulator"] for row in op["licences"]} & schedules.keys()
    if applicable:
        links = [link("../../"+FEE_PATH+"#"+rid, schedules[rid]["place"]) for rid in sorted(applicable)]
        further.append("<p>Explore public fee examples for "+", ".join(links)+". The example may cover a different activity or licence class. This register does not show the company’s bill.</p>")
    if "ukgc" in applicable:
        further.append('<p>UK tax example · <a href="../../remote-gaming-duty/">How does a remote casino split stakes between prizes and duty?</a> Activities vary by licence.</p>')
    if authorities == {"tobique"} and op["licences"] and not op["actions"]:
        title = op["name"] + " — Tobique gaming licence records"
        rows.append('<p>' + official(regs["tobique"]["register_url"], "Check the Commission’s current list")
                    + ' · ' + link("../../regulators/tobique/", "Search all Tobique licence holders") + '</p>')
    if seal := observed_seal(op):
        rows.append('<p>' + official(seal["url"], "Check the Malta Gaming Authority seal") + '</p>')
    if authorities == {"mga"}:
        title = op["name"] + (" — Malta gaming licence and decisions" if op["licences"] and op["actions"]
                              else " — Malta Gaming Authority records")
    if cga := focus_record(op):
        ref = cga.get("licence_id")
        if all(row["regulator"] == "cga" for row in op["actions"] + op["licences"]):
            title = op["name"] + " — Curaçao licence" + (" " + ref if ref else "")
        rows.append(certificate_panel(regs["cga"], link,
                    {row["licence_id"] for row in op["licences"] if row["regulator"] == "cga"}))
        rows.append(cga_chronology(op, regs["cga"], link))
    context = []
    if op["identity"]:
        identity = op["identity"]
        refs = " · ".join(official(href, f"Identity source {i}") for i, href in enumerate(identity["urls"],1))
        context.append(f'<h2>Legal-name match</h2><p>{e(identity["basis"])} {refs}</p>')
    if op["foreign"]:
        context.append('<h2 id="cross-border">Foreign penalty and later licence evidence</h2><p>Each pair names the same legal entity. A later observation establishes its published status on that date. It cannot establish uninterrupted licensing or what a regulator knew.</p><ul>')
        pairs = set()
        for pair in op["foreign"]:
            a, l = pair["action"], pair["licence"]
            uid = (a["url"], l["url"], l["date"],l.get("licence_id"))
            if uid in pairs:
                continue
            pairs.add(uid)
            proof = pair["identity"]
            refs = " · ".join(official(href, f"Source {i}") for i,href in enumerate(proof["urls"],1))
            certified = l.get("status_as_of") or l["date"]
            context.append(f'<li>{official(a["url"], regs[a["regulator"]]["name"]+" · "+a["date"])} — {e(a["title"])}. {official(l["url"], regs[l["regulator"]]["name"]+" · "+certified)} — {e(l["status"])} ({e(l["date_basis"])}). <small>{e(proof["basis"])} {refs}</small></li>')
        context.append('</ul>')
    if op["delays"]:
        context.append("<h2>Time to effective revocation</h2>")
        for d in op["delays"]:
            a = d["action"]
            before = " "+official(a["start_url"],"Starting notice") if a.get("start_url") else ""
            context.append(f'<p>{d["days"]} days from {e(a["start_basis"])} ({e(a["start_date"])}) to effective revocation ({e(a["effective_date"])}). {official(a["url"],"Decision")}{before}</p>')
    for a in op["actions"]:
        if a.get("start_date") and a.get("interval_end") and a.get("end_basis"):
            n = (date.fromisoformat(a["interval_end"]) - date.fromisoformat(a["start_date"])).days
            context.append(f'<h2>Documented case interval</h2><p>{n} days from {e(a["start_basis"])} ({e(a["start_date"])}) to {e(a["end_basis"])} ({e(a["interval_end"])}). {official(a["url"],"Official notice")}</p>')
    if op["actions"]:
        cases = op["case_count"]
        label = 'outcome' if cases == 1 else 'outcomes'
        rows.append(f'<h2 id="notices">Published enforcement records</h2>'
                    f'<p>{cases} distinct qualifying case {label} within the included sources. Multiple decisions can concern different conduct.</p>')
        for a in op["actions"]:
            reg = regs[a["regulator"]]
            extra = ''
            if a.get("effective_date"):
                extra += '<p>Effective date · ' + e(a["effective_date"]) + '</p>'
            if a.get("licence_id"):
                extra += '<p>Licence · ' + e(a["licence_id"]) + '</p>'
            rows.append(f'<article class="file-notice" id="action-{e(a["id"])}">'
                        f'<div class="file-label">{e(reg["jurisdiction"])} · {e(a["type"])}</div>'
                        f'<h3>{e(a["title"])}</h3><p>{e(reg["name"])}</p>'
                        f'<p class="file-date"><time datetime="{e(a["date"])}">{e(a["date"])}</time> · {e(a.get("date_basis") or "Record date")}</p>'
                        + extra + f'<p class="file-status">{e(a["status"])}</p><p>{e(action_text(a))}</p>'
                        f'<p class="official">{official(a["url"],"Read the official record")}</p></article>')
    if op["licences"]:
        title_text = 'Register entries' if any(regs[r].get('lookup') for r in authorities) else 'Licence records'
        rows.append(f'<h2 id="entries">{title_text}</h2>')
        total = len(op["licences"])
        if total >= 3:
            rows.append('<details class="entry-guide"><summary>Jump to a register entry</summary><ol>')
            for i, item in enumerate(op["licences"], 1):
                label = item.get("name") or item.get("scope") or item.get("licence_id") or item["entity"]
                rows.append("<li>" + link(f"#entry-{i}", label) + "</li>")
            rows.append("</ol></details>")
        rows.append('<ul class="file-entries">')
        for i, item in enumerate(op["licences"], 1):
            reg = regs[item["regulator"]]
            fields = [
                ("Named entity", item["entity"]),
                ("Listed name", item.get("name")),
                ("Trading names", ", ".join(item.get("trading_names") or [])),
                ("Licence number", item.get("licence_id")),
                ("Company registration", item.get("company_registration")),
                ("Scope", item.get("scope")),
                ("Recorded status", item["status"]),
                ("Record date", item["date"] + " · " + item["date_basis"]),
                ("Source effective", item.get("status_as_of")),
                ("Start date", item.get("start_date") if item["date_basis"] != "Activity start date in register" else None),
                ("End date", item.get("end_date")),
                ("Listed expiry", item.get("expiry_date")),
                ("Status took effect", item.get("status_effective_date")),
            ]
            detail = "".join(f'<dt>{e(key)}</dt><dd>{e(value)}</dd>' for key, value in fields if value)
            position = f"{i} of {total} · " if total > 1 else ""
            rows.append(f'<li id="entry-{i}"><div class="file-label">' + position + e(reg["jurisdiction"]) + '</div>'
                        f'<h3>{e(reg["name"])}</h3><dl>{detail}</dl>'
                        f'<p class="official">{official(item["url"],"Licensing source")}</p></li>')
        rows.append("</ul>")
    rows.extend(context)
    if any(a.get("id") == "kgc-true-north-revocation" for a in op["actions"]):
        rows.append('<p>'+link("https://coolcode.ca/domain-biography/records/truenorth-bet/", "Explore the dated TrueNorth.bet domain history")+'</p>')
    if note:
        rows.append(f'<h2>Historical company record</h2><p>{e(note["summary"])} {official(note["source"],"Original ICIJ entry")} · {official(note["url"],note["title"])}.</p>')
        if trail := note.get("trail"):
            rows.append(f'<p>{official(trail["url"], trail["title"])} in Offshore Records Atlas.</p>')
    rows.append('<h2 id="scope">Coverage for this profile</h2>')
    for rid in dict.fromkeys(r["regulator"] for r in op["actions"] + op["licences"]):
        reg = regs[rid]
        authority = link("../../regulators/"+rid+"/",reg["name"])
        if has_name_index(rid, reg):
            authority += " · " + link("../../regulators/"+rid+"/#profiles", "Browse names in "+reg["jurisdiction"])
        rows.append(f'<p><strong>{authority}</strong> — {e(reg["coverage"])} {official(reg["enforcement_url"],"Enforcement source") if reg.get("enforcement_url") else ""}</p>')
    if further:
        rows.append('<div class="file-further"><h2>Related examples</h2>' + "".join(further) + '</div>')
    rows.append('<p class="file-top">'+link("#main","Back to the operator record ↑")+'</p></div></div></div>'
                '<script defer src="../../profile.js?v=1"></script>')
    description = summary if op["name"] in summary else op["name"]+" · "+summary
    return shell(path, title, description, "".join(rows))


def render(stage, ed):
    if not ed["operators"] or not ed["built_at"]:
        raise ValueError("A dated, populated edition is required")
    regs = {r["id"]:r for r in ed["regulators"]}
    if set(regs).intersection(PAUSED):
        raise ValueError("Paused sources cannot appear in a live edition")
    excluded = shutil.ignore_patterns(*(rid+".js" for rid in PAUSED))
    shutil.copytree(ROOT/"web",stage,dirs_exist_ok=True,ignore=excluded)
    dump(stage/"data/edition.json",ed)
    status = dict(edition_date=ed["built_at"], **ed["stats"])
    check = ROOT/"sources/check.json"
    if check.exists():
        status.update(read(check))
    if "cga" in regs:
        checks = certificate_receipt(regs["cga"])
        if checks:
            failed = [c["licence_id"] for c in checks if c["state"] != "verified"]
            if sorted(failed) != sorted(status.get("failed_certificate_checks", [])):
                raise ValueError("Certificate and refresh receipts disagree")
            status["certificate_checks"] = checks
            status["failed_certificate_checks"] = failed
            permits = [l for o in ed['operators'] for l in o['licences'] if l['regulator'] == 'cga']
            for item in checks:
                observed = [l for l in permits if l["licence_id"]==item["licence_id"] and l.get("date_basis")=="observed"]
                if len(observed) != int(item["state"]=="verified"):
                    raise ValueError("Old CGA observation attached to the wrong edition")
            status["cga_register"] = dict(edition=regs["cga"]["source_versions"]["licences"]["as_of"],
                                           rows=len(permits), distinct=len({l["licence_id"] for l in permits}))
    warnings = read(ROOT/"sources/warnings.json")
    split_receipts(status, warnings)
    dump(stage/"data/status.json",status)
    register_rows = licence_rows(ed["operators"])
    schedules = read(ROOT/"config/licence-fees.json")
    put(stage/FEE_PATH/"index.html", shell(FEE_PATH,
        "Online gambling licence costs and annual fees by regulator",
        "Compare gambling fees in Alberta, Ontario, Kahnawà:ke, Michigan, Nevada, New Jersey, Curaçao, Malta and Great Britain. Check deposits, annual charges and exclusions.",
        fee_page(schedules, regs, link, register_rows.get("cga", []))))
    accounts = read(ROOT/"config/regulator-revenue.json")
    put(stage/revenue.PATH/"index.html", shell(revenue.PATH, revenue.TITLE, revenue.DESCRIPTION,
        revenue.revenue_page(accounts, regs, link)))
    put(stage/duty.PATH/"index.html", shell(duty.PATH, duty.TITLE, duty.DESCRIPTION,
        duty.duty_page(read(ROOT/"config/duty.json"))))
    pages = ["", "records/", FEE_PATH, revenue.PATH, duty.PATH] + write_directories(
        stage,ed,status,shell,link,put,register_rows,schedules,accounts)
    inbox = ROOT/"sources/notice-index.json"
    dump(stage/"data/warnings.json", warnings)
    pages.extend(render_warnings(stage,warnings,shell,link,put))
    more = link("./records/warnings/","Check a website against published domain warnings")+" · "+link("./regulators/","Browse regulator profiles")
    if inbox.exists():
        write_notices(stage,read(inbox),shell,link,put)
        more += " · "+link("./notices/","Official notices awaiting review")
    ops = ed["operators"]
    op = next((p for p in ops if p["foreign"]),next(p for p in ops if p["actions"]))
    # Prefer the documented Ontario/Great Britain example while both receipts exist.
    for candidate in ops:
        if candidate["name"].casefold() == "videoslots limited" and candidate["foreign"]:
            op = candidate
            break
    pair = next((p for p in op["foreign"] if p["licence"]["regulator"] == "agco" and p["action"]["regulator"] == "ukgc"),
                op["foreign"][0] if op["foreign"] else None)
    a = pair["action"] if pair else op["actions"][0]
    feature_text = a["title"]+". "+regs[a["regulator"]]["name"]+" records this action with the date "+a["date"]+"."
    if a.get("amount") and a.get("currency"):
        feature_text = regs[a["regulator"]]["name"]+" recorded a "+a["currency"]+" "+format(a["amount"],",")+" "+a["type"].lower()+"."
    if pair:
        lic = pair["licence"]
        if lic["regulator"] == "agco":
            if lic.get("status_as_of"):
                feature_text += " iGaming Ontario listed the same operator in its "+lic["status_as_of"]+" directory."
            else:
                feature_text += " The same operator appeared in the iGaming Ontario directory when checked on "+lic["date"]+"."
        else:
            feature_text += " A later licence record from "+regs[lic["regulator"]]["name"]+" names the same company."
    feature = (f'<span class="feature-label">Featured operator record</span><time datetime="{e(a["date"])}">{e(a["date"])}</time>'
               f'<h2>{e(op["name"])}</h2><p>{e(feature_text)}</p>{link("./records/"+op["slug"]+"/","Read the operator record →")}')
    html = (stage/"index.html").read_text()
    featured_record = '<aside class="featured-record" aria-label="Featured public record">' + feature + '</aside>'
    if not all(html.count(slot) == 1 for slot in ("{{REGISTER_PICKER}}", "{{FEATURE}}")):
        raise ValueError("Missing source picker or featured evidence slot")
    html = html.replace("{{REGISTER_PICKER}}", register_picker(ed["regulators"], register_rows, link, schedules, status.get("failed_sources", [])))
    explorer = read(ROOT/"config/explorer.json")
    for option in ("operators_per_page", "actions_per_page", "suggestions", "suggested_regulators"):
        if type(explorer.get(option)) is not int or explorer[option] < 1:
            raise ValueError("Expected a positive integer for " + option)
    # Freeze the worked example even as weekly listings change.
    snapshot = read(ROOT/"config/alberta-sites.json")
    if not snapshot["rows"] or any(not all(r.get(k) for k in ("name","entity","domain")) for r in snapshot["rows"]):
        raise ValueError("Incomplete Alberta example")
    html = html.replace("{{ALBERTA}}", e(json.dumps(snapshot, separators=(",", ":"))))
    html = html.replace("{{EXPLORER}}", e(json.dumps(explorer, separators=(",", ":"))))
    html = html.replace("{{PAUSED}}", pause_notice())
    html = html.replace("{{FEATURE}}", featured_record)
    html = html.replace("{{COLLECTION}}", collection_overview(ed, status))
    # Keep the expected lists available when the separate warning file cannot load.
    lists = {rid: {"source": source["source"], "checked_at": source["checked_at"],
                   "total": len(source["items"])} for rid, source in warnings.items()}
    html = html.replace("{{HOST_LISTS}}", e(json.dumps(lists, separators=(",", ":"))))
    html = html.replace("{{HOST_INCOMPLETE}}", json.dumps(bool(status.get("failed_warning_lists"))))
    html = html.replace("{{RETAINED}}", e(" ".join(status.get("failed_sources", []))))
    tool = read(ROOT/"tool.json")
    examples = {item["path"]: item["title"] for item in tool.get("use_cases", [])}
    available = {"regulators/"+r["id"]+"/" for r in ed["regulators"]}
    available.add(FEE_PATH)
    available.update("records/"+op["slug"]+"/" for op in ed["operators"])
    example_links = [link("./"+path, title) for path, title in examples.items() if path in available]
    more += " · "+link("./data/status.json","Source check status")+" · "+link("./data/edition.json","Download source-linked data")
    schedule = "Register checks are scheduled for Fridays at 09:43 UTC. Each source keeps its own observation date."
    if status.get("failed_sources"):
        retained = ", ".join(regs[k]["name"] for k in status["failed_sources"] if k in regs)
        schedule += " The automated check on "+status["last_attempt"][:10]+" could not refresh "+retained+"."
    if status.get("failed_certificate_checks"):
        schedule += " Individual Curaçao certificate checks are incomplete. See the separate dates on the authority profile."
    followups = "".join(independent_note(status, rid) for rid in regs)
    more = e(schedule)+"</p>"+followups+"<p>"+more
    notes = read(ROOT/"config/field-notes.json")
    related = '<p><strong>Related investigation.</strong> '+link("https://coolcode.ca/registrarwatch/","Explore phishing reports by domain registrar")+' to see how a different industry measures reports against portfolio size.</p>'
    if example_links:
        related += "<h3>Explore a register or company record</h3><ul>" + "".join("<li>"+item+"</li>" for item in example_links) + "</ul>"
    for note in notes.values():
        related += "<p>"+official(note["url"],note["title"])+"</p>"
    if 'rel="icon"' not in html:
        html=html.replace("</head>",'<link rel="icon" href="./favicon.svg"></head>')
    html = html.replace("</main>", '<section class="coverage"><div><h2>Sources and updates</h2></div><div class="coverage-copy"><p>'+more+'</p>'+related+'</div></section></main>')
    html = add_search_metadata(html,tool,category="ReferenceApplication")
    put(stage/"index.html",html)
    # These frequently opened single-register records include dated licence evidence.
    reviewed = {"just-entertainment-b-v-0fa2d1f8c3", "3-102-087919-s-r-l-6945b32de8"}
    for op in ops:
        page = "records/"+op["slug"]+"/"
        note = next((notes[l["licence_id"]] for l in op["licences"]
                     if l["regulator"]=="mga" and l.get("licence_id") in notes),None)
        put(stage/page/"index.html",profile_page(op,regs,note,status,schedules))
        # Curate discovery around substantive decisions or cross-register evidence.
        if op["slug"] in reviewed or page in examples or note or op["actions"] or len({l["regulator"] for l in op["licences"]})>1:
            pages.append(page)
    body = (f'<h1>Gambling operator records</h1><p>Find licence entries and regulatory decisions for {len(ops):,} named entities. '
            'Each authority has its own coverage and check date. Verify current status with the official register.</p>'
            f'<p>{link("./warnings/","Search regulator domain warnings")} · {link("../#operators","Explore decisions")} · {link("../#coverage","Read the coverage notes")}</p>'
            + pause_notice() + operator_directory(ops, regs, link, "./"))
    paused_pages(stage, ops, shell, put)
    put(stage/"records/index.html",shell("records/","Gambling licence lookup by company or licence number",
        "Filter published gambling records by legal name, licence number or regulator. Check dated decisions and follow links to the official registers.",body))
    root = ET.Element("urlset",xmlns="http://www.sitemaps.org/schemas/sitemap/0.9")
    for path in sorted(pages):
        ET.SubElement(ET.SubElement(root,"url"),"loc").text=BASE+path
    put(stage/"sitemap.xml",ET.tostring(root,encoding="unicode",xml_declaration=True))
    put(stage/".nojekyll","")
    if not (stage/"favicon.svg").exists():
        shutil.copyfile(ROOT/"assets/favicon.svg",stage/"favicon.svg")
    print(f'{len(ops)} linked profiles, {len(pages)} sitemap entries')


def main():
    ed = load_edition()
    with TemporaryDirectory(dir=ROOT) as tmp:
        stage = Path(tmp)/"site"
        render(stage,ed)
        destination = ROOT/"dist"
        if destination.exists():
            shutil.rmtree(destination)
        stage.rename(destination)


if __name__=="__main__":
    main()
