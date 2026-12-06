from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'collectors'))
from north_america import capture


class DirectoryTests(unittest.TestCase):
    def rows(self, region, html, previous=0):
        return capture(region, html.encode(), '2026-12-06', previous)['licences']

    def test_alberta_keeps_site_separate_from_operator_and_discards_tracking(self):
        card = '''<article class="operator-card"><template><h3>Sample</h3>
        <div class="operator-details_about-body">Operated by Example.
        <em>Operated by: Example Canada Ltd.</em></div>
        <a href="https://play.example.org/path?tag=abc">Site</a></template></article>'''
        rows = self.rows('aglc',card+card.replace('Sample','Another'))
        self.assertEqual([r['name'] for r in rows],['Sample','Another'])
        self.assertEqual(rows[0]['entity'],'Example Canada Ltd.')
        self.assertEqual(rows[0]['domain'],'play.example.org')
        self.assertNotIn('tag=abc',str(rows))
        self.assertEqual(rows[0]['date_basis'],'observed')
        self.assertNotIn('licence_id',rows[0])
        for html,previous in [(card,10),(card+card,0),(card.replace('Operated by','Unknown'),0)]:
            with self.assertRaises(ValueError):
                self.rows('aglc',html,previous)

    def test_michigan_distinguishes_tribe_and_platform(self):
        row, = self.rows('mgcb','''<div class="item accordion-item"><h3>Sample Casino</h3>
        <ul><li>Tribe: Community</li><li>Platform Providers: Platform</li>
        <li>Authorized Activities: Internet Casino Games</li></ul></div>''')
        self.assertEqual((row['entity'],row['name'],row['tribe']),('Sample Casino','Platform','Community'))
        self.assertFalse(row['operator_licence'])
        self.assertNotIn('Betting',row['scope'])

    def test_nevada_keeps_interactive_scope(self):
        row, = self.rows('ngc','''<table><caption>License Operators of Interactive Gaming</caption>
        <tbody><tr><td>Brand (Company)</td><td><a href="https://example.org">Site</a></td></tr></tbody></table>''')
        self.assertEqual((row['entity'],row['name']),('Company','Brand'))
        self.assertIn('interactive',row['status'])

    def test_new_jersey_preserves_separate_roles_and_affiliate(self):
        def panel(name,body):
            return f'<div class="CollapsiblePanel"><div class="CollapsiblePanelTab">{name}</div><div class="CollapsiblePanelContent">{body}</div></div>'
        rows = self.rows('njccc',panel('Hotel','Casino Licensee (manager): A<br>Parent Company: B<br>Casino Licensee (owner/operator): C<br>Parent Company: D')+panel('Affiliate','Affiliate of: Hotel'))
        self.assertEqual([r['entity'] for r in rows],['A','C','Affiliate'])
        self.assertEqual(rows[1]['parent_company'],'D')
        self.assertFalse(rows[2]['operator_licence'])
        self.assertIn('manager',rows[0]['status'])
