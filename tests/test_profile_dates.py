from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build import link
from cga_profile import cga_chronology, cga_summary
from tobique import homepage_calendar, tobique_calendar


class RecordDates(unittest.TestCase):
    def test_action_effect_and_edition_are_independent(self):
        source = "https://example.org/enforcement"
        op = {"licences": [], "actions": [{"entity":"Example", "regulator":"cga", "type":"Licence revocation",
              "effective_date":"2025-03-04", "licence_id":"EX/1", "status":"Revoked", "url":source}]}
        reg = {"source_versions":{"actions":{"as_of":"2025-12-11"}}}
        body = cga_chronology(op,reg,link)
        self.assertLess(body.index("2025-03-04"), body.index("2025-12-11"))
        self.assertIn("Licence revocation took effect", body)
        self.assertIn("Enforcement register edition", body)
        self.assertIn("effective 2025-03-04", cga_summary(op,reg))

    def test_historical_and_new_classes_render_without_inferred_status(self):
        rows = [
            {"entity":"Company & Co", "regulator":"tobique","scope":"B2B remote gambling","expiry_date":"2026-12-01"},
            {"entity":"Company & Co", "regulator":"tobique","licence_class":"B2C","expiry_date":"2027-01-15"},
            {"entity":"Third", "regulator":"elsewhere","licence_class":"B2C","expiry_date":"2027-02-20"},
        ]
        calendar = tobique_calendar([{"slug":"company","licences":rows}],{
            "checked_at":"2026-12-02","register_url":"https://example.org/register"},link)
        self.assertIn("2 entries</strong> for 1 named",calendar)
        self.assertIn('data-holder="Company &amp; Co" data-class="B2B"',calendar)
        self.assertIn('id="expiry-2027-01"',calendar)
        self.assertNotIn("2027-02",calendar)


    def test_home_calendar_links_undated_rows_and_uses_the_observation_date(self):
        op = {"slug": "holder", "licences": [
            {"entity": "Holder & Co", "regulator": "tobique", "scope": "B2B service", "expiry_date": ""},
            {"entity": "Holder & Co", "regulator": "tobique", "licence_class": "other", "expiry_date": ""},
        ]}
        reg = {"checked_at": "2026-12-02", "source_versions": {"licences": {"observed": "2026-11-30"}},
               "register_url": "https://example.org/register"}
        result = homepage_calendar([op], reg, link)
        self.assertIn('./regulators/tobique/#expiry-undated', result)
        self.assertIn('Date unavailable, 2 licence entries', result)
        self.assertIn('1 B2B · 1 Unspecified', result)
        self.assertIn('Holder &amp; Co', result)
        self.assertIn('2026-11-30', result)
        self.assertNotIn('2026-12-02', result)
        self.assertEqual(homepage_calendar([], reg, link), "")
