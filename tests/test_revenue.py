from pathlib import Path
import sys
import unittest
from lxml import html

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build import link
from model import ROOT, read
from revenue import revenue_page


class Accounts(unittest.TestCase):
    def setUp(self):
        self.data = read(ROOT / "config/regulator-revenue.json")
        self.regs = {key: {"name": key} for key in self.data}

    def render(self):
        return html.fromstring(revenue_page(self.data, self.regs, link))

    def test_crawlable_evidence_and_comparisons(self):
        page = self.render()
        for key, row in self.data.items():
            card = page.get_element_by_id(key)
            links = card.xpath('.//a/@href')
            self.assertTrue(set(row["sources"].values()).issubset(links))
            self.assertIn("../licence-fees/#"+key, links)
            self.assertIn("../regulators/"+key+"/", links)
        self.assertIn("C$70,297,000", page.text_content())
        self.assertIn("£91.92", page.text_content())
        self.assertIn("€10,000 higher", page.text_content())

    def test_no_silent_reconciliation_or_unsafe_links(self):
        self.data["mga"]["rows"].pop("Difference in the published figures")
        with self.assertRaises(ValueError):
            self.render()
        self.data.pop("mga")
        self.data["agco"]["sources"]["bad"] = "javascript:bad()"
        with self.assertRaises(ValueError):
            self.render()

    def test_new_line_and_decrease(self):
        self.data["agco"]["rows"]["Additional line"] = [10000000, 0]
        self.data["agco"]["totals"][0] += 10000000
        self.assertIn("C$4,412,000 decrease", self.render().text_content())
