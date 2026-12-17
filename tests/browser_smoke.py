"""Exercise the real saved edition at its Pages path, including mobile and no JavaScript."""

from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import os
import json
from pathlib import Path
import tempfile
import threading

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def main():
    screenshots = ROOT / "browser-checks"
    screenshots.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        (root / "businessbench").symlink_to(ROOT / "dist", target_is_directory=True)
        (root / "assets").mkdir()
        (root / "assets/tool-metrics.js").touch()
        server = ThreadingHTTPServer(
            ("127.0.0.1", 0), partial(QuietHandler, directory=root)
        )
        threading.Thread(target=server.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{server.server_port}/businessbench/"
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(
                    executable_path=os.environ.get("CHROMIUM_PATH")
                )
                page = browser.new_page(viewport={"width": 1280, "height": 900})
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                # Model the production header script, which adds a larger notice
                # on the home page than on a selected industry page.
                page.add_init_script("""document.addEventListener('DOMContentLoaded', () => {
                    const heading = document.querySelector('.hero h1, .report-top h1');
                    if (!heading) return;
                    const notice = document.createElement('cc-notice');
                    notice.style.display = 'block';
                    notice.style.height = heading.closest('.hero') ? '110px' : '35px';
                    heading.nextElementSibling.after(notice);
                }, {once:true})""")
                page.goto(url)
                expect(page.locator(".report-links + cc-notice")).to_have_count(1)
                expect(page.get_by_role("heading", level=1)).to_have_text(
                    "How does your business compare?"
                )
                expect(page.locator("#cohort")).to_contain_text("businesses · Canada")
                page.screenshot(path=str(screenshots / "desktop.png"))
                page.set_viewport_size({"width": 390, "height": 844})
                assert page.locator("#industry-find").bounding_box()["y"] < 844
                assert page.locator(".kpi strong").first.bounding_box()["y"] < 824
                assert page.evaluate(
                    "document.documentElement.scrollWidth <= innerWidth"
                )
                page.screenshot(path=str(screenshots / "mobile.png"))
                expect(page.locator(".industry-name")).to_have_text("Photographic services")
                heading_y = page.locator(".industry-name").bounding_box()["y"]
                original_y = page.locator("#industry-find").bounding_box()["y"]
                page.locator("#industry-find").fill("full service restuants")
                expect(page.locator("#industry-matches a").first).to_contain_text("722511")
                page.locator("#industry-find").press("Enter")
                expect(page.locator("h1.industry-name")).to_have_text("Full-service restaurants")
                expect(page.locator("#industry-find")).to_be_visible()
                assert abs(page.locator(".industry-name").bounding_box()["y"] - heading_y) < 2
                assert abs(page.locator("#industry-find").bounding_box()["y"] - original_y) < 2
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                page.screenshot(path=str(screenshots / "selected-mobile.png"))
                page.locator("#industry-find").fill("photography")
                page.locator("#industry-matches a").filter(has_text="54192").first.click()
                expect(page.locator("h1.industry-name")).to_have_text("Photographic services")
                page.locator("#industry-find").fill("7225")
                expect(page.locator("#industry-matches a").first).to_have_attribute("href","../../records/7225/")
                page.locator("#industry-matches").get_by_role(
                    "link",
                    name="Full-service restaurants and limited-service eating places · 7225",
                    exact=True,
                ).click()
                assert page.url == url + "records/7225/"
                expect(page.locator("h1")).to_have_text("Full-service restaurants and limited-service eating places")
                expect(page.locator("#industry-summary h2").first).to_have_text("How many restaurants are there in Canada?")
                assert page.locator(".hero .lead").bounding_box()["y"] < 650
                expect(page.locator("#restaurant-count tfoot")).to_contain_text("Both types")
                expect(page.locator("#cohort")).to_contain_text("Canada")
                initial_mean = page.locator(".kpi strong").first.inner_text()
                page.locator("#region").select_option("35")
                expect(page.locator("#cohort")).to_contain_text("Ontario")
                expect(page.locator("#national-comparison")).to_be_visible()
                expect(page.locator("#selected-name")).to_have_text("Ontario")
                assert "?area=35#financial-profile" in page.locator("#region-link").get_attribute("href")
                assert page.url.endswith("records/7225/?area=35")
                page.reload()
                expect(page.locator("#region")).to_have_value("35")
                benchmark = page.locator("#cite-benchmark [data-citation-text]")
                national_count = page.locator("#cite-restaurants [data-citation-text]").text_content()
                assert "with employees" in national_count and "without employees" in national_count
                assert "Ontario" in benchmark.text_content() and "?area=35" in benchmark.text_content()
                assert "?area=" not in national_count
                private_requests = []
                page.on("request", lambda req: private_requests.append(req.url))
                page.locator("#revenue").fill("120000")
                expect(page.locator("#size-preview")).to_contain_text("net margin")
                expect(page.locator("#size-region")).to_have_text("Ontario")
                expect(page.locator("#size-groups [data-match]:visible")).to_have_count(1)
                page.locator("#expenses").fill("84000")
                page.get_by_role("button", name="Compare my margin").click()
                expect(page.locator("#answer")).to_contain_text("Your margin is 30.0%.")
                expect(page.locator("#margin-bars")).to_contain_text("Ontario benchmark")
                expect(page.locator("#margin-bars .margin-track")).to_have_count(3)
                expect(page.locator("#size-preview")).to_be_hidden()
                expect(page.locator("#size-result")).to_be_visible()
                expect(page.locator("#cost-breakdown")).to_be_hidden()
                page.locator("#cost-inputs summary").click()
                page.fill("#cost-sales","30000")
                page.fill("#rent-subtotal","12345.67")
                expect(page.locator("#cost-lines")).to_contain_text("You $25.00")
                expect(page.locator("#cost-lines")).to_contain_text("You $45.00")
                expect(page.locator("#cost-lines")).to_contain_text("You $10.29")
                expect(page.locator("#cost-lines")).to_contain_text("Subtotal only")
                page.fill("#cost-sales","36000")
                expect(page.locator("#cost-lines")).to_contain_text("You $40.00")
                expect(page.locator("#answer")).to_contain_text("Your margin is 30.0%.")
                assert "12345" not in benchmark.text_content() and "12,345" not in benchmark.text_content()
                assert "12345" not in page.url and not any("12345" in req for req in private_requests)
                assert page.locator("#compare input[name]").count()==0
                page.fill("#operating","54000")
                expect(page.locator("#cost-breakdown")).to_be_hidden()
                expect(page.locator("#answer")).to_contain_text("must equal")
                page.fill("#expenses","")
                expect(page.locator("#answer")).to_contain_text("Your margin is 25.0%.")
                page.locator("#region").select_option("00")
                expect(page.locator("#cost-scope")).to_contain_text("Canada")
                page.locator("#region").select_option("35")
                expect(page.locator("#cost-scope")).to_contain_text("Ontario")
                page.set_viewport_size({"width": 320, "height": 700})
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                page.screenshot(path=screenshots/"private-costs.png",full_page=True)
                page.set_viewport_size({"width": 1280, "height": 900})
                page.get_by_role("button",name="Clear my figures").click()
                expect(page.locator("#size-result")).to_be_hidden()
                expect(page.locator("#size-preview")).to_be_hidden()
                expect(page.locator("#size-groups [data-match]:visible")).to_have_count(0)
                expect(page.locator("#cost-lines")).to_be_empty()
                expect(page.locator("#rent-subtotal")).to_have_value("")
                page.fill("#revenue","120000")
                page.get_by_role("button",name="Compare my margin").click()
                expect(page.locator("#answer")).to_contain_text("Enter total expenses")
                page.fill("#expenses","84000")
                page.get_by_role("button",name="Compare my margin").click()
                page.locator("#expenses").fill("")
                expect(page.locator("#margin-bars")).to_be_hidden()
                expect(page.locator("#answer")).to_be_empty()
                page.locator("#revenue").fill("$120,000.00")
                page.locator("#expenses").fill("130000")
                expect(page.locator("#answer")).to_contain_text("Your margin is -8.3%.")
                expect(page.locator("#margin-bars .loss").first).to_be_visible()
                assert "130000" not in benchmark.text_content() and "130,000" not in benchmark.text_content()
                page.locator("#region").select_option("00")
                expect(page.locator(".kpi strong").first).to_have_text(initial_mean)
                expect(page.locator("#margin-bars")).to_contain_text("Canada benchmark")
                assert page.locator("#headline-margin").inner_text() == page.locator("#margin").inner_text()
                assert page.url == url + "records/7225/"
                assert "?area=" not in benchmark.text_content() and "Canada" in benchmark.text_content()
                assert national_count == page.locator("#cite-restaurants [data-citation-text]").text_content()
                assert not any(
                    "120000" in req or "84000" in req or "130000" in req
                    for req in private_requests
                )
                page.set_viewport_size({"width": 320, "height": 700})
                assert page.evaluate(
                    "document.documentElement.scrollWidth <= innerWidth"
                )
                if json.loads((ROOT / "data/current.json").read_text())["year"] == 2024:
                    expect(page.locator("#size-answer")).to_contain_text("1.2 percentage points above")
                    expect(page.locator("#size-groups [data-group-margin]").first).to_have_text("-9.6%")
                    page.locator("#size-result a").click()
                    assert page.url.endswith("/7225/#by-revenue")
                    page.locator("#by-revenue").screenshot(path=screenshots / "groups.png")
                    page.fill("#revenue", "258000")
                    expect(page.locator("#size-answer")).to_contain_text("rounded cutoff")
                    expect(page.locator("#annual-impact")).to_be_hidden()
                    expect(page.locator("#all-sizes-gap")).to_contain_text("all sizes")
                    expect(page.locator("#size-groups [data-match]:visible")).to_have_count(0)
                    expect(page.locator("#margin-bars .margin-track")).to_have_count(2)
                    page.fill("#revenue", "280000")
                    expect(page.locator("#annual-impact")).to_contain_text("$258,000–$542,000")
                    page.select_option("#region","59")
                    expect(page.locator("#annual-impact")).to_contain_text("$30,000–$306,000")
                    assert "280000" not in page.url
                    page.goto(url + "records/22/?area=63#by-revenue")
                    expect(page.locator("#size-empty")).to_be_visible()
                    expect(page.locator("#size-groups")).to_be_hidden()
                    page.click("#size-canada")
                    expect(page.locator("#size-region")).to_have_text("Canada")
                    expect(page.locator("#size-groups")).to_be_visible()
                page.goto(url + "records/#q=7225")
                expect(page.locator("#directory-filter")).to_have_value("7225")
                expect(page.locator("[data-search]:visible a").first).to_have_attribute("href", "./7225/")
                page.locator("#directory-filter").fill("restuants")
                expect(page.locator('[data-code="722511"]')).to_be_visible()
                expect(page.locator('[data-code="722512"]')).to_be_visible()
                page.locator("#directory-filter").fill("541920")
                page.reload()
                expect(page.locator("#directory-filter")).to_have_value("541920")
                expect(page.locator("[data-search]:visible").first).to_contain_text(
                    "Photographic services"
                )
                page.locator("#directory-filter").fill("nonexistentind")
                expect(page.locator("#directory-count")).to_contain_text("0 profiles")
                page.locator("#directory-filter").fill("")
                assert page.url == url + "records/"
                expect(page.locator("[data-search]:visible")).to_have_count(page.locator("[data-search]").count())
                page.goto(url + "records/#q=photographic+services")
                expect(page.locator("#directory-filter")).to_have_value("photographic services")
                expect(page.locator("[data-search]:visible").first).to_contain_text("Photographic services")
                static = browser.new_page(
                    java_script_enabled=False, viewport={"width": 390, "height": 844}
                )
                static.goto(url)
                expect(
                    static.get_by_role("link", name="Browse all industries")
                ).to_be_visible()
                expect(static.locator("#industry-find")).to_be_hidden()
                expect(static.locator("#revenue")).to_be_hidden()
                static.goto(url + "records/44111/")
                expect(static.locator("#industry-summary h2").first).to_contain_text("New car dealer revenue and profit")
                expect(static.locator("#industry-summary .lead")).to_contain_text("$30,000 to $5 million")
                financial = json.loads(static.locator("#profile-data").text_content())
                national = static.locator("#revenue-chart [data-flow-value]").last.inner_text()
                estimates = financial["areas"]["00"]
                if estimates["mean"][2] is not None and "E" in (estimates["q"][0], estimates["q"][2]):
                    expect(static.locator("#revenue-chart [data-flow-caution]").last).to_be_visible()
                page.goto(url + "records/44111/")
                page.get_by_text("Compare regional margins", exact=True).click()
                expect(page.locator("#regional-margins .region-list")).to_be_visible()
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                page.get_by_role("button", name="View costs for Ontario").click()
                expect(page.locator("#region")).to_have_value("35")
                assert "?area=35#financial-profile" in page.url
                expect(page.locator("[data-flow-region]")).to_have_text("Ontario")
                page.goto(url + "records/44111/?area=35#revenue-chart")
                expect(page.locator("[data-flow-region]")).to_have_text("Ontario")
                ontario = financial["flow"]["35"]["values"][-1]
                display = "Unavailable" if ontario is None else ("−" if ontario < 0 else "") + f"${abs(ontario):,.2f}"
                expect(page.locator("[data-flow-value]").last).to_have_text(display)
                expect(page.locator("[data-flow-baseline]").last).to_contain_text("Canada " + national)
                if estimates["mean"][2] is not None:
                    expect(page.locator(".flow-reference").last).to_be_visible()
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                page.locator("#region").select_option("00")
                expect(page.locator(".flow-reference").last).to_be_hidden()
                static.goto(url + "records/7225/")
                employee_count = json.loads((ROOT / "data/restaurant-locations.json").read_text())["counts"]["7225"][0]
                expect(static.locator(".location-chart")).to_contain_text(f"{employee_count:,} locations")
                expect(static.locator("#cohort")).to_contain_text("businesses · Canada")
                static.locator("#cite-restaurants summary").click()
                expect(static.locator("#cite-restaurants [data-citation-text]")).to_be_visible()
                static.get_by_text("Published regions for", exact=False).click()
                expect(static.get_by_text("Ontario", exact=True).last).to_be_visible()
                expect(
                    static.get_by_role("link", name="Download benchmark figures (CSV)")
                ).to_have_attribute("href", "../../data/benchmarks.csv")
                static.get_by_role("link", name="Incorporation fees", exact=True).click()
                expect(static.locator("h1")).to_contain_text("incorporate")
                expect(static.get_by_text("$260.52", exact=True)).to_be_visible()
                page.goto(url + "fees.html")
                page.locator("#registry").select_option(label="Ontario")
                page.locator("#kind").select_option("word")
                expect(page.locator("#fee-answer")).to_contain_text("supplier")
                page.locator("#quote").fill("24.95")
                expect(page.locator("#fee-answer")).to_contain_text("$324.95")
                page.locator("#registry").select_option(label="British Columbia")
                expect(page.locator("#quote")).to_be_hidden()
                expect(page.locator("#fee-answer")).to_contain_text("$380.00")
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                static.goto(url + "rent-and-profit/")
                expect(static.locator(".rent-table tbody tr").first).to_be_visible()
                page.set_viewport_size({"width": 320, "height": 820})
                page.goto(url + "records/722511/?area=35")
                page.locator("#rent-link").click()
                expect(page.locator("#rent-area")).to_have_value("35")
                page.select_option("#rent-area", "00")
                page.click('[data-rate="0"]')
                expect(page.locator("#rent-percent")).to_have_text("0%")
                page.click('[data-rate="30"]')
                page.screenshot(path=str(screenshots / "rent-mobile.png"), full_page=True)
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                page.fill("#rent-find", "unlikely-no-such-code")
                expect(page.locator(".rent-result")).to_be_hidden()
                page.fill("#rent-find", "71392")
                expect(page.locator("#rent-industry")).to_have_value("71392")
                page.click('[data-rate="-20"]')
                page.goto(page.locator("#rent-share").evaluate("a=>a.href"))
                expect(page.locator("#rent-rate")).to_have_value("-20")
                expect(page.locator("#rent-industry")).to_have_value("71392")
                page.set_viewport_size({"width": 1200, "height": 940})
                page.click('[data-example="722511"]')
                page.click('[data-rate="30"]')
                page.locator("#rent-lab").screenshot(path=str(screenshots / "rent.png"))
                # A private scenario works on the home page, profiles and
                # the standalone calculator. No financial inputs travel.
                page.goto(url)
                page.set_viewport_size({"width": 1280, "height": 900})
                page.click('a[href="#lease"]')
                expect(page.locator('#history-industry')).to_contain_text('Photographic services')
                expect(page.locator('#history-chart')).to_contain_text('2018')
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                page.locator('#lease').screenshot(path=str(screenshots/'lease-desktop.png'))
                page.set_viewport_size({"width": 320, "height": 820})
                page.goto(url+'records/7225/?area=59&edition=33101176&a=5915001&b=5915002#lease')
                expect(page.locator('#history-return a')).to_have_attribute('href',
                    'https://coolcode.ca/mainstreetcensus/?edition=33101176&industry=7225&a=5915001&b=5915002#result')
                expect(page.locator('#history-industry')).to_contain_text('British Columbia')
                page.select_option('#region','35')
                expect(page.locator('#history-return a')).to_have_count(0)
                expect(page.locator('#history-industry')).to_contain_text('Ontario')
                # A local count link can point at an unpublished financial area.
                # Keep the two communities while labelling the national fallback.
                page.goto(url+'records/5415/?area=11&edition=33101176&a=1102075&b=1103025#lease')
                expect(page.locator('#history-scope')).to_contain_text('Prince Edward Island')
                expect(page.locator('#history-industry')).to_contain_text('Canada')
                expect(page.locator('#history-return a')).to_have_attribute('href',
                    'https://coolcode.ca/mainstreetcensus/?edition=33101176&industry=5415&a=1102075&b=1103025#result')
                page.select_option('#region','59')
                expect(page.locator('#history-scope')).to_be_hidden()
                expect(page.locator('#history-return a')).to_have_count(0)
                page.goto(url+'rent-and-profit/?code=nonexistent&area=11')
                expect(page.locator('#rent-matches')).to_contain_text('industry is unavailable')
                expect(page.locator('.rent-result')).to_be_hidden()
                expect(page.locator('#rent-history')).to_be_hidden()
                page.fill('#rent-find','5415')
                expect(page.locator('#rent-scope')).to_contain_text('Prince Edward Island')
                expect(page.locator('#history-scope')).to_contain_text('Showing Canada')
                page.fill('#rent-find','nothing-here')
                page.fill('#rent-find','7225')
                expect(page.locator('#rent-area')).to_have_value('11')
                expect(page.locator('#rent-scope')).to_be_hidden()
                page.select_option('#rent-area','59')
                page.fill('#rent-find','5415')
                page.fill('#history-sales','200000')
                page.fill('#history-rent','36000.01')
                page.select_option('#history-period','month')
                expect(page.locator('#history-result')).to_contain_text('$36,000.01 in annual rent')
                page.select_option('#history-period','year')
                expect(page.locator('#history-rent')).to_have_value('36000.01')
                page.select_option('#history-period','month')
                page.fill('#history-rent','3000')
                page.fill('#history-goal','45000')
                expect(page.locator('#history-result')).to_contain_text('6 of 7 matched years')
                expect(page.locator('#history-result')).to_contain_text('$2,956/month')
                page.click('#history-year-2019 button')
                expect(page.locator('#history-rent')).to_have_value('35472')
                expect(page.locator('#history-result')).to_contain_text('7 of 7 matched years')
                page.fill('#history-goal','0')
                page.click('#history-year-2019 button')
                expect(page.locator('#history-rent')).to_have_value('80472')
                expect(page.locator('#history-result')).to_contain_text('7 of 7 matched years')
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                page.goto(url+'records/722511/#lease')
                expect(page.locator('#history-result')).to_contain_text('4 of 7 matched years')
                expect(page.locator('#history-result')).to_contain_text('$6,561/month')
                expect(page.locator('#history-chart')).to_contain_text('$7,831 profit')
                page.fill('#revenue','750,000')
                page.locator('#cost-inputs summary').click()
                page.fill('#rent-subtotal','80,123')
                page.click('#use-figures')
                expect(page.locator('#history-result')).to_contain_text('$80,123 in annual rent')
                page.select_option('#history-period','month')
                expect(page.locator('#history-rent')).to_have_value('6676.92')
                page.fill('#history-rent','6000.50')
                page.fill('#history-goal','10000')
                expect(page.locator('#history-result')).to_contain_text('$72,006 in annual rent')
                expect(page.locator('#history-result')).to_contain_text('5 of 7 matched years')
                expect(page.locator('#history-result')).to_contain_text('$5,727/month')
                assert page.locator('#history-share').get_attribute('href') == '?area=00#lease'
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                page.locator('#lease').screenshot(path=str(screenshots/'lease-mobile.png'))
                page.get_by_role('button',name='Show the revenue group and source for 2018').click()
                expect(page.locator('#history-year-2018')).to_be_focused()
                page.locator('#history-slider').press('ArrowRight')
                expect(page.locator('#history-period')).to_have_value('month')
                page.fill('#history-sales','bad')
                expect(page.locator('#history-slider')).to_be_disabled()
                expect(page.locator('#history-chart')).to_be_empty()
                expect(page.locator('#history-cards')).to_be_empty()
                page.click('.clear-figures')
                expect(page.locator('#history-rent')).to_have_value('85000')
                expect(page.locator('#history-goal')).to_have_value('0')
                expect(page.locator('#history-period')).to_have_value('year')
                assert not any(x in q for x in ['6000.50','80123','80,123'] for q in private_requests)
                page.goto(url + 'records/513/#compare')
                page.fill('#revenue','50000')
                page.fill('#expenses','46000')
                page.click('#compare button[type="submit"]')
                expect(page.locator('#answer')).to_contain_text('mean revenue falls outside')
                expect(page.locator('#annual-impact')).to_be_hidden()
                page.goto(url + "records/722511/?area=59")
                page.locator("#past-rent").click()
                expect(page.locator("#history-industry")).to_contain_text("British Columbia")
                expect(page.locator('#history-cards a[href*="33100495"]')).to_have_attribute(
                    "href","https://coolcode.ca/mainstreetcensus/?edition=33100495&industry=7225&a=5915004&b=5915022#result")
                assert 'businesssurvival/#edition=2002+entrants' in page.locator('#history-related a').get_attribute('href')
                page.select_option('#rent-area','00')
                card=page.locator('#history-cards article').filter(has=page.get_by_role("heading",name="2024",exact=True))
                expect(card).to_contain_text("$4,627 loss")
                page.locator("#rent-history").screenshot(path=str(screenshots/"historical-rent.png"))
                page.set_viewport_size({"width":320,"height":820})
                card.locator('button').click()
                expect(card).to_contain_text('Near break-even')
                expect(page.locator('#history-rent')).to_have_value('80372')
                page.fill('#history-sales','587500')
                expect(card).to_contain_text('Too close')
                page.fill('#history-sales','758963')
                page.locator('#history-slider').press('ArrowRight')
                expect(page.locator('#history-rent')).to_have_value('80373')
                assert not any(x in page.content().split('id="history-share"')[1].split('>')[0] for x in ('758963','80373'))
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                page.click('#history-reset')
                expect(page.locator('#history-rent')).to_have_value('85000')
                for width in (320,1280):
                    page.set_viewport_size({"width":width,"height":900})
                    page.goto(url+"records/722511/?area=35")
                    page.locator("#compare-industries").click()
                    expect(page.locator("#both-region")).to_have_value("35")
                    expect(page.locator("#right-name")).to_contain_text("722512")
                    page.locator("#both-region").select_option("00")
                    expect(page.locator("#duo-result")).to_contain_text("$2.41")
                    expect(page.locator("#duo-result")).to_contain_text("58.2%")
                    page.locator("#right-search").fill("54192")
                    page.locator("#right-search").press("Enter")
                    expect(page.locator("#right-name")).to_contain_text("Photographic")
                    page.reload()
                    expect(page.locator("#right-name")).to_contain_text("54192")
                    page.locator("#both-region").select_option("62")
                    expect(page.locator("#duo-result")).to_contain_text("No published group")
                    page.get_by_role("button",name="Compare across Canada").click()
                    expect(page.locator("#both-region")).to_have_value("00")
                    page.go_back()
                    expect(page.locator("#both-region")).to_have_value("62")
                    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
                for width in (320, 1280):
                    page.set_viewport_size({"width":width,"height":900})
                    page.goto(url+"?area=59")
                    page.fill("#industry-find", "722511")
                    page.wait_for_selector("#industry-matches a")
                    page.press("#industry-find","ArrowDown")
                    page.keyboard.press("Escape")
                    expect(page.locator("#industry-find")).to_be_focused()
                    page.fill("#industry-find", "722511")
                    expect(page.locator("#industry-matches a").first).to_contain_text("British Columbia")
                    page.press("#industry-find","Enter")
                    expect(page.locator("#region")).to_have_value("59")
                    expect(page.locator("#place-link")).to_have_attribute("href",
                        "https://coolcode.ca/mainstreetcensus/?edition=33101176&industry=7225&a=5915004&b=5915022#result")
                    expect(page.locator("#local-counts")).to_contain_text("Broader industry")
                    page.click("#try-example")
                    expect(page.locator("#annual-impact")).to_contain_text("$36,000.00")
                    expect(page.locator("#annual-impact")).to_contain_text("British Columbia")
                    if json.loads((ROOT/"data/current.json").read_text())["year"] == 2024:
                        expect(page.locator("#answer")).to_contain_text("38.4 percentage points above your revenue group")
                        expect(page.locator("#answer")).not_to_contain_text("27.0 percentage points")
                        expect(page.locator("#all-sizes-gap")).to_contain_text("27.0 percentage points above the benchmark for all sizes")
                        expect(page.locator("#compare")).to_contain_text("30.0%")
                        assert page.locator("#compare").inner_text().count("38.4 percentage points") == 1
                        assert page.evaluate("""document.querySelector('#answer').compareDocumentPosition(
                            document.querySelector('#annual-impact')) & Node.DOCUMENT_POSITION_FOLLOWING &&
                            document.querySelector('#annual-impact').compareDocumentPosition(
                            document.querySelector('#all-sizes-gap')) & Node.DOCUMENT_POSITION_FOLLOWING""")
                        expect(page.locator("#annual-impact")).to_contain_text("+$46,057.41")
                        expect(page.locator("#annual-impact")).to_contain_text("$30,000–$327,000")
                    page.fill("#revenue","132921")
                    expect(page.locator("#demo-label")).to_contain_text("Expenses still")
                    page.fill("#expenses","100000")
                    expect(page.locator("#demo-label")).to_be_hidden()
                    expect(page.locator("#try-example")).to_be_hidden()
                    assert "132921" not in page.url and not any("132921" in r for r in private_requests)
                    assert not page.locator('a[href*="132921"]').count()
                    page.select_option("#region","35")
                    expect(page.locator("#place-link")).to_contain_text("Toronto and Ottawa")
                    expect(page.locator("#annual-impact")).to_contain_text("Ontario")
                    page.fill("#expenses","")
                    expect(page.locator("#annual-impact")).to_be_empty()
                    expect(page.locator("#all-sizes-gap")).to_have_count(0)
                    expect(page.locator("#size-answer")).to_have_count(0)
                    expect(page.locator("#annual-impact")).to_be_hidden()
                    page.get_by_role("button",name="Clear my figures").click()
                    expect(page.locator("#try-example")).to_be_visible()
                    page.goto(url+"records/7225/?area=missing")
                    expect(page.locator("#area-fallback")).to_contain_text("Showing Canada")
                    expect(page.locator("#region")).to_have_value("00")
                    page.goto(url+"compare/?left=7225&right=722511&area=59")
                    expect(page.locator(".overlapping")).to_contain_text("NAICS 7225 includes 722511")
                    page.locator(".pair-examples a").nth(1).click()
                    expect(page.locator("#both-region")).to_have_value("59")
                    expect(page.locator(".overlapping")).to_have_count(0)
                    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
                static.goto(url+"compare/")
                expect(static.locator("#duo-result")).to_contain_text("National example")
                assert not errors, errors
                browser.close()
        finally:
            server.shutdown()
    print(
        "Browser checks passed for first view, search, region, private comparison, mobile and script-free access."
    )


if __name__ == "__main__":
    main()
