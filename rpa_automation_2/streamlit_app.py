"""
Streamlit Frontend — NSE Single Stock Insights
Calls the Flask backend (flask_backend.py) running on localhost:5000.

Run both:
    python flask_backend.py          (terminal 1)
    streamlit run streamlit_app.py   (terminal 2)
"""

import requests
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
import streamlit as st
from datetime import datetime

FLASK_URL = "http://localhost:5000"

# ── Page config ───────────────────────────────────────────────────────────────

st.set_page_config(
    page_title="NSE Stock Insights",
    page_icon="📈",
    layout="wide",
)

st.title("📈 NSE Stock Insights")
st.caption("Live data from NSE India via Playwright + Flask")

# ── Sidebar controls ──────────────────────────────────────────────────────────

NIFTY50_SYMBOLS = [
    "-- Select a symbol --",
    "ADANIENT", "ADANIPORTS", "APOLLOHOSP", "ASIANPAINT", "AXISBANK",
    "BAJAJ-AUTO", "BAJAJFINSV", "BAJFINANCE", "BEL", "BHARTIARTL",
    "BPCL", "BRITANNIA", "CIPLA", "COALINDIA", "DRREDDY",
    "EICHERMOT", "GRASIM", "HCLTECH", "HDFCBANK", "HDFCLIFE",
    "HEROMOTOCO", "HINDALCO", "HINDUNILVR", "ICICIBANK", "INDUSINDBK",
    "INFY", "ITC", "JIOFIN", "JSWSTEEL", "KOTAKBANK",
    "LT", "M&M", "MARUTI", "NESTLEIND", "NTPC",
    "ONGC", "POWERGRID", "RELIANCE", "SBILIFE", "SBIN",
    "SHRIRAMFIN", "SUNPHARMA", "TATACONSUM", "TATAMOTORS", "TATASTEEL",
    "TCS", "TECHM", "TITAN", "TRENT", "ULTRACEMCO", "WIPRO",
    "-- Enter custom symbol --",
]

with st.sidebar:
    st.header("Settings")

    selected = st.selectbox("Select NSE Symbol", NIFTY50_SYMBOLS, index=0)

    if selected == "-- Enter custom symbol --":
        custom = st.text_input("Enter Symbol", placeholder="e.g. ZOMATO, IRFC, NYKAA").upper().strip()
        symbol = custom
    elif selected == "-- Select a symbol --":
        symbol = ""
    else:
        symbol = selected
        st.caption(f"Selected: **{symbol}**")

    days = st.selectbox(
        "History Period",
        options=[7, 14, 30, 60, 90, 180],
        index=2,
        format_func=lambda d: f"{d} days",
    )

    chart_type = st.radio("Chart Type", ["Candlestick", "Line"])
    show_sma20 = st.checkbox("Show SMA 20", value=True)
    show_sma50 = st.checkbox("Show SMA 50", value=True)

    fetch = st.button("Get Insights", type="primary", use_container_width=True)

    st.markdown("---")
    st.markdown(
        "**Popular Symbols**\n"
        "RELIANCE · TCS · INFY · HDFCBANK · ICICIBANK\n"
        "WIPRO · AXISBANK · BAJFINANCE · SBIN · LT"
    )

# ── Fetch & display ───────────────────────────────────────────────────────────

