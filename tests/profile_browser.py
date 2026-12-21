"""Follow a real claim to its source, then cite only the public profile."""
import json
from pathlib import Path

from playwright.sync_api import expect


def check_profile(page, base):
    data = Path(__file__).resolve().parents[1] / "dist/data"
    edition = json.loads((data / "edition.json").read_text())
    status = json.loads((data / "status.json").read_text())
    people = edition["operators"]
    person = next((op for op in people if op["licences"] and op["actions"]), people[0])
    route = base + "records/" + person["slug"] + "/"
    previous = page.viewport_size
    try:
        page.set_viewport_size({"width": 320, "height": 844})
        page.goto(route + "?omit=private-example")
        expect(page.locator(".file-head h1")).to_have_text(person["name"])
        expect(page.locator(".file-meta time")).to_have_text(edition["built_at"])
        authorities = {r["regulator"] for r in person["licences"] + person["actions"]}
        expect(page.locator(".source-check")).to_have_count(len(authorities))
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        mock_print_and_copy = """() => {
            Object.defineProperty(navigator, "clipboard", {configurable:true,
                value:{writeText:async text=>{window.citation=text}}});
            window.print = () => {window.printed=true};
        }"""
        page.evaluate(mock_print_and_copy)
        page.click("#copy-citation")
        expect(page.locator("#citation-response")).to_contain_text("Citation copied")
        copied = page.evaluate("window.citation")
        assert "private-example" not in copied
        assert person["name"] in copied and edition["built_at"] in copied
        assert page.locator('link[rel="canonical"]').get_attribute("href") in copied
        for authority in edition["regulators"]:
            if authority["id"] in authorities:
                assert authority["name"] in copied
                if authority.get("checked_at"):
                    assert authority["checked_at"] in copied
        page.evaluate("() => {navigator.clipboard.writeText=()=>Promise.reject(new Error('blocked'))}")
        page.click("#copy-citation")
        expect(page.locator("#citation-response textarea")).to_have_value(copied)
        page.click("#print-record")
        assert page.evaluate("window.printed")
        page.emulate_media(media="print")
        expect(page.locator(".print-ref")).to_be_visible()
        expect(page.locator("#citation-response")).to_be_hidden()
        page.emulate_media(media="null")
        if person["licences"]:
            page.click('.file-nav a[href="#entries"]')
            expect(page.locator("#entries:target")).to_be_visible()
            records = page.locator(".file-entries li")
            expect(records).to_have_count(len(person["licences"]))
            entry = person["licences"][0]
            expect(records.first).to_contain_text(entry["date_basis"])
            expect(records.first.locator(".official a")).to_have_attribute("href", entry["url"])
            if len(person["licences"]) >= 3:
                page.click(".entry-guide summary")
                links = page.locator(".entry-guide a")
                expect(links).to_have_count(len(person["licences"]))
                links.last.click()
                expect(records.last).to_have_id(page.url.split("#")[-1])
        if person["actions"]:
            action = person["actions"][0]
            page.goto(route + "#action-" + action["id"])
            expect(page.locator(".file-notice:target h3")).to_have_text(action["title"])
            expect(page.locator(".file-notice:target .official a")).to_have_attribute("href", action["url"])
        page.set_viewport_size({"width": 1280, "height": 840})
        page.click('.file-nav a[href="#verification"]')
        expect(page.locator("#verification:target")).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        # An incomplete refresh must remain visible even when quoting a record.
        failed = set(status.get("failed_sources", []))
        failed_seals = set(status.get("failed_certificate_checks", []))
        for selector, condition in (
            (".file-alert", lambda row: row["regulator"] in failed),
            (".certificate-panel li", lambda row: row["regulator"] == "cga" and row.get("licence_id") in failed_seals),
        ):
            affected = next((op for op in people if any(condition(r) for r in op["licences"])), None)
            if affected:
                page.goto(base + "records/" + affected["slug"] + "/")
                expect(page.locator(selector).first).to_be_visible()
                page.evaluate(mock_print_and_copy)
                page.click("#copy-citation")
                for warning in page.locator(selector).all_text_contents():
                    assert warning.strip() in page.evaluate("window.citation")
    finally:
        page.emulate_media(media="null")
        page.set_viewport_size(previous)
