"""Attended browser RPA • copies approved cases into the demo finance UI."""

import argparse

import httpx
from playwright.sync_api import sync_playwright


def run(base, channel=None):
    with sync_playwright() as play:
        browser = play.chromium.launch(channel=channel)
        page = browser.new_page()
        page.set_default_timeout(8000)
        cases = httpx.get(base + "/api/cases").raise_for_status().json()["cases"]
        count = 0
        for case in cases:
            if case["status"] != "Approved":
                continue
            page.goto(base + "/static/register.html")
            page.get_by_label("Case number").fill(str(case["id"]))
            page.get_by_label("Net amount").fill(str(case["net"]))
            page.get_by_role("button", name="Record payment").click()
            page.get_by_text("Recorded PAY-%05d" % case["id"]).wait_for()
            count += 1
        browser.close()
        return count


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--channel", choices=["chrome", "msedge"])
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    print("Demo payments recorded:", run(f"http://127.0.0.1:{args.port}", args.channel))
