"""
Assignment 3 - Cricbuzz live score with Playwright (sync API).

The score on cricbuzz.com is not in the HTML the server first sends; it is
filled in by JavaScript. Playwright drives a real browser, waits for that
element to appear, then reads it.

Selector (found by inspecting the live page, not guessed):
    The score strip at the top of <main> is a carousel. Each match is a card:

    <div class="carousal-item ...">
      <a href="/live-cricket-scores/<id>/<slug>" title="Team A vs Team B, ...">
        <span>16th Match . League name</span>
        <div> <span>DCP</span> ... <span>141 (19.5)</span> </div>   <- team 1
        <div> <span>MIE</span> ... <span>86-4 (14)</span>  </div>   <- team 2
        <span class="text-cbLive ...">MI Emirates need 56 runs in 36 balls</span>
      </a>
    </div>

    CARD_SELECTOR picks those anchors. The status span has class
    "text-cbLive" only while a match is in progress, so a card containing it
    is preferred as "the latest score"; otherwise the first card with a score
    is used.

Usage:
    python assignment3_cricbuzz_score.py              # headed (watch it work)
    python assignment3_cricbuzz_score.py --headless   # headless
"""

import argparse
import re
import sys

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import sync_playwright

URL = "https://www.cricbuzz.com"
CARD_SELECTOR = 'div.carousal-item a[href*="/live-cricket-scores/"]'
LIVE_STATUS_SELECTOR = "span.text-cbLive"
# Matches a score such as "141 (19.5)" or "86-4 (14)".
SCORE_PATTERN = re.compile(r"\d+(?:-\d+)?\s*\(\d+(?:\.\d)?\)")
SCREENSHOT_PATH = "score.png"
WAIT_TIMEOUT_MS = 30_000


def get_latest_score(headless: bool) -> str:
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=headless)
        page = browser.new_page(viewport={"width": 1366, "height": 900})
        try:
            page.goto(URL, wait_until="domcontentloaded")

            if "Access Denied" in page.title():
                raise RuntimeError(
                    "Cricbuzz returned 'Access Denied' - the site's bot "
                    "protection blocked this browser."
                )

            # Wait for a match card that actually contains a score.
            # This waits on the element itself, not a fixed sleep.
            scored_cards = page.locator(CARD_SELECTOR).filter(has_text=SCORE_PATTERN)
            scored_cards.first.wait_for(state="visible", timeout=WAIT_TIMEOUT_MS)

            # Prefer a match that is live right now, if there is one.
            live_cards = scored_cards.filter(has=page.locator(LIVE_STATUS_SELECTOR))
            card = live_cards.first if live_cards.count() > 0 else scored_cards.first

            card.scroll_into_view_if_needed()
            title = card.get_attribute("title") or ""
            lines = [ln.strip() for ln in card.inner_text().splitlines() if ln.strip()]
            score_text = f"{title.strip()}\n" + "\n".join(lines)

            page.screenshot(path=SCREENSHOT_PATH)
            return score_text
        finally:
            browser.close()


def main() -> int:
    parser = argparse.ArgumentParser(description="Print the latest Cricbuzz score.")
    parser.add_argument("--headless", action="store_true", help="run without a visible browser")
    args = parser.parse_args()

    mode = "headless" if args.headless else "headed"
    print(f"Opening {URL} ({mode})...")
    try:
        score = get_latest_score(headless=args.headless)
    except PlaywrightTimeoutError:
        print(f"No score appeared within {WAIT_TIMEOUT_MS // 1000}s.", file=sys.stderr)
        return 1
    except RuntimeError as err:
        print(err, file=sys.stderr)
        return 1

    print("\nLatest score:\n" + "-" * 40)
    print(score)
    print("-" * 40)
    print(f"Screenshot saved to {SCREENSHOT_PATH}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
