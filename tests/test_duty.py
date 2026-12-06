from pathlib import Path
import sys
import unittest
from lxml import html

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from duty import duty_page


class Duty(unittest.TestCase):
    def test_new_example_and_static_evidence(self):
        config = dict(reviewed='2026-12-06', examples=[['A & B',1,2,3]])
        page = html.fromstring(duty_page(config))
        self.assertEqual(page.xpath('string(//button)'), 'A & B')
        self.assertEqual(page.xpath('//button/@data-amounts'), ['1,2,3'])
        self.assertIn('£20,000',page.text_content())
        self.assertEqual(len(page.xpath('//a[starts-with(@href,"https://")]')),2)
        config['examples'][0][-1] = -1
        self.assertRaises(ValueError,duty_page,config)
