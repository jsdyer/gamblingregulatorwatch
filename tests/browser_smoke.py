"""Exercise the published operator directory and filtered records at a project subpath."""
import json
import os
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import re
import tempfile
import threading
from playwright.sync_api import expect, sync_playwright

from actions_browser import check_actions
from directory_browser import check_directory
from profile_browser import check_profile
from watch_browser import check_watch

ROOT = Path(__file__).resolve().parents[1]
SLUG = "gamblingregulatorwatch"


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def main():
    dist = ROOT / "dist"
    edition = json.loads((dist / "data/edition.json").read_text(encoding="utf-8"))
    warnings = json.loads((dist / "data/warnings.json").read_text())
    list_count = len(warnings)
    operators = edition["operators"]
    regulators = edition["regulators"]
    assert operators and regulators
    person = next((item for item in operators if item["actions"] and item["licences"]), operators[0])
    with tempfile.TemporaryDirectory() as temp:
        (Path(temp) / SLUG).symlink_to(dist, target_is_directory=True)
        handler = partial(QuietHandler, directory=temp)
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{server.server_port}/{SLUG}/"
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"))
                for width, height, name in [(1280, 900, "desktop"), (390, 844, "mobile")]:
                    page = browser.new_page(viewport={"width": width, "height": height})
                    errors = []
                    page.on("pageerror", lambda e: errors.append(str(e)))
                    page.goto(url+"?sites=2026-12-25#site-names")
                    expect(page.locator("#fold-grid button")).to_have_count(53)
                    page.click("#fold-groups")
                    expect(page.locator("#fold-grid button")).to_have_count(34)
                    expect(page.locator("#fold-list li")).to_have_count(6)
                    assert "28 sites" in page.inner_text("#fold-why")
                    assert page.locator('#fold-list a').count()==0
                    page.click("#fold-next")
                    expect(page.locator("#fold-list li")).to_have_count(4)
                    page.click("#site-names summary")
                    shared=page.get_attribute("#fold-link","href")
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                    page.goto(shared)
                    page.reload()
                    expect(page.locator("#fold-list li")).to_have_count(4)
                    page.click("#fold-rows")
                    expect(page.locator("#fold-grid button[aria-pressed=true]")).to_have_count(4)
                    page.goto(url)
                    page.get_by_role("link", name="UK casino tax").click()
                    expect(page.locator("#tax")).to_have_text("£20,000")
                    page.get_by_role("button", name="Prizes exceed stakes").click()
                    expect(page.locator("#basis")).to_contain_text("£30,000 of loss")
                    page.get_by_role("button", name="Next period after that loss").click()
                    expect(page.locator("#tax")).to_have_text("£8,000")
                    page.fill("#prizes", "")
                    expect(page.locator("#duty-results")).to_be_hidden()
                    page.fill("#prizes", "950000")
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                    page.click('a[href="../regulators/ukgc/"]')
                    record = next(op for op in operators if any(r["regulator"] == "ukgc" for r in op["licences"]))
                    page.click('a[href="#profiles"]')
                    page.fill("#operator-filter", record["name"])
                    page.locator(f'.record-index a[href="../../records/{record["slug"]}/"]').click()
                    expect(page.locator("h1")).to_have_text(record["name"])
                    page.click('a[href="../../regulators/ukgc/#profiles"]')
                    expect(page.locator("#profiles")).to_contain_text("Great Britain")
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                    page.click('a[href="../../remote-gaming-duty/"]')
                    page.goto(url)
                    page.get_by_role("link", name="What does a licence cost?").click()
                    expect(page.locator("#cga .fee-result")).to_contain_text("47,450")
                    page.click('#cga button[data-value="100"]')
                    expect(page.locator("#cga .fee-result")).to_contain_text("4,745,000")
                    for rid,years,amount in [("aglc",5,"800,000"),("mgcb",2,"200,000"),("ngc",3,"750,000"),("njccc",2,"1,150,000")]:
                        page.click('#compare a[href="#'+rid+'"]')
                        page.click('#'+rid+' button[data-value="'+str(years)+'"]')
                        expect(page.locator('#'+rid+' .fee-result strong')).to_contain_text(amount)
                        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                        page.click('#'+rid+' a[href="../regulators/'+rid+'/"]')
                        page.click('a[href="../../licence-fees/#'+rid+'"]')
                        expect(page).to_have_url(url+"licence-fees/#"+rid)
                    page.fill("#units-agco", "7")
                    expect(page.locator("#agco .fee-result")).to_contain_text("700,000")
                    page.fill("#units-agco", "")
                    expect(page.locator("#agco .fee-result")).to_contain_text("Enter a whole number")
                    page.fill("#units-agco", "1")
                    expect(page.locator("#kahnawake .fee-result")).to_contain_text("52,000")
                    page.fill("#units-mga", "4000000")
                    expect(page.locator("#mga .fee-result")).to_contain_text("72,500")
                    page.click('#ukgc button[data-value="10499999"]')
                    expect(page.locator("#ukgc .fee-result")).to_contain_text("27,337")
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                    page.click('#cga a[href="../regulators/cga/"]')
                    page.click('a[href="../../licence-fees/#cga"]')
                    expect(page).to_have_url(url + "licence-fees/#cga")
                    page.click('a[href="../regulator-revenue/"]')
                    page.click('a[href="#mga"]')
                    amount = page.locator("#mga .income-row .absolute").nth(1)
                    share = page.locator("#mga .income-row .portion").nth(1)
                    expect(amount).to_be_visible()
                    expect(amount).to_have_text("€74,500,415")
                    page.locator("#share-mga").press("Space")
                    expect(amount).to_be_hidden()
                    expect(share).to_be_visible()
                    expect(share).to_have_text("€88.39")
                    expect(page.locator("#agco .income-row .absolute").first).to_be_visible()
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                    page.click('#mga a[href="../regulators/mga/"]')
                    page.click('a[href="../../regulator-revenue/#mga"]')
                    expect(page).to_have_url(url + "regulator-revenue/#mga")
                    page.click('#mga a[href="../licence-fees/#mga"]')
                    expect(page).to_have_url(url + "licence-fees/#mga")
                    page.goto(url + "records/")
                    page.fill("#operator-filter", person["name"])
                    assert page.locator(f'.record-index a[href="./{person["slug"]}/"]').is_visible()
                    page.fill("#operator-filter", "no-match-987654321")
                    expect(page.locator("#directory-total")).to_contain_text("No match")
                    page.click("#clear-directory")
                    expect(page.locator(".record-index li:visible")).to_have_count(len(operators))
                    page.goto(url)
                    expect(page.locator("#operator-workspace")).to_be_visible()
                    page.get_by_role("button", name="Try a register entry").click()
                    expect(page.locator("#site-result")).to_contain_text("Official listing")
                    host = page.input_value("#site-input")
                    page.fill("#quick-query", "https://www." + host.removeprefix("www.") + "/account?secret=123")
                    page.press("#quick-query", "Enter")
                    assert "secret" not in page.url and "secret" not in page.input_value("#site-input")
                    expect(page.locator("#site-result")).to_contain_text("Official listing")
                    page.get_by_role("button", name="Try a published warning").click()
                    expect(page.locator("#site-result")).to_contain_text("Read the published notice")
                    page.fill("#site-input","no-match.example.invalid")
                    page.press("#site-input","Enter")
                    expect(page.locator("#site-result")).to_contain_text("0 warning matches")
                    expect(page.locator("#site-result")).to_contain_text("status unknown")
                    page.get_by_role("button", name="Try an unlisted example").click()
                    sources = page.locator("#site-sources")
                    expect(sources).to_contain_text(f"of {len(regulators)} registers")
                    expect(sources.locator('tr[data-kind="Register"]')).to_have_count(len(regulators))
                    expect(sources.locator('tr[data-kind="Warning list"]')).to_have_count(list_count)
                    expect(sources).to_contain_text(f"{list_count} of {list_count} warning list")
                    sources.locator("summary").first.click()
                    britain = sources.locator('tr[data-authority="ukgc"]')
                    expect(britain).to_contain_text("Not searched")
                    expect(britain.locator("a")).to_have_attribute("href", "https://www.gamblingcommission.gov.uk/public-register/businesses")
                    ontario = sources.locator('tr[data-authority="agco"] a')
                    expect(ontario).to_have_attribute("href", "https://igamingontario.ca/en/player/regulated-igaming-market")
                    assert all("example.invalid" not in link for link in sources.locator("a").evaluate_all("links => links.map(a => a.href)"))
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                    page.fill("#site-input", "not a host")
                    expect(sources).to_be_hidden()
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                    page.route("**/data/warnings.json",lambda r:r.fulfill(status=503,body="Unavailable"))
                    page.reload()
                    page.get_by_role("button",name="Try a register entry").click()
                    expect(page.locator("#site-result")).to_contain_text("Warning lists unavailable")
                    expect(page.locator("#site-result")).not_to_contain_text("0 warning matches")
                    expect(sources.locator('tr[data-kind="Warning list"] b')).to_have_text(["Unavailable"] * list_count)
                    expect(sources.locator('tr[data-kind="Warning list"] a')).to_have_count(list_count)
                    expect(page.locator("#site-result")).to_contain_text("Official listing")
                    page.unroute("**/data/warnings.json")
                    page.reload()
                    expect(page.locator("#site-form")).to_be_visible()
                    page.fill("#site-input","")
                    page.evaluate("window.scrollTo(0,0)")
                    feature = page.locator(".featured-record")
                    expect(feature).to_contain_text(re.compile(r"(?<!\d)20\d{2}(?!\d)"))
                    assert feature.locator("a").count() > 0
                    picker = page.locator(".source-picker")
                    links = picker.locator("a[data-source]")
                    assert links.count() == len(regulators)
                    assert picker.locator("[data-source-panel]:visible").count() == 1
                    assert links.first.get_attribute("aria-current") == "true"
                    if any(r["id"] == "aglc" for r in regulators):
                        assert links.first.get_attribute("data-source") == "aglc"
                    expect(page.locator(".home-calendar")).to_have_count(0)
                    first_link = links.first.bounding_box()
                    assert first_link["y"] + first_link["height"] <= height
                    for rid in ("cga", "ksa", "tobique", "ukgc"):
                        if any(r["id"] == rid for r in regulators):
                            picker.locator(f'[data-source="{rid}"]').press("Enter")
                            panel = picker.locator("[data-source-panel]:visible")
                            expect(panel).to_have_attribute("data-source-panel", rid)
                            expect(panel).to_contain_text(next(r["name"] for r in regulators if r["id"] == rid))
                            assert panel.locator("a").first.get_attribute("href").startswith("./regulators/" + rid + "/")
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                    screenshots = ROOT / "browser-checks"
                    screenshots.mkdir(exist_ok=True)
                    page.screenshot(path=str(screenshots / f"{name}.png"), full_page=True)

                    query = page.get_by_role("searchbox", name="Operator or regulator")
                    panel = picker.locator("[data-source-panel]:visible")
                    rid = panel.get_attribute("data-source-panel")
                    panel.get_by_role("button", name="Find operators here").press("Enter")
                    expect(page.locator("#regulator-filter")).to_have_value(rid)
                    expect(page.locator("#operators-title")).to_be_focused()
                    # Inline source links collapsed on older Chromium with missing system font metrics.
                    source_link = page.locator("#authority-counts").get_by_role("link",name="Scope and official sources")
                    expect(source_link).to_be_visible()
                    assert source_link.bounding_box()["height"] >= 44
                    if width <= 480:
                        assert page.locator("#operators .section-top div p").bounding_box()["width"] >= width * .8
                        assert page.locator("#regulator-filter").bounding_box()["width"] >= width * .75
                    if panel.get_by_role("button", name="Operators with actions").count():
                        panel.get_by_role("button", name="Operators with actions").click()
                        expect(page.locator("#record-filter")).to_have_value("actions")
                    ref = next(l["licence_id"] for op in operators for l in op["licences"] if l.get("licence_id"))
                    page.locator("#quick-query").fill(ref)
                    page.locator("#quick-query").press("Enter")
                    expect(query).to_have_value(ref)
                    expect(page.locator("#regulator-filter")).to_have_value("")
                    expect(page.locator("#record-filter")).to_have_value("")
                    expect(page.locator(".matched-id a").first).to_contain_text(ref)
                    page.locator("#authority-counts button").first.click()
                    assert page.input_value("#regulator-filter")
                    expect(page.locator("#authority-counts")).to_contain_text("Register checked")
                    page.locator("#authority-counts button").first.click()
                    expect(query).to_have_value(ref)
                    expect(page.locator("#regulator-filter")).to_have_value("")
                    query.fill(person["name"])
                    row = page.locator("#operator-list article").filter(has=page.get_by_role("link", name=person["name"], exact=True)).first
                    expect(row).to_be_visible()
                    row.get_by_role("button").click()
                    expect(page.locator("#operator-preview h3")).to_have_text(person["name"])
                    expect(page).to_have_url(re.compile(r"[?&]operator="))
                    permalink = page.url
                    expect(page.locator("#operator-preview a.profile")).to_have_attribute("href", f"./records/{person['slug']}/")
                    page.reload()
                    expect(page.locator("#operator-preview h3")).to_have_text(person["name"])
                    expect(page).to_have_url(permalink)
                    assert (dist / "records" / person["slug"] / "index.html").is_file()
                    page.locator("#operator-preview button").click()

                    alias_case = next(((op, licence["name"]) for op in operators for licence in op["licences"]
                                       if licence.get("name") and licence["name"].casefold() != op["name"].casefold()), None)
                    if alias_case:
                        legal, alias = alias_case
                        query.fill(alias)
                        named = page.locator("#operator-list article").filter(has=page.get_by_role("link", name=legal["name"], exact=True))
                        expect(named.first).to_contain_text(alias)
                    query.fill("unmatched search -- 987654321")
                    expect(page.locator("#operator-list")).to_contain_text("No operator")
                    expect(page.locator("#export")).to_be_disabled()
                    page.locator("#reset").click()
                    expect(page.locator("#export")).to_be_enabled()
                    with page.expect_download() as downloading:
                        page.locator("#export").click()
                    assert downloading.value.suggested_filename.endswith(".csv")
                    query.fill(regulators[0]["name"])
                    expect(page.locator("#regulator-matches")).to_contain_text(regulators[0]["name"])
                    assert page.locator("#regulator-matches a").count() > 0
                    page.locator("#compare-a").select_option(regulators[-1]["id"])
                    expect(page.locator("#comparison thead th").nth(1)).to_have_text(regulators[-1]["name"])
                    if len(regulators) > 1:
                        assert page.locator("#compare-a").input_value() != page.locator("#compare-b").input_value()
                    expect(page.locator("#comparison")).to_contain_text("Distinct eligible cases")
                    if any(reg["id"] == "tobique" and reg["licence_count"] for reg in regulators):
                        page.goto(url + "regulators/tobique/")
                        holder = page.locator(".holder-table [data-holder]").first.get_attribute("data-holder")
                        page.locator("#holder-query").fill(".".join(holder.upper()))
                        preview = page.locator("#holder-preview li")
                        expect(preview.first).to_contain_text("published expiry")
                        assert 1 <= preview.count() <= 5
                        assert preview.first.locator("a").get_attribute("href").startswith("../../records/")
                        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                        page.locator("#clear-holders").click()
                        expect(page.locator("#holder-preview")).to_be_hidden()
                        first = page.locator(".expiry-bar").first
                        first.click()
                        selected = first.get_attribute("data-month")
                        expect(page.locator("#holder-month")).to_have_value(selected)
                        visible = page.locator(".holder-table tr[data-holder]:visible")
                        assert visible.count() == int(first.locator(".bar-count").inner_text())
                        if selected != "undated":
                            assert all(day.startswith(selected) for day in visible.locator("td:last-child").all_inner_texts())
                        page.reload()
                        expect(page.locator("#holder-month")).to_have_value(selected)
                        page.locator("#holder-query").fill("absent-example-987654321")
                        expect(page.locator("#holder-status")).to_contain_text("No matching entries")
                        page.locator("#clear-holders").click()
                        assert visible.count() == sum(r["licence_count"] for r in regulators if r["id"] == "tobique")
                        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                    for reg in regulators:
                        if reg["id"] not in ("ksa", "cga") or not reg["licence_count"]:
                            continue
                        page.goto(url + "regulators/" + reg["id"] + "/")
                        if reg["id"] == "cga":
                            checks = reg.get("certificate_checks", [])
                            panel = page.locator("#certificates")
                            expect(panel.locator("li")).to_have_count(len(checks))
                            for i, check in enumerate(checks):
                                item = panel.locator("li").nth(i)
                                expect(item).to_contain_text(check["licence_id"])
                                if check["state"] != "verified":
                                    expect(item).to_contain_text("Current certificate status unknown")
                                    if check["last_verified"]:
                                        expect(item).to_contain_text(check["last_verified"])
                        chart = page.locator("#licence-dates")
                        assert chart.locator("li").count() == reg["licence_count"]
                        summary = chart.locator("summary").first
                        summary.press("Enter")
                        group = chart.locator("details[open] ul")
                        assert group.is_visible() and group.locator("li a").first.get_attribute("href").startswith("../../records/")
                        page.goto(url + "regulators/" + reg["id"] + "/#" + group.get_attribute("id"))
                        expect(chart.locator("details[open] ul")).to_be_visible()
                        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                    for reg in regulators:
                        if not reg.get("lookup"):
                            continue
                        rid = reg["id"]
                        entry = next(r for op in operators for r in op["licences"] if r["regulator"] == rid)
                        page.goto(url+"regulators/"+rid+"/")
                        expect(page.locator("h1")).to_have_text(reg["lookup"])
                        page.fill("#operator-filter",entry["name"])
                        results = page.locator(".record-index li:visible")
                        assert results.count() and entry["name"] in results.first.inner_text()
                        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                        if reg.get("context_url"):
                            expect(page.get_by_role("link",name=reg["context_label"])).to_have_attribute("href",reg["context_url"])
                        results.first.locator("a").click()
                        expect(page.locator("main")).to_contain_text(entry["name"])
                    assert not errors, errors
                    page.close()
                for check in (check_watch, check_actions, check_directory, check_profile):
                    page = browser.new_page(viewport={"width": 1280, "height": 900})
                    errors = []
                    page.on("pageerror", lambda error: errors.append(str(error)))
                    check(page, url)
                    assert not errors, errors
                    page.close()
                    print(check.__name__, "passed")

                static = browser.new_context(java_script_enabled=False, viewport={"width": 390, "height": 844})
                page = static.new_page()
                page.goto(url)
                for rid in ("ksa", "cga"):
                    if not any(reg["id"] == rid and reg["licence_count"] for reg in regulators):
                        continue
                    page.locator(f'.source-picker [data-source="{rid}"]').click()
                    expect(page).to_have_url(url + "regulators/" + rid + "/")
                    group = page.locator("#licence-dates details").first
                    group.locator("summary").click()
                    expect(group.locator("li").first).to_be_visible()
                    fragment = group.locator("ul").get_attribute("id")
                    page.goto(url)
                    page.goto(url + "regulators/" + rid + "/#" + fragment)
                    expect(page.locator("#" + fragment)).to_be_visible()
                    page.goto(url)
                static.close()
                browser.close()
        finally:
            server.shutdown()
            server.server_close()
    print("Verified first use, exact entity, source links, deep link, filters, export and regulator comparison at desktop and phone widths.")


if __name__ == "__main__":
    main()
