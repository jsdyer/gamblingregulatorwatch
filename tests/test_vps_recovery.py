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
