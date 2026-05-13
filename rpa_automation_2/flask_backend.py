"""
Flask Backend — NSE Stock Insights API
Exposes two endpoints:
  GET /api/stock/<symbol>          → quote data (price, OHLC, 52-week range)
  GET /api/stock/<symbol>/history  → historical OHLC + volume (?days=30)

Uses Playwright (Edge) to acquire NSE session cookies, then calls
NSE internal APIs from within the browser context.
"""

import json
from datetime import datetime, timedelta

from flask import Flask, jsonify, request
from flask_cors import CORS
from playwright.sync_api import sync_playwright

app = Flask(__name__)
CORS(app)

NSE_HOME = "https://www.nseindia.com"


# ── Playwright helper ─────────────────────────────────────────────────────────

def _fetch_nse(url: str) -> dict:
    """Open Edge, load NSE homepage for cookies, then fetch the given API URL."""
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            channel="msedge",
            headless=True,
        )
        ctx = browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
            viewport={"width": 1280, "height": 800},
        )
        page = ctx.new_page()
        page.goto(NSE_HOME, wait_until="domcontentloaded", timeout=60_000)
        page.wait_for_timeout(3000)

        raw = page.evaluate(
            """async (url) => {
                const res = await fetch(url, {
                    headers: {
                        'Accept': 'application/json, text/plain, */*',
                        'Referer': 'https://www.nseindia.com/'
                    },
                    credentials: 'include'
                });
                if (!res.ok) throw new Error('HTTP ' + res.status);
                return await res.text();
            }""",
            url,
        )
        browser.close()
    return json.loads(raw)


# ── Routes ────────────────────────────────────────────────────────────────────

@app.route("/api/stock/<symbol>", methods=["GET"])
def get_quote(symbol: str):
    """Return live quote data for a single NSE equity symbol."""
    symbol = symbol.upper().strip()
    try:
        url  = f"https://www.nseindia.com/api/quote-equity?symbol={symbol}"
        data = _fetch_nse(url)

        price   = data.get("priceInfo", {})
        sec     = data.get("securityInfo", {})
        meta    = data.get("metadata", {})
        intraday = price.get("intraDayHighLow", {})
        week    = price.get("weekHighLow", {})

        result = {
            "symbol":         symbol,
            "company_name":   meta.get("companyName", symbol),
            "industry":       meta.get("industry", "-"),
            "series":         meta.get("series", "EQ"),
            "last_price":     price.get("lastPrice", 0),
            "change":         price.get("change", 0),
            "pchange":        price.get("pChange", 0),
            "open":           price.get("open", 0),
            "close":          price.get("close", 0),
            "previous_close": price.get("previousClose", 0),
            "day_high":       intraday.get("max", 0),
            "day_low":        intraday.get("min", 0),
            "week52_high":    week.get("max", 0),
            "week52_high_date": week.get("maxDate", "-"),
            "week52_low":     week.get("min", 0),
            "week52_low_date": week.get("minDate", "-"),
            "volume":         sec.get("tradedVolume", 0),
            "face_value":     sec.get("faceValue", "-"),
            "timestamp":      price.get("lastUpdateTime", "-"),
        }
        return jsonify({"status": "success", "data": result})

    except Exception as exc:
        return jsonify({"status": "error", "message": str(exc)}), 500


@app.route("/api/stock/<symbol>/history", methods=["GET"])
def get_history(symbol: str):
    """Return historical OHLCV data for the last N days (default 30)."""
    symbol = symbol.upper().strip()
    days   = int(request.args.get("days", 30))

    try:
        end_dt   = datetime.today()
        start_dt = end_dt - timedelta(days=days)
        from_str = start_dt.strftime("%d-%m-%Y")
        to_str   = end_dt.strftime("%d-%m-%Y")

        url = (
            f"https://www.nseindia.com/api/historical/cm/equity"
            f"?symbol={symbol}&series=[%22EQ%22]"
            f"&from={from_str}&to={to_str}&csv=false"
        )
        data = _fetch_nse(url)

        history = [
            {
                "date":   item.get("CH_TIMESTAMP", ""),
                "open":   item.get("CH_OPENING_PRICE", 0),
                "high":   item.get("CH_TRADE_HIGH_PRICE", 0),
                "low":    item.get("CH_TRADE_LOW_PRICE", 0),
                "close":  item.get("CH_CLOSING_PRICE", 0),
                "volume": item.get("CH_TOT_TRADED_QTY", 0),
            }
            for item in data.get("data", [])
        ]
        history.sort(key=lambda x: x["date"])
        return jsonify({"status": "success", "data": history})

    except Exception as exc:
        return jsonify({"status": "error", "message": str(exc)}), 500


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok", "time": datetime.now().isoformat()})


if __name__ == "__main__":
    print("Flask backend running on http://localhost:5000")
    app.run(debug=False, port=5000)
