"""Make suspended sources visible without redistributing their saved records."""
from html import escape

from model import PAUSED, ROOT, edition, read, url


def pause_notice():
    if "tobique" not in PAUSED:
        return ""
    home = escape(url(PAUSED["tobique"]["homepage"]))
    return ('<p class="pause-notice">Tobique licence and warning checks are paused. '
            'Searches exclude those records. For current information, visit the '
            f'<a href="{home}" rel="noreferrer">Tobique Gaming Commission homepage</a>.</p>')


def split_receipts(status, warnings):
    """Separate historical receipts from the sources involved in the last run."""
    for rid, policy in PAUSED.items():
        last_check = status.get("source_checks", {}).pop(rid, None)
        warning = warnings.pop(rid, {})
        status.setdefault("paused_sources", {})[rid] = dict(
            policy, register_checked_at=last_check, warnings_checked_at=warning.get("checked_at"))
        status.get("independent_checks", {}).pop(rid, None)
        for field in ("failed_sources", "failed_warning_lists"):
            if rid in status.get(field, []):
                status[field].remove(rid)


def paused_pages(stage, active, shell, put):
    """Keep old links usable without publishing holder details or overriding active profiles."""
    if "tobique" not in PAUSED:
        return
    historical = edition([read(ROOT/"sources/tobique.json")], read(ROOT/"sources/identities.json"))
    active_slugs = {op["slug"] for op in active}
    paths = {"regulators/tobique/": "licence register", "records/warnings/tobique/": "warning list"}
    for op in historical["operators"]:
        if op["slug"] not in active_slugs:
            paths["records/"+op["slug"]+"/"] = "record " + op["slug"].rsplit("-", 1)[-1]
    for path, label in paths.items():
        title = "Tobique " + label + " · Checks paused"
        desc = "Checks are paused for this Tobique " + label + ". Visit the Commission’s homepage for current information."
        body = "<h1>Tobique checks are paused</h1>" + pause_notice()
        html = shell(path, title, desc, body)
        put(stage/path/"index.html", html.replace("</head>", '<meta name="robots" content="noindex"></head>'))
