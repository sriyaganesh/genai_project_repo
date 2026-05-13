# RPA Automation — Python Scripts

A collection of Python-based Robotic Process Automation (RPA) scripts using **PyAutoGUI**, **Playwright**, **Flask**, and **Streamlit** to automate desktop, web, and data tasks.

---

## Contents

| File | Description |
|------|-------------|
| `pyautogui_demo.py` | Interactive demo of PyAutoGUI operations |
| `whatsapp_welcome.py` | Sends WhatsApp welcome messages from an Excel contact list |
| `nse_stock_scraper.py` | Scrapes NSE Nifty 50 closing prices and emails the CSV report |
| `flask_backend.py` | Flask REST API — fetches single stock data via Playwright (Edge) |
| `streamlit_app.py` | Streamlit UI — live stock insights, candlestick chart, SMA overlays |
| `start_stock_app.bat` | One-click launcher for Flask + Streamlit together |
| `create_sample_contacts.py` | Utility to generate a sample `contacts.xlsx` for testing |
| `excel_contacts.xlsx` | Contact list (Name, Phone) used by the WhatsApp automation |

---

## Scripts

### 1. `pyautogui_demo.py` — PyAutoGUI Operations Demo

An interactive menu-driven script demonstrating core PyAutoGUI capabilities.

**Features covered:**

| # | Demo | What it shows |
|---|------|---------------|
| 1 | Screen Info | Screen resolution, current mouse position |
| 2 | Mouse Movement | `moveTo`, `moveRel`, easing tweens |
| 3 | Mouse Clicks | Left / right / double / triple click, drag |
| 4 | Mouse Scroll | Vertical and horizontal scroll |
| 5 | Keyboard Typing | Opens Notepad, types text, closes it |
| 6 | Hotkeys & Keys | `press`, `hotkey`, `keyDown` / `keyUp` |
| 7 | Screenshots | Full-screen, region crop, pixel colour check |
| 8 | Image Locating | `locateOnScreen` with confidence matching |
| 9 | Message Boxes | Alert, Confirm, Prompt dialogs |

**Run:**
```bash
python pyautogui_demo.py
```

> Move the mouse to the **top-left corner** at any time to abort (PyAutoGUI failsafe).

---

### 2. `whatsapp_welcome.py` — WhatsApp Welcome Message Automation

Reads a contact list from an Excel file and sends a personalised welcome message to each contact via **WhatsApp Web** using PyAutoGUI.

**How it works:**
1. Reads `excel_contacts.xlsx` (columns: `Name`, `Phone`)
2. Normalises phone numbers — auto-prepends `+91` for Indian numbers
3. Opens WhatsApp Web in the default browser for the first contact
4. Navigates to each subsequent contact in the **same browser tab** (no new tabs)
5. Waits for the chat to load and presses Enter to send the pre-filled message

**Excel format (`excel_contacts.xlsx`):**

| Name | Phone |
|------|-------|
| Srividhya | 9xxxxxxxxx |
| Ganesan | 9xxxxxxxxx |

**Configuration (top of file):**

```python
EXCEL_FILE           = "excel_contacts.xlsx"
DEFAULT_COUNTRY_CODE = "+91"
DEFAULT_MESSAGE      = "Hello {name}! Welcome! ..."
PAGE_LOAD_WAIT       = 12   # seconds to wait for WhatsApp Web to load
```

