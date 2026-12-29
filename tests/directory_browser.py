"""Check within-authority filters, exact host matching and an unavailable warning file."""
from playwright.sync_api import expect


def check_directory(page, base):
    original = page.viewport_size
    try:
        page.set_viewport_size({"width": 390, "height": 844})
        page.goto(base + "records/")
        page.wait_for_selector("#operator-filter")
        page.select_option("#authority-filter", "ukgc")
        page.select_option("#evidence-filter", "rn")
        first = page.locator("#operator-results li:visible").first
        expect(first).to_be_visible()
        assert first.evaluate("""item => {
          const position = item.dataset.authorities.split(' ').indexOf('ukgc');
          return position>=0 && item.dataset.kinds.split(' ')[position]==='rn';
        }""")
        page.select_option("#initial-filter", page.locator("#initial-filter option:enabled").nth(1).get_attribute("value"))
        page.press("#operator-filter", "Enter")
        expect(first.locator("a")).to_be_focused()
        page.click("#clear-directory")
        expect(page.locator("#initial-filter")).to_have_value("")
        expect(page.locator("#authority-filter")).to_have_value("")
        expect(page.locator("#evidence-filter")).to_have_value("")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.set_viewport_size({"width": 320, "height": 800})
        for path in ("regulators/tobique/", "records/warnings/tobique/"):
            page.goto(base + path)
            expect(page.locator(".pause-notice a")).to_have_attribute("href", "https://thetgc.ca/")
            expect(page.locator("#warning-table, #calendar-title")).to_have_count(0)
        page.goto(base + "records/warnings/mga/")
        page.wait_for_selector("#warning-host")
        rows = page.locator("#warning-table tbody tr")
        host = rows.first.get_attribute("data-host")
        count = rows.count()
        page.fill("#warning-host", "https://www." + host + "/my-account?secret=123")
        page.press("#warning-host", "Enter")
        expect(page.locator("#warning-results")).to_contain_text(host)
        assert "secret" not in page.input_value("#warning-host")
        matches = page.locator("#warning-table tbody tr:visible").evaluate_all(
            "items=>items.map(item=>item.dataset.host)")
        assert matches and all(hit == host for hit in matches)
        page.click("#reset-warnings")
        for selector, index in (("#warning-year", 1), ("#warning-status", 2)):
            if page.locator(selector).count():
                value = page.locator(selector + " option").nth(1).inner_text()
                page.select_option(selector, value)
                visible = page.locator("#warning-table tbody tr:visible").evaluate_all(
                    "items=>items.map(item=>item.cells["+str(index)+"].textContent)")
                assert visible and all(item.startswith(value) for item in visible)
                page.click("#reset-warnings")
        expect(page.locator("#warning-table tbody tr:visible")).to_have_count(count)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.goto(base + "records/warnings/")
        page.wait_for_selector("#warning-host")
        address = page.url
        page.fill("#warning-host", "https://www." + host + "/my-account?secret=123")
        page.press("#warning-host", "Enter")
        expect(page.locator("#warning-results article").filter(has_text="Malta Gaming Authority")).to_have_count(len(matches))
        assert "secret" not in page.inner_text("#warning-results") and address == page.url
        assert "secret" not in page.input_value("#warning-host")
        page.fill("#warning-host", "absent.example.invalid")
        expect(page.locator("#warning-results")).to_be_empty()
        page.press("#warning-host", "Enter")
        expect(page.locator("#warning-results")).to_contain_text("No exact")
        page.fill("#warning-host", "https://name:pass@example.invalid")
        page.press("#warning-host", "Enter")
        expect(page.locator("#warning-host")).to_have_attribute("aria-invalid", "true")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

        def unavailable(route):
            route.fulfill(status=503, body="Unavailable")
        page.route("**/data/warnings.json", unavailable)
        try:
            page.reload()
            expect(page.locator("#warning-results")).to_contain_text("unavailable")
            expect(page.locator("#warning-search")).to_be_hidden()
            expect(page.locator(".warning-lists a").first).to_be_visible()
        finally:
            page.unroute("**/data/warnings.json", unavailable)
    finally:
        if original:
            page.set_viewport_size(original)
