"""
NSE Market Data Scraper — Playwright
Steps:
  1. Open NSE website (sets cookies)
  2. Fetch Nifty 50 stock closing prices via NSE API
  3. Sort by stock name (A-Z) and write to CSV
  4. Send the CSV file to Gmail

Requirements:
    pip install playwright pandas openpyxl
    playwright install msedge        (or just use system-installed Edge — no download needed)

Gmail setup (one-time):
    - Enable 2-Step Verification on your Google account
    - Go to https://myaccount.google.com/apppasswords
    - Create an App Password and paste it in GMAIL_APP_PASSWORD below
"""

import asyncio
import json
import os
import smtplib
from datetime import datetime
from email import encoders
from email.mime.base import MIMEBase
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

import pandas as pd
from playwright.async_api import async_playwright

# ── Configuration ─────────────────────────────────────────────────────────────
GMAIL_SENDER       = "srividhyaganesan1988@gmail.com"
GMAIL_APP_PASSWORD = "your_gmail_app_password_here"
GMAIL_RECIPIENT    = "srividhyaganesan1988@gmail.com"

TODAY          = datetime.today().strftime("%Y-%m-%d")
OUTPUT_CSV     = f"nse_nifty50_{TODAY}.csv"

NSE_HOME       = "https://www.nseindia.com"
NSE_API_NIFTY  = "https://www.nseindia.com/api/equity-stockIndices?index=NIFTY%2050"


# ── Step 1 & 2 : Fetch data via Playwright ────────────────────────────────────

async def fetch_nse_data() -> dict:
    """
    Launch Chromium, visit NSE homepage to acquire session cookies,
    then call the Nifty 50 API endpoint from within the page context.
    """
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(channel="msedge", headless=False)  # uses system Edge
        ctx = await browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
            viewport={"width": 1280, "height": 800},
        )
        page = await ctx.new_page()

        print("  [1/4] Opening NSE homepage to acquire session cookies...")
        await page.goto(NSE_HOME, wait_until="domcontentloaded", timeout=60_000)
        await page.wait_for_timeout(4000)   # let JS set cookies

        print("  [2/4] Fetching Nifty 50 stock data from NSE API...")
        raw = await page.evaluate(
            """async (url) => {
                const res = await fetch(url, {
                    method: 'GET',
                    headers: {
                        'Accept': 'application/json, text/plain, */*',
                        'Referer': 'https://www.nseindia.com/'
                    },
                    credentials: 'include'
                });
                if (!res.ok) throw new Error('HTTP ' + res.status);
                return await res.text();
            }""",
            NSE_API_NIFTY,
        )

        await browser.close()
        return json.loads(raw)


# ── Step 3 : Parse, sort, save ────────────────────────────────────────────────

def parse_and_sort(data: dict) -> pd.DataFrame:
    """Extract relevant fields, filter index row, sort A-Z by symbol."""
    rows = []
    for item in data.get("data", []):
        symbol = item.get("symbol", "").strip()
        if symbol in ("", "NIFTY 50"):          # skip the index-level row
            continue
        rows.append({
            "Stock Name"    : symbol,
            "Closing Price" : item.get("lastPrice",     "-"),
            "Prev Close"    : item.get("previousClose", "-"),
            "Open"          : item.get("open",          "-"),
            "Day High"      : item.get("dayHigh",       "-"),
            "Day Low"       : item.get("dayLow",        "-"),
            "Change"        : item.get("change",        "-"),
            "% Change"      : item.get("pChange",       "-"),
            "Volume"        : item.get("totalTradedVolume", "-"),
        })

    rows.sort(key=lambda r: r["Stock Name"])
    return pd.DataFrame(rows)


def save_csv(df: pd.DataFrame, filepath: str):
    df.to_csv(filepath, index=False)
    print(f"  [3/4] Saved {len(df)} stocks -> {filepath}")


# ── Step 4 : Send via Gmail ───────────────────────────────────────────────────

def send_gmail(filepath: str):
    subject = f"NSE Nifty 50 Closing Prices — {datetime.today().strftime('%d %b %Y')}"
    body = (
        f"Hi,\n\n"
        f"Please find attached the NSE Nifty 50 closing prices for "
        f"{datetime.today().strftime('%d %b %Y')}.\n\n"
        f"The file includes:\n"
        f"  - Stock Name (sorted A to Z)\n"
        f"  - Closing Price & Previous Close\n"
        f"  - Open / Day High / Day Low\n"
        f"  - Change, % Change, Volume\n\n"
        f"Regards,\nNSE Data Bot"
    )

    msg = MIMEMultipart()
    msg["From"]    = GMAIL_SENDER
    msg["To"]      = GMAIL_RECIPIENT
    msg["Subject"] = subject
    msg.attach(MIMEText(body, "plain"))

    # Attach CSV
    with open(filepath, "rb") as fh:
        part = MIMEBase("application", "octet-stream")
        part.set_payload(fh.read())
    encoders.encode_base64(part)
    part.add_header(
        "Content-Disposition",
        f'attachment; filename="{os.path.basename(filepath)}"',
    )
    msg.attach(part)

    print(f"  [4/4] Sending email to {GMAIL_RECIPIENT}...")
    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
        server.login(GMAIL_SENDER, GMAIL_APP_PASSWORD)
        server.sendmail(GMAIL_SENDER, GMAIL_RECIPIENT, msg.as_string())
    print("        Email sent successfully!")


# ── Main ──────────────────────────────────────────────────────────────────────

async def main():
    print("=" * 60)
    print("  NSE Nifty 50 — Market Data Scraper")
    print(f"  Date : {datetime.today().strftime('%d %b %Y %H:%M')}")
    print("=" * 60)

    # 1 & 2 — scrape
    data = await fetch_nse_data()

    # 3 — process & save
    df = parse_and_sort(data)
    if df.empty:
        print("[ERROR] No stock data received. NSE may have blocked the request.")
        return

    save_csv(df, OUTPUT_CSV)

    # Print preview
    print("\n  Preview (first 10 rows):")
    print(df[["Stock Name", "Closing Price", "% Change"]].head(10).to_string(index=False))
    print(f"\n  Total stocks : {len(df)}")

    # 4 — email
    if GMAIL_APP_PASSWORD == "your_gmail_app_password_here":
        print("\n  [SKIP] Gmail not configured — update GMAIL_APP_PASSWORD to send email.")
    else:
        send_gmail(OUTPUT_CSV)

    print("\n" + "=" * 60)
    print("  Done!")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