**Pre-requisite:** Log in to [WhatsApp Web](https://web.whatsapp.com) in your browser before running.

**Run:**
```bash
python whatsapp_welcome.py
```

---

### 3. `nse_stock_scraper.py` — NSE Nifty 50 Bulk Scraper

Scrapes live Nifty 50 closing prices from NSE using **Playwright** (Edge), saves to a dated CSV sorted A-Z, and emails the report via Gmail.

**How it works:**
1. Launches Edge via Playwright and opens the NSE homepage to acquire session cookies
2. Calls the NSE API (`/api/equity-stockIndices?index=NIFTY%2050`) from within the browser context
3. Extracts symbol, closing price, OHLC, change, volume for all 50 stocks
4. Sorts A-Z by name and saves to `nse_nifty50_<date>.csv`
5. Sends the CSV as an email attachment via Gmail SMTP

**Output CSV columns:**

| Column | Description |
|--------|-------------|
| Stock Name | NSE symbol (e.g. RELIANCE) |
| Closing Price | Last traded price |
| Prev Close | Previous day's closing price |
| Open | Today's opening price |
| Day High | Intraday high |
| Day Low | Intraday low |
| Change | Absolute change |
| % Change | Percentage change |
| Volume | Total traded volume |

**Configuration (top of file):**

```python
GMAIL_SENDER       = "your_email@gmail.com"
GMAIL_APP_PASSWORD = "xxxx xxxx xxxx xxxx"   # Gmail App Password
GMAIL_RECIPIENT    = "recipient@gmail.com"
```

**Gmail App Password setup (one-time):**
1. Enable 2-Step Verification on your Google account
2. Go to [Google App Passwords](https://myaccount.google.com/apppasswords)
3. Generate a password and paste it into `GMAIL_APP_PASSWORD`

**Run:**
```bash
python nse_stock_scraper.py
```

---

### 4. `flask_backend.py` + `streamlit_app.py` — NSE Single Stock Insights App

A full-stack web app to get deep insights on any single NSE stock.

**Architecture:**
```
Streamlit UI (port 8501)
      |  HTTP
      v
Flask API (port 5000)
      |  Playwright (Edge headless)
      v
NSE Website --> session cookies --> NSE API --> JSON
```

#### `flask_backend.py` — REST API

| Endpoint | Description |
|----------|-------------|
| `GET /api/stock/<symbol>` | Live quote — price, OHLC, 52-week high/low, volume, face value |
| `GET /api/stock/<symbol>/history?days=30` | Historical OHLCV for the last N days |
| `GET /health` | Health check |

Uses Playwright (Edge in headless mode) to acquire NSE session cookies, then calls NSE internal APIs from within the browser context — no API key required.

#### `streamlit_app.py` — Interactive UI

**Sidebar controls:**
- **Symbol selector** — choose from all 50 Nifty 50 stocks via dropdown, or select `-- Enter custom symbol --` to type any NSE symbol (e.g. ZOMATO, IRFC)
- **History period** — 7 / 14 / 30 / 60 / 90 / 180 days
- **Chart type** — Candlestick or Line
- **SMA overlays** — toggle SMA 20 and SMA 50 independently

**Dashboard sections:**
- Live price with change and % change (colour-coded green/red)
- Today's OHLC metrics
- 52-week high/low with % distance from current price
- Volume and face value
- Interactive candlestick / line chart with SMA overlays (Plotly)
- Volume bar chart
- Price summary statistics table
- Raw historical data table (expandable)

**Run (two terminals):**
```bash
# Terminal 1 — Flask backend
python flask_backend.py

# Terminal 2 — Streamlit frontend
streamlit run streamlit_app.py
```

**Or use the one-click launcher:**
```bash
start_stock_app.bat
```

Then open **http://localhost:8501** in your browser.

---

## Setup

### Prerequisites

- Python 3.9+
- Microsoft Edge (used by Playwright — no separate download needed)
- WhatsApp Web logged in (for WhatsApp automation)
- Gmail App Password (for email sending in `nse_stock_scraper.py`)

### Install all dependencies

```bash
pip install pyautogui pillow playwright pandas openpyxl opencv-python \
            flask flask-cors streamlit plotly requests
```

### Virtual environment (recommended)

```bash
python -m venv venv
venv\Scripts\activate        # Windows
pip install -r requirements.txt
```

---

## Requirements

```
pyautogui
pillow
playwright
pandas
openpyxl
opencv-python
flask
flask-cors
streamlit
plotly
requests
```

---

## Notes

- PyAutoGUI **failsafe** is enabled in all scripts — move mouse to the **top-left corner** to abort.
- NSE scraping uses the browser's cookie context — no API key or login needed.
- WhatsApp automation uses the deep-link format `https://web.whatsapp.com/send?phone=...&text=...` to pre-fill messages and navigates all contacts in a single browser tab.
- The Stock Insights app runs Flask and Streamlit as separate processes — both must be running simultaneously.
