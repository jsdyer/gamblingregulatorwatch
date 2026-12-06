from pathlib import Path
import sys
import unittest
from lxml import html

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build import link
from licence_fees import fee_page, roster_example
from model import ROOT, read


class Fees(unittest.TestCase):
    def setUp(self):
        self.schedules = read(ROOT / "config/licence-fees.json")
        self.regs = read(ROOT / "config/regulators.json")

    def test_crawlable_sources_examples_and_new_preset(self):
        self.schedules["agco"]["presets"].append(57)
        doc = html.fromstring(fee_page(self.schedules, self.regs, link))
        self.assertTrue(doc.xpath('//section[@id="agco"]//button[@data-value="57"]'))
        for key, fee in self.schedules.items():
            card = doc.get_element_by_id(key)
            self.assertIn(fee["summary"],card.text_content())
            self.assertIn(fee["url"],card.xpath('.//a/@href'))
            self.assertIn(fee["note"],card.text_content())
            for label, address in fee.get("references",[]):
                self.assertIn(address,card.xpath('.//a/@href'))
                self.assertIn(label,card.text_content())
            self.assertIn("../regulators/"+key+"/",card.xpath('.//a/@href'))
            self.assertEqual(card.find('.//time').text,fee["checked"])

    def test_roster_counts_distinct_numbers_and_uses_original_status(self):
        reg = {"source_versions":{"licences":{"as_of":"2026-12-04","url":"https://example.org/register"}}}
        row = dict(licence_id="1",entity="A",status="Active",register_status="Indefinite",
                   scope="B2C online gaming",url="https://example.org/seal",register_record_url="https://example.org/roster")
        rows = [(row,"a"),(row,"a"),(dict(row,licence_id="2",scope="Online gaming · B2B"),"b"),
                (dict(row,licence_id="3",register_status="Expired"),"c")]
        result = roster_example(reg,rows,self.schedules["cga"]["rates"],link)
        self.assertIn("€71,940",result)
        self.assertIn("https://example.org/roster",result)
        self.assertNotIn("example.org/seal",result)
        self.assertNotIn("records/c/",result)

    def test_reject_missing_evidence(self):
        self.schedules["cga"]["url"] = "javascript:bad()"
        with self.assertRaises(ValueError):
            fee_page(self.schedules,self.regs,link)
