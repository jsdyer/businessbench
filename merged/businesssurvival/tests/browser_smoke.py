"""Exercise the published interface at phone and desktop sizes."""

from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import os, threading
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def exercise(page, url):
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.add_init_script(
        "Object.defineProperty(navigator,'globalPrivacyControl',{get:()=>true})"
    )
    page.goto(url, wait_until="domcontentloaded", timeout=90000)
    page.locator("#work").wait_for(timeout=45000)
    assert page.title() and page.locator("link[rel=canonical]").count() == 1
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    assert "52.0%" in page.inner_text("#figures") and "4.8" in page.inner_text("#gap")
    page.select_option("#group", "1")
    assert "44.7%" in page.inner_text("#figures")
    page.click("#industries")
    assert "Construction" in page.inner_text("#figures")
    assert page.input_value("#years") == "7"
    page.get_by_text("5 yr", exact=True).click()
    before = page.inner_text("#figures")
    with page.expect_download() as save:
        page.click("#csv")
    assert save.value.suggested_filename == "survival.csv"
    page.click("#share")
    page.reload(wait_until="domcontentloaded", timeout=90000)
    page.locator("#work").wait_for()
    assert page.inner_text("#figures") == before
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    # Switch between two published comparison URLs without reloading the app.
    for group, age in (("2", "10"), ("0", "10"), ("1", "5")):
        page.evaluate("h => location.hash = h", f"edition=2025&group={group}&years={age}")
        page.wait_for_function(
            "([group,age]) => document.querySelector('#group').value === group && document.querySelector('#years').value === age",
            arg=[group, age],
        )
    page.evaluate("location.hash = 'sources'")
    assert page.input_value("#group") == "1"
    assert not errors, errors


if __name__ == "__main__":
    live = os.environ.get("LIVE_URL")
    server = ThreadingHTTPServer(
        ("127.0.0.1", 0),
        partial(SimpleHTTPRequestHandler, directory=str(ROOT / "dist")),
    )
    threading.Thread(target=server.serve_forever, daemon=True).start()
    with sync_playwright() as p:
        proxy = (
            {"server": os.environ["HTTPS_PROXY"]}
            if live and "HTTPS_PROXY" in os.environ
            else None
        )
        browser = p.chromium.launch(proxy=proxy, executable_path=os.getenv("CHROMIUM_PATH"))
        for width in (1280, 320):
            page = browser.new_page(
                viewport=dict(width=width, height=880),
                ignore_https_errors=bool(live and proxy),
            )
            exercise(page, live or f"http://127.0.0.1:{server.server_port}/")
            print("Passed", width, flush=True)
            page.close()
        browser.close()
    server.shutdown()
