# RPA Automation — Python Scripts

A collection of Python-based Robotic Process Automation (RPA) scripts using **PyAutoGUI** and **Playwright** to automate desktop and web tasks.

---

## Contents

| File | Description |
|------|-------------|
| `pyautogui_demo.py` | Interactive demo of PyAutoGUI operations |
| `whatsapp_welcome.py` | Sends WhatsApp welcome messages from an Excel contact list |
| `nse_stock_scraper.py` | Scrapes NSE Nifty 50 closing prices and emails the report |
| `create_sample_contacts.py` | Utility to generate a sample `contacts.xlsx` for testing |
| `excel_contacts.xlsx` | Contact list (Name, Phone) used by the WhatsApp automation |

---

## Scripts

### 1. `pyautogui_demo.py` — PyAutoGUI Operations Demo

An interactive menu-driven script that demonstrates the core PyAutoGUI capabilities.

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
| Ganesan | 9xxxxxxxxxx |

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

### 3. `nse_stock_scraper.py` — NSE Nifty 50 Market Data Scraper

Scrapes live Nifty 50 stock closing prices from the NSE website using **Playwright** (Microsoft Edge), saves them to a CSV file sorted alphabetically, and emails the report via Gmail.

**How it works:**
1. Launches Microsoft Edge via Playwright and opens the NSE homepage to acquire session cookies
2. Calls the NSE internal API (`/api/equity-stockIndices?index=NIFTY%2050`) from within the browser context
3. Parses the response — extracts symbol, closing price, OHLC, change, volume
4. Sorts stocks A–Z by name and saves to `nse_nifty50_<date>.csv`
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

## Setup

### Prerequisites

- Python 3.9+
- Microsoft Edge (installed — used by Playwright for web scraping)
- WhatsApp Web logged in (for WhatsApp automation)
- Gmail account with App Password (for email sending)

### Install dependencies

```bash
pip install pyautogui pillow playwright pandas openpyxl opencv-python
playwright install msedge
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
```

---

## Notes

- PyAutoGUI's **failsafe** is enabled in all scripts — move the mouse to the **top-left corner** to abort immediately.
- The NSE scraper uses the browser's cookie context to bypass NSE's API authentication — no API key needed.
- WhatsApp automation uses the deep-link format `https://web.whatsapp.com/send?phone=...&text=...` to pre-fill messages.
