"""Exercise keyboard lookups, private host checks and shareable comparisons."""
import json
from pathlib import Path

from playwright.sync_api import expect


def check_watch(page, base):
    data = Path(__file__).resolve().parents[1] / "dist/data"
    edition = json.loads((data / "edition.json").read_text(encoding="utf-8"))
    status = json.loads((data / "status.json").read_text(encoding="utf-8"))
    regulators = {r["id"]: r for r in edition["regulators"]}
    people = edition["operators"]
    original = page.viewport_size
    try:
        page.set_viewport_size({"width": 390, "height": 844})
        page.goto(base)
        query = page.locator("#quick-query")
        expect(query).to_be_visible()
        page.click("#source-dates summary")
        dates = page.locator("#source-dates li")
        expect(dates).to_have_count(len(regulators))
        for rid, reg in regulators.items():
            row = dates.filter(has=page.locator(f'a[href^="./regulators/{rid}/"]'))
            expect(row).to_contain_text((reg.get("checked_at") or "")[:10] or "date unavailable")
            if rid in status.get("failed_sources", []):
                expect(row).to_contain_text("Earlier records retained")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.click("#source-dates summary")

        # Follow an exact licence via the listbox even if a refresh replaces this example.
        refs = {op["licences"][0]["licence_id"]: op for op in people
                if len(op["licences"]) == 1 and op["licences"][0].get("licence_id")}
        if refs:
            ref = "OGL/2023/174/0082"
            if ref not in refs:
                ref = max(refs, key=len)
            op = refs[ref]
            query.fill(ref)
            first = page.locator('#shortlist [role="option"]').first
            expect(first).to_contain_text(ref)
            expect(first.locator("strong")).to_have_text(op["name"])
            query.press("ArrowDown")
            expect(first).to_have_attribute("aria-selected", "true")
            expect(query).to_have_attribute("aria-activedescendant", first.get_attribute("id"))
            query.press("Escape")
            expect(query).to_have_attribute("aria-expanded", "false")
            query.press("ArrowDown")
            query.press("Enter")
            preview = page.locator("#operator-preview")
            expect(preview.locator("h3")).to_have_text(op["name"])
            expect(preview).to_contain_text(ref)
            expect(preview.locator(".preview-checks a").first).to_be_visible()
            if ref in status.get("failed_certificate_checks", []):
                expect(preview).to_contain_text("certificate status is unknown")
            page.click("#reset")

        repeat = page.locator('#chosen-filters [data-filter="repeat"]')
        repeat.click()
        expect(repeat).to_have_attribute("aria-pressed", "true")
        expect(page.locator("#record-filter")).to_have_value("repeat")
        count = sum(bool(op["repeat"]) for op in people)
        assert page.inner_text("#result-count").startswith(f"{count:,} matching operator")
        page.click("#reset")
        expect(repeat).to_have_attribute("aria-pressed", "false")

        _check_host(page, query)
        if {"agco", "ukgc"} <= regulators.keys():
            _check_comparison(page, base, regulators)
    finally:
        page.set_viewport_size(original)


def _check_host(page, query):
    # Never allow a regression in the lookup to visit the example host.
    requests = []

    def observe(request):
        requests.append(request.url + " " + (request.post_data or ""))

    def block(route):
        route.abort()

    page.route("**/*example.invalid/**", block)
    page.on("request", observe)
    try:
        before = page.url
        query.fill("https://www.example.invalid:8080/private-path?token=private-probe")
        expect(page.locator("#shortlist strong")).to_have_text("example.invalid")
        query.press("Enter")
        expect(query).to_have_value("")
        expect(page.locator("#site-input")).to_have_value("example.invalid")
        expect(page.locator("#site-result .finding")).to_contain_text("status unknown")
        visible = page.inner_text("body")
        assert "private-probe" not in visible and "private-path" not in visible
        assert not page.locator('a[href*="private-probe"], a[href*="example.invalid"]').count()
        page.click("#clear-host")
        expect(page.locator("#site-result")).to_be_empty()
        expect(page.locator("#site-input")).to_have_value("")
        query.fill("https://name:private-probe@example.invalid")
        query.press("Enter")
        expect(page.locator("#quick-error")).to_be_visible()
        expect(query).to_have_attribute("aria-invalid", "true")
        expect(page.locator("#site-result")).to_be_empty()
        assert page.url == before
        assert not any("example.invalid" in req or "private-probe" in req or "private-path" in req for req in requests)
        assert "private-probe" not in page.evaluate("JSON.stringify([localStorage, sessionStorage, history.state])")
    finally:
        page.remove_listener("request", observe)
        page.unroute("**/*example.invalid/**", block)


def _check_comparison(page, base, regulators):
    page.goto(base + "?compare=agco%2Cukgc&discard=private-probe#regulators")
    expect(page.locator("#compare-a")).to_have_value("agco")
    expect(page.locator("#compare-b")).to_have_value("ukgc")
    page.click("#swap-regulators")
    expect(page.locator("#compare-a")).to_have_value("ukgc")
    expect(page.locator("#compare-b")).to_have_value("agco")
    headers = page.locator("#comparison thead th")
    for index, rid in enumerate(("ukgc", "agco"), 1):
        expect(headers.nth(index)).to_have_text(regulators[rid]["name"])
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.evaluate("""() => {
        const clipboard = Object.getOwnPropertyDescriptor(navigator, "clipboard");
        const print = window.print;
        Object.defineProperty(navigator, "clipboard", {configurable:true,
            value:{writeText:async text=>{window.copiedPair=text}}});
        window.print=()=>{window.printedPair=true};
        window.restorePair=()=>{
            if (clipboard) Object.defineProperty(navigator, "clipboard", clipboard);
            else delete navigator.clipboard;
            window.print=print;
            delete window.copiedPair;
            delete window.printedPair;
            delete window.restorePair;
        };
    }""")
    try:
        page.click("#copy-compare")
        assert page.evaluate("window.copiedPair") == base + "?compare=ukgc%2Cagco#regulators"
        page.click("#print-compare")
        assert page.evaluate("window.printedPair")
        page.emulate_media(media="print")
        expect(page.locator("#comparison")).to_be_visible()
        expect(page.locator("#comparison-note")).to_be_visible()
        expect(page.locator("#quick-query")).to_be_hidden()
        expect(page.locator("#print-compare")).to_be_hidden()
    finally:
        page.emulate_media(media="null")
        page.evaluate("() => {window.dispatchEvent(new Event('afterprint')); window.restorePair()}")
    expect(page.locator("#quick-query")).to_be_visible()
