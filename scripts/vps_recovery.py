"""Confirm public regulator records against the independent VPS collection."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256
from html.parser import HTMLParser
from http.client import HTTPException
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import sys
from types import SimpleNamespace
from lxml.etree import LxmlError
from urllib.request import HTTPRedirectHandler, Request, build_opener

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ROOT / "sources"
MGCB = ("https://www.michigan.gov/mgcb/internet-gaming-and-fantasy-contests/"
        "authorized-online-gaming-and-sports-betting-platform-providers-in-michigan")
LIMIT = 3_000_000


def _module(name):
    spec = spec_from_file_location(name, ROOT / "collectors" / (name + ".py"))
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


acma = _module("acma")
cga = _module("cga")

# Create a private copy of the existing Dutch importer. Only its I/O changes
# here. The host never accepts source URLs or a cache location from a receipt.
sys.path.insert(0, str(ROOT / "collectors"))
try:
    ksa = _module("ksa")
finally:
    sys.path.pop(0)
KSA_REVIEW = ROOT / "collectors/ksa-reviewed.json"
KSA_RECEIPTS = json.loads(KSA_REVIEW.read_bytes())["receipts"]
KSA_URLS = {ksa.API}
for url, receipt in KSA_RECEIPTS.items():
    if isinstance(receipt, str) and re.fullmatch(r"https://kansspelautoriteit[.]nl/[a-z0-9-]+", url):
        KSA_URLS.add(url)
    elif isinstance(receipt, dict) and re.fullmatch(r"ECLI:NL:[A-Z]+:[0-9]{4}:[0-9]+", receipt["ecli"]):
        KSA_URLS.add("https://data.rechtspraak.nl/uitspraken/content?id=" + receipt["ecli"])
    else:
        raise ValueError("Review the new Dutch decision location before collection")
ksa.download = lambda url, cache: download(url)
DIRECTORIES = {"mgcb", "acma", "ksa"}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def download(url):
    if url not in {MGCB, acma.EXPORT, acma.NT, *cga.DEFAULT_CERTIFICATES.values(), *KSA_URLS}:
        raise ValueError("Unexpected regulator URL")
    request = Request(url, headers={"User-Agent": "CoolCode public register research (+https://coolcode.ca/)"})
    with build_opener(NoRedirect).open(request, timeout=25 if url in KSA_URLS else 45) as response:
        if response.status != 200 or response.url != url or response.headers.get("Content-Range"):
            raise ValueError("Expected an official full response")
        raw = response.read(LIMIT + 1)
        if not raw or len(raw) > LIMIT or int(response.headers.get("Content-Length", len(raw))) != len(raw):
            raise ValueError("Incomplete or oversized regulator response")
    return raw


class Michigan(HTMLParser):
    """Read the same accordion headings and fields as north_america.michigan."""
    def __init__(self):
        super().__init__()
        self.rows = []
        self.depth = 0
        self.field = None

    def handle_starttag(self, tag, attrs):
        if tag == "li" and "accordion-item" in dict(attrs).get("class", "").split():
            if self.depth:
                raise ValueError("Nested Michigan entry")
            self.depth, self.fields = 1, {}
        elif self.depth and tag in ("h3", "li"):
            if self.field:
                raise ValueError("Nested Michigan field")
            self.depth += int(tag == "li")
            self.field, self.parts = tag, []

    def handle_data(self, data):
        if self.field:
            self.parts.append(data)

    def handle_endtag(self, tag):
        if not self.depth:
            return
        if self.field == tag:
            text = " ".join("".join(self.parts).split())
            key, _, value = text.partition(":") if tag == "li" else ("Casino", "", text)
            if key == "Platform Providers":
                key = "Platform Provider"
            if key in ("Casino", "Platform Provider", "Authorized Activities", "Tribe"):
                if key in self.fields or not value.strip():
                    raise ValueError("Ambiguous Michigan field")
                self.fields[key] = value.strip()
            self.field = None
        if tag == "li":
            self.depth -= 1
            if not self.depth:
                f = self.fields
                tribe = f.get("Tribe")
                self.rows.append(dict(entity=f["Casino"], name=f["Platform Provider"], tribe=tribe,
                    status="Online platform listed for this casino", operator_licence=False,
                    scope="Activities · "+f["Authorized Activities"]+(" · Tribe · "+tribe if tribe else ""),
                    date_basis="observed", url=MGCB))


def fingerprint(rows):
    if not rows or any(row.get("date_basis") != "observed" for row in rows):
        raise ValueError("Missing observed register rows")
    records = [json.dumps({k:v for k,v in row.items() if k != "date"}, sort_keys=True,
                          ensure_ascii=False, separators=(",", ":")) for row in rows]
    if len(set(records)) != len(records):
        raise ValueError("Repeated register entry")
    return sha256("\n".join(sorted(records)).encode()).hexdigest()


def michigan():
    raw = download(MGCB)
    parser = Michigan()
    parser.feed(raw.decode("utf-8"))
    parser.close()
    if parser.depth or parser.field:
        raise ValueError("Unfinished Michigan listing")
    return {"sha256": fingerprint(parser.rows), "page_sha256": sha256(raw).hexdigest()}


def australia():
    register = json.loads(download(acma.EXPORT).decode("utf-8"))
    territory = download(acma.NT).decode("utf-8")
    return {"sha256": fingerprint(acma.licences(register, territory, None))}


def dutch_digest(source):
    # Include the exact edition and all decision receipts. The receiver
    # replays only the permitted date changes before comparing this digest.
    body = json.dumps(source, sort_keys=True, allow_nan=False, ensure_ascii=False, separators=(",", ":"))
    return {"sha256": sha256(body.encode()).hexdigest(), "review_sha256": sha256(KSA_REVIEW.read_bytes()).hexdigest()}


def netherlands():
    return dutch_digest(ksa.collect(SimpleNamespace(as_of=datetime.now(timezone.utc).date(), cache=None)))


def observe(reader):
    try:
        return reader(), None
    except (OSError, HTTPException, ValueError, KeyError, TypeError, LxmlError, AttributeError) as error:
        return None, error


def collect():
    evidence = {}
    last_error = None
    # Keep independent authorities in parallel within the 220-second budget.
    # The two certificate reads stay sequential on their shared host.
    with ThreadPoolExecutor(max_workers=3) as pool:
        results = {key: pool.submit(observe, fn) for key, fn in
                   (("ksa", netherlands), ("mgcb", michigan), ("acma", australia))}
        checks = {}
        for permit, url in cga.DEFAULT_CERTIFICATES.items():
            checks[permit] = observe(lambda: cga.certificate_facts(url, download(url), permit))
    observations = {key: task.result() for key, task in results.items()}
    observations.update(checks)
    for key, (value, error) in observations.items():
        if error is None:
            evidence[key] = value
        else:
            last_error = error
            print("Independent source unavailable or unrecognised:", key, file=sys.stderr)
    if not evidence:
        # Expose the final failure to the local classifier only.
        raise ValueError("No complete independent observations") from last_error
    return evidence


def read(key):
    return json.loads((SOURCES / (key + ".json")).read_text(encoding="utf-8"))


def confirm_directory(key, proof, receipt, checked_at):
    expected = {"mgcb":{"sha256","page_sha256"}, "acma":{"sha256"}, "ksa":{"sha256","review_sha256"}}[key]
    if (not isinstance(proof, dict) or set(proof) != expected or
            any(not isinstance(v, str) or not re.fullmatch("[0-9a-f]{64}", v) for v in proof.values())):
        raise ValueError("Invalid register receipt")
    source = read(key)
    rows = source["licences"]
    if (source["id"] != key or not rows or (key != "ksa" and fingerprint(rows) != proof["sha256"]) or
            any(row["date"] != source["checked_at"] for row in rows) or source["checked_at"] > checked_at[:10]):
        raise ValueError("Register changed. Review the full source before replacing it.")
    day = checked_at[:10]
    if key == "mgcb":
        if source["register_url"] != MGCB:
            raise ValueError("Unexpected Michigan register")
        source["source_versions"]["licences"] = {"observed": day, "sha256": proof["page_sha256"]}
    previous_day = source["checked_at"]
    source["checked_at"] = day
    for row in rows:
        row["date"] = day
    label = {"mgcb":"Michigan", "acma":"ACMA and Northern Territory", "ksa":"Dutch register"}[key]
    if key == "ksa":
        if source["observed_at"] != previous_day:
            raise ValueError("Inconsistent Dutch register dates")
        source["observed_at"] = day
        if proof != dutch_digest(source):
            raise ValueError("Dutch licences, term status or decisions changed. Review the full source.")
        note = f"The Dutch register matched all {len(rows)} saved licences. All {len(KSA_RECEIPTS)} reviewed decision receipts matched."
    else:
        note = f"Independent {label} verification matched all {len(rows)} saved register entries."
    receipt["source_checks"][key] = checked_at
    receipt.setdefault("independent_checks", {})[key] = {
        "kind":"direct", "checked_at":checked_at,
        "note":note}
    return source


def validate_certificate_shape(permit, facts):
    keys = {"licence_id", "entity", "company_registration", "licensed_since", "application", "status"}
    if (not isinstance(facts, dict) or set(facts) != keys or
            any(not isinstance(x, str) or not x for x in facts.values()) or
            facts["licence_id"] != permit or facts["application"] != "Granted" or
            facts["status"] not in {"Active","Suspended","Revoked","Expired","Withdrawn","Inactive"}):
        raise ValueError("CGA evidence needs an exact permit and reviewed status")


def confirm_certificate(source, permit, facts, receipt, day):
    url = cga.DEFAULT_CERTIFICATES[permit]
    if (source["licence_certificates"].get(permit) != url or source["checked_at"] != day or
            permit not in receipt["failed_certificate_checks"]):
        raise ValueError("CGA evidence needs a matching same-day register and a reviewed status")
    item, = [row for row in source["licences"] if row["licence_id"] == permit]
    check, = [row for row in source["certificate_checks"] if row["licence_id"] == permit]
    if (check["url"] != url or check["state"] == "verified" or check["attempted"] != day
            or item["date_basis"] != "issued" or not item["scope"].startswith("Online gaming · B2C.")):
        raise ValueError("No unique unconfirmed B2C entry on this date")
    cga.apply_certificate_facts(item, url, facts, day)
    check.update(state="verified", last_verified=day, last_status=item["status"], reason=None)
    receipt["failed_certificate_checks"].remove(permit)


def apply(evidence, checked_at):
    if not isinstance(evidence, dict) or not evidence or evidence.keys() - DIRECTORIES - cga.DEFAULT_CERTIFICATES.keys():
        raise ValueError("Unexpected regulator evidence")
    receipt = read("check")
    at = datetime.strptime(checked_at, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    previous = [receipt["last_attempt"], receipt.get("checked_at"), receipt.get("certificate_verified_at")]
    for key in evidence.keys() & DIRECTORIES:
        previous.extend([receipt["source_checks"].get(key),
                         receipt.get("independent_checks", {}).get(key, {}).get("checked_at")])
    if at > datetime.now(timezone.utc) or any(
        at <= datetime.fromisoformat(stamp.replace("Z","+00:00")) for stamp in previous if stamp
    ):
        raise ValueError("A newer completed regulator check is required")
    changes = {}
    for key in evidence.keys() & DIRECTORIES:
        changes[key] = confirm_directory(key, evidence[key], receipt, checked_at)
    permits = evidence.keys() & cga.DEFAULT_CERTIFICATES.keys()
    if permits:
        from cga_profile import certificate_receipt
        source = read("cga")
        certificate_receipt(source)
        # The independent host has no saved roster. Stale rosters and already
        # verified permits must not block unrelated, fully matching directories.
        updated = False
        for permit in permits:
            validate_certificate_shape(permit, evidence[permit])
            if source["checked_at"] != checked_at[:10] or permit not in receipt["failed_certificate_checks"]:
                print("::warning::Certificate deferred. No unresolved same-day register entry for " + permit)
                continue
            confirm_certificate(source, permit, evidence[permit], receipt, checked_at[:10])
            updated = True
        if updated:
            certificate_receipt(source)
            changes["cga"] = source
            receipt["certificate_verified_at"] = checked_at
    if not changes:
        raise ValueError("No matching unresolved same-day certificate or directory evidence")
    # Never redate a whole hosted collection or erase a failed hosted import.
    # All evidence has been checked before any tracked file is written.
    changes["check"] = receipt
    for key, source in changes.items():
        destination = SOURCES / (key + ".json")
        tmp = destination.with_suffix(".tmp")
        tmp.write_text(json.dumps(source, indent=2, ensure_ascii=False)+"\n", encoding="utf-8")
        tmp.replace(destination)
