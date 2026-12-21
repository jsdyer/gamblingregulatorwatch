"""Checks for the published-action timeline and its evidence links."""
import csv
import json
from pathlib import Path
from playwright.sync_api import expect


def check_actions(page, base):
    data = json.loads((Path(__file__).resolve().parents[1] / 'dist/data/edition.json').read_text())
    entries = [(op, action) for op in data['operators'] for action in op['actions']]
    if not entries:
        return
    previous = page.viewport_size
    try:
        page.set_viewport_size({'width': 390, 'height': 844})
        page.goto(base + '#actions')
        page.wait_for_selector('#action-list summary')
        expect(page.locator('#action-result')).to_contain_text(f'{len(entries):,} record')
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        if page.is_visible('#action-next'):
            page.click('#action-next')
            expect(page.locator('.action-pages span')).to_contain_text('Page 2')
            page.click('#action-prev')
        sample = next(((op, action) for op, action in entries if action.get('date') and action.get('url')), None)
        if sample is None:
            return
        op, record = sample
        page.select_option('#action-regulator', record['regulator'])
        year = record['date'][:4]
        column = page.locator(f'#action-bars [data-year="{year}"]')
        column.press('Enter')
        expect(column).to_have_attribute('aria-pressed', 'true')
        expect(page.locator('#action-year')).to_have_value(year)
        filtered = [action for _,action in entries if action['regulator']==record['regulator']
                    and (action.get('date') or '').startswith(year)]
        expect(page.locator('#action-result')).to_contain_text(f'{len(filtered):,} record')
        with page.expect_download() as event:
            page.click('#action-download')
        with event.value.path().open(encoding='utf-8-sig', newline='') as handle:
            exported = list(csv.DictReader(handle))
        assert len(exported) == len(filtered)
        target = f"records/{op['slug']}/#action-{record['id']}"
        assert any(row['Operator evidence'].endswith(target) and row['Official record']==record['url'] for row in exported)
        page.fill('#action-query', record.get('entity') or op['name'])
        first = page.locator('#action-list details').first
        first.locator('summary').click()
        expect(first.locator('.action-meta').first).to_be_visible()
        assert first.locator('.action-links a').first.get_attribute('href').startswith(('https://', 'http://'))
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        before = page.url
        page.fill('#action-query','zz-absent-transaction-98765')
        expect(page.locator('#action-download')).to_be_disabled()
        assert page.url == before
        page.click('#action-reset')
        expect(page.locator('#action-regulator')).to_have_value('')
        expect(page.locator('#action-year')).to_have_value('')
        expect(page.locator('#action-query')).to_be_focused()
    finally:
        page.set_viewport_size(previous)
