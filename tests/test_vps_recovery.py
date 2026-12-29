from pathlib import Path
from tempfile import TemporaryDirectory
import json
import sys
import unittest
from unittest.mock import patch

from test_acma import REGISTER, TERRITORY
from scripts import vps_recovery as vps

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "collectors"))
from collectors.north_america import capture

MICHIGAN = b'''<li class="accordion-item"><h3>Example Casino</h3>
<ul><li>Platform Providers: Platform</li><li>Authorized Activities: Gaming</li>
<li>Tribe: Example community</li></ul></li>'''
AT = "2026-11-28T02:00:00Z"
OLD = "2026-11-27"
PERMIT, URL = next(iter(vps.cga.DEFAULT_CERTIFICATES.items()))
CERT = f"""<h1>Certificate B2C</h1><p>Application status: Granted. License status: Suspended.</p>
<p>This is to certify that Example N.V., a company incorporated under the laws of Curaçao with
Company Number <b>12345 </b>is licensed by the Curaçao Gaming Control Board since 20/Jul/2024 to
offer games of chance under license number {PERMIT} in accordance with the LOK.</p>""".encode()


class IndependentSources(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        directory = patch.object(vps, "SOURCES", Path(folder.name))
        directory.start()
        self.addCleanup(directory.stop)
        self.write("check", dict(last_attempt=OLD+"T23:00:00Z", checked_at=OLD+"T00:00:00Z",
            failed_sources=["mgcb", "acma"], source_checks={}, failed_certificate_checks=[PERMIT]))
        self.write("mgcb", capture("mgcb", MICHIGAN, OLD))
        self.write("acma", dict(id="acma", checked_at=OLD,
            licences=vps.acma.licences(REGISTER, TERRITORY, OLD), actions=[{"id":"case"}]))
        self.write("cga", dict(checked_at=AT[:10], licence_certificates={PERMIT:URL},
            certificate_checks=[dict(licence_id=PERMIT, attempted=AT[:10], url=URL, state="unavailable", last_verified=None)],
            licences=[dict(licence_id=PERMIT, date_basis="issued", date=OLD, url="https://example.org/pdf",
                scope="Online gaming · B2C. Register entry", entity="Example N.V.",
                company_registration="12345", status="Indefinite")]))
        self.pages = {vps.MGCB:MICHIGAN, vps.acma.EXPORT:json.dumps(REGISTER).encode(),
                      vps.acma.NT:TERRITORY.encode(), URL:CERT}

    def write(self, key, data):
        (vps.SOURCES / (key+".json")).write_text(json.dumps(data))

    def collect(self):
        with patch.object(vps, "download", side_effect=self.pages.__getitem__):
            return vps.collect()

    def test_only_confirmed_directories_advance(self):
        del self.pages[URL]
        evidence = self.collect()
        self.assertEqual(set(evidence), {"acma", "mgcb"})
        self.assertEqual(set(evidence["mgcb"]), {"page_sha256", "sha256"})
        self.assertEqual(set(evidence["acma"]), {"sha256"})
        previous = vps.read("check")
        vps.apply(evidence, AT)
        check = vps.read("check")
        for field in ("last_attempt", "checked_at", "failed_sources", "failed_certificate_checks"):
            self.assertEqual(check[field], previous[field])
        for key in evidence:
            self.assertEqual(check["source_checks"][key], AT)
            self.assertEqual(vps.read(key)["licences"][0]["date"], AT[:10])
        self.assertEqual(vps.read("acma")["actions"], [{"id":"case"}])
        with self.assertRaises(ValueError):
            vps.apply(evidence, AT)

    def test_changed_directory_or_extra_field_rejects_whole_receipt(self):
        self.pages[vps.MGCB] = MICHIGAN.replace(b"Gaming", b"Other")
        for evidence in [self.collect(), {"mgcb":{"sha256":"a"*64}}, {"acma":{"sha256":"x"}},
                         {"other":{}}, {}, {"acma":dict(self.collect()["acma"], raw="x")}]:
            with self.assertRaises(ValueError):
                vps.apply(evidence, AT)
        self.assertEqual(vps.read("check")["source_checks"], {})
        self.assertEqual(vps.read("acma")["checked_at"], OLD)
        self.assertEqual(vps.read("cga")["certificate_checks"][0]["state"], "unavailable")

    def test_same_day_identity_and_explicit_status_required(self):
        facts = self.collect()[PERMIT]
        for fields in (dict(status="Unknown"), dict(entity="Other"), dict(company_registration="42"),
                       dict(licensed_since="2099-01-01"), dict(licence_id="different")):
            with self.assertRaises(ValueError):
                vps.apply({PERMIT:dict(facts, **fields)}, AT)
        with self.assertRaises(ValueError):
            vps.apply({PERMIT:facts}, "2026-11-29T02:00:00Z")
        vps.apply({PERMIT:facts}, AT)
        row, = vps.read("cga")["licences"]
        self.assertEqual((row["status"], row["active"], row["issued_date"]), ("Suspended", False, OLD))
        self.assertEqual(vps.read("check")["failed_certificate_checks"], [])
        self.assertEqual(vps.read("check")["source_checks"], {})

    def test_no_observation_preserves_the_last_failure_for_local_diagnostics(self):
        failure = TimeoutError("private upstream detail")
        with patch.object(vps, "download", side_effect=failure), \
                self.assertRaisesRegex(ValueError, "^No complete independent observations$") as context:
            vps.collect()
        self.assertIs(context.exception.__cause__, failure)
        self.assertEqual(vps.read("check")["source_checks"], {})

    def test_unavailable_or_old_evidence_never_advances(self):
        with self.assertRaises(ValueError):
            vps.apply(self.collect(), OLD+"T12:00:00Z")
        with self.assertRaises(ValueError):
            vps.download("https://example.org/unreviewed")
        self.pages = {vps.MGCB:MICHIGAN[:-5], vps.acma.EXPORT:b"[]", URL:b"denied"}
        with self.assertRaises(ValueError):
            self.collect()

    def test_dutch_licences_and_enforcement_must_match_before_advancing(self):
        current = json.loads((ROOT / "sources/ksa.json").read_bytes())
        for key in ("checked_at", "observed_at"):
            current[key] = AT[:10]
        for row in current["licences"]:
            row["date"] = AT[:10]
        proof = vps.dutch_digest(current)
        with patch.object(vps.ksa, "collect", return_value=current):
            self.assertEqual(vps.netherlands(), proof)
        old = json.loads(json.dumps(current))
        old.update(checked_at=OLD, observed_at=OLD)
        for record in old["licences"]:
            record["date"] = OLD
        self.write("ksa", old)
        # Exercise rejected changes even in the presence of a correct second authority.
        for changed in ("licences", "actions", "review", "extra"):
            copy = json.loads(json.dumps(current))
            if changed in ("licences", "actions"):
                copy[changed][0]["entity"] += " revised"
            bad = vps.dutch_digest(copy)
            if changed == "review":
                bad["review_sha256"] = "0" * 64
            if changed == "extra":
                bad["extra"] = True
            with self.assertRaises(ValueError):
                vps.apply({"ksa": bad, "mgcb": self.collect()["mgcb"]}, AT)
            self.assertEqual(vps.read("ksa"), old)
            self.assertEqual(vps.read("mgcb")["checked_at"], OLD)
        before = vps.read("check")
        vps.apply({"ksa": proof}, AT)
        self.assertEqual(vps.read("ksa"), current)
        status = vps.read("check")
        self.assertEqual(status["source_checks"], {"ksa": AT})
        for key in ("failed_sources", "last_attempt", "checked_at"):
            self.assertEqual(status[key], before[key])
        with self.assertRaises(ValueError):
            vps.apply({"ksa": proof}, AT)

    def test_outdated_roster_does_not_block_complete_independent_directory(self):
        evidence = self.collect()
        original = vps.read("cga")
        day = "2026-11-29T00:00:00Z"
        with self.assertRaises(ValueError):
            vps.apply({**evidence, PERMIT:dict(evidence[PERMIT], extra="unexpected")}, day)
        vps.apply(evidence, day)
        self.assertEqual(vps.read("cga"), original)
        check = vps.read("check")
        self.assertEqual(check["source_checks"], {"mgcb":day, "acma":day})
        self.assertEqual(check["failed_certificate_checks"], [PERMIT])
        self.assertNotIn("certificate_verified_at", check)

    def test_dutch_reader_accepts_only_pinned_decisions_and_public_register(self):
        self.assertIn(vps.ksa.API, vps.KSA_URLS)
        self.assertEqual(len(vps.KSA_URLS), len(vps.KSA_RECEIPTS)+1)
        self.assertTrue(any(x.startswith("https://data.rechtspraak.nl/") for x in vps.KSA_URLS))
        with self.assertRaises(ValueError):
            vps.ksa.download("https://kansspelautoriteit.nl/other", None)
