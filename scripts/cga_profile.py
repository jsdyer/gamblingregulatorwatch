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


def certificate_panel(reg, link, permits=None):
    """Only the checked certificate can establish what was visible on that day."""
    checks = [c for c in reg.get("certificate_checks", []) if permits is None or c["licence_id"] in permits]
    if not checks:
        return ""
    notes = []
    for item in checks:
        label = link(item["url"], item["licence_id"])
        if item["state"] == "verified":
            text = f'Certificate showed “{item["last_status"]}” on {item["attempted"]}.'
        else:
            text = f'Could not verify on {item["attempted"]}.'
            if item.get("last_verified"):
                text += f' Historical observation only · “{item["last_status"]}” on {item["last_verified"]}.'
            text += " Current certificate status unknown."
        notes.append('<li>' + label + ' · ' + escape(text) + '</li>')
    return ('<aside class="certificate-panel" id="certificates"><h2>Individual certificate checks</h2>'
            '<p>These separate lookups cover selected licences. The register and the certificate service can update at different times.</p>'
            + '<ul>' + ''.join(notes) + '</ul></aside>')


def certificate_receipt(reg):
    """Block mixed dates, missing lookups and stale observed status on failed checks."""
    import re
    from datetime import date
    configured = reg.get('licence_certificates', {})
    items = reg.get('certificate_checks', [])
    if sorted(i['licence_id'] for i in items) != sorted(configured):
        raise ValueError("Incomplete CGA certificate receipt")
    for item in items:
        permit, link = item['licence_id'], item['url']
        day = date.fromisoformat(item['attempted'])
        last = date.fromisoformat(item['last_verified']) if item.get('last_verified') else None
        if (link != configured[permit] or not re.fullmatch(r'https://cert\.cga\.cw/token\?id=[0-9]+', link)
                or item['state'] not in ('verified','unavailable','invalid')
                or item['attempted'] != reg['checked_at'] or (last and last > day)
                or bool(last) != bool(item.get('last_status'))
                or (item['state'] == 'verified' and last != day)):
            raise ValueError("Invalid CGA certificate observation")
    return [{k:c[k] for k in ('licence_id', 'attempted', 'state', 'last_verified')} for c in items]
