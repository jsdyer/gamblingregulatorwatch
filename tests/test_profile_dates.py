from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build import link, profile, record_title
from cga_profile import cga_chronology, cga_summary
from tobique import tobique_calendar
from register_views import licence_rows, register_picker, year_chart


class RecordDates(unittest.TestCase):
    def test_ontario_directory_tally_and_observation_do_not_manufacture_a_publication_date(self):
        reg = {"id": "agco", "name": "Authority", "jurisdiction": "Ontario", "checked_at": "2026-12-18",
               "register_url": "https://example.org/register", "operator_count": 4, "licence_count": 3,
               "action_count": 1, "source_versions": {"licences": {"operators": 3, "websites": 8}}}
        body = register_picker([reg], {}, link)
        self.assertIn("8 websites across 3 contracted operators", body)
        self.assertIn("Source checked 2026-12-18", body)
        self.assertIn("no edition date", body)
        reg["source_versions"]["licences"]["as_of"] = "2026-12-09"
        body = register_picker([reg], {}, link)
        self.assertIn("Register dated 2026-12-09", body)
        self.assertNotIn("no edition date", body)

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


    def test_holder_summary_keeps_classes_separate_and_uses_source_date(self):
        op = dict(name="Example Company", actions=[], licences=[
            dict(regulator="tobique", scope="B2B remote gambling", expiry_date="2026-01-01"),
            dict(regulator="tobique", licence_class="B2C", expiry_date="2027-06-03")])
        reg = dict(checked_at="2026-12-01", source_versions={"licences":{"observed":"2026-11-25"}})
        text = profile(op, {"tobique":reg})
        self.assertIn("checked on 2026-11-25", text)
        self.assertIn("B2B expiry 2026-01-01, B2C expiry 2027-06-03", text)

    def test_malta_summary_keeps_seal_and_decision_dates_separate(self):
        op = dict(name="Example", licences=[dict(regulator="mga", date_basis="observed",
                  date="2026-11-25", licence_id="EX/9", status="Cancelled")],
                  actions=[dict(regulator="mga", date="2025-10-04", title="Suspension")])
        text = profile(op, {"mga":{"name":"Malta Gaming Authority"}})
        self.assertIn("EX/9", text)
        self.assertIn("“Cancelled” on 2026-11-25", text)
        self.assertIn("2025-10-04 — Suspension", text)

    def test_source_picker_and_years_use_only_the_regulators_own_date_field(self):
        row = dict(entity="Holder & Co", status="Listed", url="https://example.org/holder")
        op = {"slug": "holder", "licences": [
            dict(row, regulator="cga", expiry_date="2027-01-03"),
            dict(row, regulator="cga", end_date="2026-09-08"),
            dict(row, regulator="ukgc", end_date="2028-01-03"),
        ]}
        rows = licence_rows([op])
        reg = {"id": "cga", "name": "Authority", "jurisdiction": "Curaçao", "checked_at": "2026-11-30",
               "register_url": "https://example.org/register", "operator_count": 1, "licence_count": 2, "action_count": 0,
               "source_versions": {"licences": {"as_of": "2026-11-20"}}}
        uk = dict(reg, id="ukgc", jurisdiction="Great Britain", licence_count=1)
        extra = dict(reg, id="new", jurisdiction="New jurisdiction", licence_count=0)
        picker = register_picker([reg, uk, extra], rows, link)
        self.assertIn("Listed expiries appear on 1 of 2 included entries.", picker)
        self.assertIn("Register dated 2026-11-20", picker)
        self.assertIn("./regulators/new/", picker)
        self.assertIn("activity start and end dates", picker)
        chart = year_chart(reg, rows["cga"], link)
        self.assertIn('id="register-year-2027"', chart)
        self.assertIn('id="register-year-undated"', chart)
        self.assertIn("Holder &amp; Co", chart)
        self.assertNotIn("2026-09-08", chart)
        self.assertNotIn("2028-01-03", chart)

class DirectoryTest(unittest.TestCase):
    def test_record_title_distinguishes_entries_from_actions(self):
        regs = {"ukgc": {"name": "Gambling Commission", "jurisdiction": "Great Britain",
                         "checked_at": "2026-12-08"}, "agco": {"jurisdiction": "Ontario, Canada"}}
        op = {"name": "Example & Co", "actions": [],
              "licences": [{"regulator": "ukgc", "licence_id": "ABC/123"}]}
        self.assertEqual(record_title(op, regs, {"ukgc"}), "Example & Co — register entries in Great Britain")
        summary = profile(op, regs)
        self.assertIn("Example & Co", summary)
        self.assertIn("ABC/123", summary)
        self.assertIn("Source checked 2026-12-08", summary)
        op["actions"].append({"regulator": "agco"})
        self.assertEqual(record_title(op, regs, {"agco", "ukgc"}),
                         "Example & Co — records from Great Britain and Ontario")
        op["licences"] = []
        self.assertEqual(record_title(op, regs, {"agco"}), "Example & Co — regulatory notices in Ontario")

    def test_regulator_scope_and_escaping(self):
        from directories import operator_directory
        regs = {"mga": {"name": "Malta"}, "other": {"name": "Other"}}
        ops = [{"slug":"one", "name":"A & B", "actions":[], "licences":[
            {"regulator":"mga", "licence_id":"MGA/1"}, {"regulator":"other", "licence_id":"OTHER/2"}]}]
        html = operator_directory(ops, regs, link, "../../records/", only="mga")
        self.assertIn("A &amp; B", html)
        self.assertIn("MGA/1", html)
        self.assertNotIn("OTHER/2", html)
        ops[0]["actions"].append({"regulator": "other"})
        self.assertNotIn("Published notices", operator_directory(ops, regs, link, "../../records/", only="mga"))
        self.assertIn("Published notices", operator_directory(ops, regs, link, "../../records/", only="other"))


class CertificateHistory(unittest.TestCase):
    def test_failed_lookup_discloses_history_only_for_its_own_licence(self):
        from cga_profile import certificate_panel, certificate_receipt
        url='https://cert.cga.cw/token?id=23'
        item=dict(licence_id='OGL/2024/12/0023', url=url, state='unavailable', attempted='2026-12-19',
                  last_verified='2026-12-05', last_status='Active')
        reg=dict(licence_certificates={item['licence_id']:url}, certificate_checks=[item], checked_at='2026-12-19')
        text=certificate_panel(reg,link)
        self.assertIn('Historical observation only',text)
        self.assertIn('Current certificate status unknown',text)
        self.assertEqual(certificate_panel(reg,link,{'OGL/2024/12/0056'}),'')
        self.assertNotIn('Active',str(certificate_receipt(reg)))
        for change in [dict(last_verified='2027-01-01'),dict(state='verified'),dict(url='https://example.com/')]:
            with self.assertRaises(ValueError):
                certificate_receipt(dict(reg,certificate_checks=[dict(item,**change)]))
        with self.assertRaises(ValueError):
            certificate_receipt(dict(reg,certificate_checks=[]))
