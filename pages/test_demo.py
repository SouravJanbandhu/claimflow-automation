"""Playwright smoke test against a built directory or a deployed Pages URL."""

import argparse
import threading
from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


@contextmanager
def serve(target):
    if target.startswith("https://"):
        yield target
        return
    handler = partial(SimpleHTTPRequestHandler, directory=target)
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}/"
        finally:
            server.shutdown()
            thread.join()


def run(url, shot):
    with sync_playwright() as play:
        browser = play.chromium.launch(channel="chrome")
        page = browser.new_page(viewport={"width": 1440, "height": 1100})
        page.set_default_timeout(10000)
        errors = []
        writes = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on(
            "request",
            lambda req: writes.append(req.method) if req.method != "GET" else None,
        )
        page.goto(url)
        expect(page.locator(".claim")).to_have_count(6)
        if shot:
            page.screenshot(path=shot, full_page=True)
        page.click("#trace")
        expect(page.locator("#inspector")).to_contain_text("Qwen3")
        page.click("#dismiss")
        page.click("#tour")
        pill = page.locator("#detail .pill")
        expect(pill).to_have_text("Exception")
        for status in ("Waiting", "Ready", "Approved", "Settled"):
            page.click("#tour")
            page.click("#submit")
            expect(pill).to_have_text(status)
        page.click("#tour")
        expect(page.locator("#extra")).to_contain_text("Please supply")
        page.click("#ledger")
        expect(page.locator("#inspector")).to_contain_text("₹22,000")
        page.click("#dismiss")
        page.click('[data-view="queue"]')
        for status in ("Ready", "Exception"):
            page.click("#new")
            page.set_input_files(
                "input[type=file]",
                Path(__file__).resolve().parents[1] / "examples/repair.pdf",
            )
            page.click("#submit")
            try:
                expect(pill).to_have_text(status, timeout=15000)
            except AssertionError:
                print("Upload:", page.locator("#error").text_content(), errors)
                raise
        expect(page.locator("#detail")).to_contain_text("Invoice already on file")
        page.click('[data-view="metrics"]')
        expect(page.locator("#extra")).to_contain_text("5 / 8")
        phone = browser.new_page(
            viewport={"width": 375, "height": 812}, is_mobile=True, has_touch=True
        )
        phone.goto(url)
        expect(phone.locator(".claim")).to_have_count(6)
        phone.click("#tour")
        expect(phone.locator("#detail .pill")).to_have_text("Exception")
        assert phone.evaluate("document.body.scrollWidth<=innerWidth")
        if shot:
            phone.screenshot(
                path=str(Path(shot).with_name("phone.png")), full_page=True
            )
        page.on("dialog", lambda d: d.accept())
        page.click("#restart")
        expect(page.locator(".claim")).to_have_count(6)
        assert not errors, errors
        assert not writes, writes
        browser.close()
        print(
            "Desktop, mobile, guided review, payment, PDF, duplicate, isolation, reset and GET-only traffic passed"
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("target")
    parser.add_argument("--screenshot")
    args = parser.parse_args()
    with serve(args.target) as target:
        run(target, args.screenshot)
