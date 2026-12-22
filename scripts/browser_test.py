"""Exercise a disposable local deployment. Seeds cases and simulates payment."""

import argparse
import sys
import uuid
from pathlib import Path

import httpx
from playwright.sync_api import expect, sync_playwright

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from robot import run  # noqa: E402

parser = argparse.ArgumentParser()
parser.add_argument("--port", type=int, default=18765)
parser.add_argument("--channel", choices=["chrome", "msedge"])
parser.add_argument("--screens", action="store_true")
args = parser.parse_args()
url = f"http://127.0.0.1:{args.port}"
httpx.post(url + "/api/demo").raise_for_status()
with sync_playwright() as p:
    browser = p.chromium.launch(channel=args.channel)
    page = browser.new_page(viewport={"width": 1440, "height": 1000})
    errors = []
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.set_default_timeout(6000)
    page.goto(url)
    page.wait_for_selector(".claim")
    if args.screens:
        (root / "docs").mkdir(exist_ok=True)
        page.screenshot(path=root / "docs/workspace.png", full_page=True)
    for width in [390, 768, 1280]:
        page.set_viewport_size({"width": width, "height": 950})
        assert page.evaluate("document.body.scrollWidth<=innerWidth")
    page.locator("#new").click()
    invoice = uuid.uuid4().hex[:8].upper()
    page.locator("textarea").fill(
        "Policy: MC-2072\nLoss date: 2026-06-14\nInvoice: INV-"
        + invoice
        + "\nAmount: 14800\nIncident: theft"
    )
    page.locator("#submit").click()
    expect(page.locator("#detail .pill")).to_have_text("Exception")
    page.locator("[data-action=request]").click()
    page.locator("textarea").fill("Please supply a police report")
    page.locator("#submit").click()
    expect(page.locator("#detail .pill")).to_have_text("Waiting")
    page.locator("[data-action=revise]").click()
    page.locator("textarea").fill(
        page.locator("textarea").input_value() + "\nReport: FIR-1234"
    )
    page.locator("#submit").click()
    expect(page.locator("#detail .pill")).to_have_text("Ready")
    page.locator("[data-action=approve]").click()
    page.locator("textarea").fill("Evidence reviewed and accepted")
    page.locator("#submit").click()
    expect(page.locator("#detail .pill")).to_have_text("Approved")
    page.locator("[data-view=metrics]").click()
    expect(page.locator("#extra")).to_contain_text("Processing performance")
    page.locator("[data-view=outbox]").click()
    expect(page.locator("#extra")).to_contain_text("Please supply a police report")
    assert not errors, errors
    browser.close()
print("UI tests passed. Records posted by robot:", run(url, args.channel))
assert run(url, args.channel) == 0
assert any(
    r["invoice"] == "INV-" + invoice and r["amount"] == 13300
    for r in httpx.get(url + "/api/register").json()
)
print("RPA and replay passed")
