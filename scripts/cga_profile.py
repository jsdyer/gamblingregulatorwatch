"""Present Curaçao evidence with the date semantics of its source."""
from html import escape


def focus_record(op):
    actions = [a for a in op["actions"] if a["regulator"] == "cga"]
    licences = [r for r in op["licences"] if r["regulator"] == "cga"]
    if not (actions or licences):
        return None
    return actions[0] if actions else licences[0]


def cga_summary(op, regulator):
    row = focus_record(op)
    if not row:
        return None
    ref = row.get("licence_id") or "the listed licence"
    if row.get("effective_date"):
        return f'The Curaçao Gaming Authority records {ref} as “{row["status"]}”, effective {row["effective_date"]}.'
    if row.get("date_basis") == "observed":
        return f'The Curaçao Gaming Authority certificate for {ref} showed “{row["status"]}” when checked on {row["date"]}.'
    edition = regulator.get("source_versions", {}).get("licences", {}).get("as_of")
    source = f' register dated {edition}' if edition else ' register'
    return f'The Curaçao Gaming Authority{source} lists {ref} with the status “{row["status"]}”.'


def cga_chronology(op, regulator, link):
    versions = regulator.get("source_versions", {})
    actions_date = versions.get("actions", {}).get("as_of")
    register_date = versions.get("licences", {}).get("as_of")
    events = set()
    def event(day, label, item, source):
        if day:
            events.add((day, label, item.get("licence_id", item["entity"]), source))
    for row in op["licences"]:
        if row["regulator"] != "cga":
            continue
        source = row.get("register_record_url") or row["url"]
        event(row.get("licensed_since"), "Licensed since, as shown on certificate", row, row["url"])
        issued = row["date"] if row["date_basis"] == "issued" else row.get("issued_date")
        event(issued, "Issue date in the licence register", row, source)
        event(row.get("expiry_date"), "Expiry printed in the licence register", row, source)
        event(row.get("status_effective_date"), "Register status took effect", row, source)
        status = row.get("register_status") or row["status"]
        event(register_date, f'Licence register edition · {status}', row, source)
        if row["date_basis"] == "observed":
            event(row["date"], f'Certificate observed · {row["status"]}', row, row["url"])
    for row in op["actions"]:
        if row["regulator"] == "cga":
            event(row.get("effective_date"), row["type"] + " took effect", row, row["url"])
            event(actions_date, "Enforcement register edition", row, row["url"])
    if not events:
        return ""
    output = []
    for day, label, ref, source in sorted(events):
        output.append(f'<li><time datetime="{escape(day)}">{escape(day)}</time><span><strong>{escape(label)}</strong>'
                      + link(source, ref + " · official source") + '</span></li>')
    return ('<section class="record-chronology"><h2>Curaçao record timeline</h2>'
            '<p>Read the dated entries alongside the register edition that reports them. The issuing authority can update its assessment after an edition appears.</p>'
            '<ol class="evidence-rail">' + "".join(output) + '</ol></section>')