if fetch:
    if not symbol:
        st.warning("Please select a symbol from the dropdown or enter a custom symbol.")
        st.stop()

    # ── 1. Check Flask is alive ───────────────────────────────────────────────
    try:
        requests.get(f"{FLASK_URL}/health", timeout=3)
    except Exception:
        st.error(
            "Cannot reach Flask backend at http://localhost:5000.  \n"
            "Start it first:  `python flask_backend.py`"
        )
        st.stop()

    # ── 2. Fetch quote ────────────────────────────────────────────────────────
    with st.spinner(f"Fetching quote for {symbol} via Edge..."):
        try:
            q_resp = requests.get(f"{FLASK_URL}/api/stock/{symbol}", timeout=60)
        except Exception as e:
            st.error(f"Request failed: {e}")
            st.stop()

    if q_resp.status_code != 200 or q_resp.json().get("status") != "success":
        st.error(q_resp.json().get("message", "Failed to fetch quote data."))
        st.stop()

    q = q_resp.json()["data"]

    # ── 3. Fetch history ──────────────────────────────────────────────────────
    with st.spinner(f"Fetching {days}-day history..."):
        h_resp = requests.get(
            f"{FLASK_URL}/api/stock/{symbol}/history",
            params={"days": days},
            timeout=60,
        )

    hist_ok = h_resp.status_code == 200 and h_resp.json().get("status") == "success"
    df = pd.DataFrame(h_resp.json()["data"]) if hist_ok else pd.DataFrame()
    if not df.empty:
        df["date"]   = pd.to_datetime(df["date"])
        df["close"]  = pd.to_numeric(df["close"],  errors="coerce")
        df["open"]   = pd.to_numeric(df["open"],   errors="coerce")
        df["high"]   = pd.to_numeric(df["high"],   errors="coerce")
        df["low"]    = pd.to_numeric(df["low"],    errors="coerce")
        df["volume"] = pd.to_numeric(df["volume"], errors="coerce")
        if show_sma20 and len(df) >= 20:
            df["SMA20"] = df["close"].rolling(20).mean()
        if show_sma50 and len(df) >= 50:
            df["SMA50"] = df["close"].rolling(50).mean()

    # ── 4. Header ─────────────────────────────────────────────────────────────
    st.subheader(f"{q['company_name']}  ({q['symbol']})")
    st.caption(f"Industry: {q['industry']}  |  Series: {q['series']}  |  As of: {q['timestamp']}")

    change_sign = "+" if q["change"] >= 0 else ""
    color       = "green" if q["change"] >= 0 else "red"
    st.markdown(
        f"### ₹{q['last_price']:,.2f} "
        f"<span style='color:{color}'>{change_sign}{q['change']:.2f} "
        f"({change_sign}{q['pchange']:.2f}%)</span>",
        unsafe_allow_html=True,
    )

    # ── 5. Key metrics ────────────────────────────────────────────────────────
    st.markdown("#### Today")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Open",      f"₹{q['open']:,.2f}")
    c2.metric("Day High",  f"₹{q['day_high']:,.2f}")
    c3.metric("Day Low",   f"₹{q['day_low']:,.2f}")
    c4.metric("Prev Close",f"₹{q['previous_close']:,.2f}")

    st.markdown("#### 52-Week Range")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("52W High", f"₹{q['week52_high']:,.2f}", q["week52_high_date"])
    c2.metric("52W Low",  f"₹{q['week52_low']:,.2f}",  q["week52_low_date"])
    pct_from_high = ((q["last_price"] - q["week52_high"]) / q["week52_high"] * 100) if q["week52_high"] else 0
    pct_from_low  = ((q["last_price"] - q["week52_low"])  / q["week52_low"]  * 100) if q["week52_low"]  else 0
    c3.metric("From 52W High", f"{pct_from_high:+.2f}%")
    c4.metric("From 52W Low",  f"{pct_from_low:+.2f}%")

    c1, c2 = st.columns(2)
    c1.metric("Volume",     f"{int(q['volume']):,}" if q["volume"] else "-")
    c2.metric("Face Value", f"₹{q['face_value']}" if q["face_value"] else "-")

    # ── 6. Price chart ────────────────────────────────────────────────────────
    if not df.empty:
        st.markdown(f"#### Price Chart — Last {days} Days")
        fig = go.Figure()

        if chart_type == "Candlestick":
            fig.add_trace(go.Candlestick(
                x=df["date"], open=df["open"], high=df["high"],
                low=df["low"], close=df["close"],
                name=symbol,
                increasing_line_color="#26a69a",
                decreasing_line_color="#ef5350",
            ))
        else:
            fig.add_trace(go.Scatter(
                x=df["date"], y=df["close"],
                mode="lines", name="Close",
                line=dict(color="#2196F3", width=2),
            ))

        if "SMA20" in df.columns:
            fig.add_trace(go.Scatter(
                x=df["date"], y=df["SMA20"],
                mode="lines", name="SMA 20",
                line=dict(color="#FF9800", width=1.5, dash="dot"),
            ))
        if "SMA50" in df.columns:
            fig.add_trace(go.Scatter(
                x=df["date"], y=df["SMA50"],
                mode="lines", name="SMA 50",
                line=dict(color="#9C27B0", width=1.5, dash="dash"),
            ))

        fig.update_layout(
            height=460,
            xaxis_rangeslider_visible=False,
            yaxis_title="Price (INR)",
            xaxis_title="",
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
            margin=dict(l=0, r=0, t=10, b=0),
        )
        st.plotly_chart(fig, use_container_width=True)

        # ── 7. Volume chart ───────────────────────────────────────────────────
        st.markdown("#### Volume")
        fig2 = px.bar(
            df, x="date", y="volume",
            color_discrete_sequence=["#42A5F5"],
        )
        fig2.update_layout(
            height=220,
            yaxis_title="Volume",
            xaxis_title="",
            margin=dict(l=0, r=0, t=10, b=0),
        )
        st.plotly_chart(fig2, use_container_width=True)

        # ── 8. Summary stats ──────────────────────────────────────────────────
        st.markdown("#### Price Summary (selected period)")
        stats = df[["open", "high", "low", "close", "volume"]].describe().round(2)
        st.dataframe(stats, use_container_width=True)

        # ── 9. Raw data table ─────────────────────────────────────────────────
        with st.expander("Raw Historical Data"):
            display_df = df[["date", "open", "high", "low", "close", "volume"]].copy()
            display_df["date"] = display_df["date"].dt.strftime("%d %b %Y")
            st.dataframe(display_df.sort_values("date", ascending=False), use_container_width=True)
    else:
        st.info("Historical data not available for this symbol.")
