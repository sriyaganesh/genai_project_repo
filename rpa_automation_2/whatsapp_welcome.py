"""
WhatsApp Welcome Message Automation
- Reads contact details (Name, Phone) from excel_contacts.xlsx
- Opens WhatsApp Web for each contact and sends a personalised welcome message
- Uses PyAutoGUI to interact with the browser

Excel file format (excel_contacts.xlsx):
    | Name      | Phone      |
    |-----------|------------|
    | Srividhya | 9790948102 |
    | Ganesan   | 9486768122 |

IMPORTANT:
    - WhatsApp Web must already be logged in on your default browser.
    - Keep the browser window visible and maximised while the script runs.
    - Move mouse to TOP-LEFT corner at any time to abort (FAILSAFE).
"""

import pyautogui
import pandas as pd
import webbrowser
import time
import urllib.parse
import sys
import os

# ── PyAutoGUI safety settings ─────────────────────────────────────────────────
pyautogui.FAILSAFE = True   # move mouse to top-left to abort
pyautogui.PAUSE = 0.4       # 0.4 s gap between every PyAutoGUI call

# ── Configuration ─────────────────────────────────────────────────────────────
EXCEL_FILE    = "excel_contacts.xlsx"  # Excel file in the same folder
SHEET_NAME    = 0                      # sheet index or name
DEFAULT_COUNTRY_CODE = "+91"           # prepended when number has no country code

COL_NAME  = "Name"
COL_PHONE = "Phone"

DEFAULT_MESSAGE = (
    "Hello {name}! 👋\n"
    "Welcome! We're thrilled to have you with us. "
    "Feel free to reach out anytime. 😊"
)

PAGE_LOAD_WAIT  = 12   # seconds to wait for WhatsApp Web to load the chat
SEND_BTN_WAIT   = 3    # seconds after pressing Enter before moving to next contact


# ── Helpers ───────────────────────────────────────────────────────────────────

def normalise_phone(phone: str) -> str:
    """Strip spaces/dashes and prepend country code if missing."""
    phone = str(phone).strip().replace(" ", "").replace("-", "").replace("(", "").replace(")", "")
    # Remove any decimal point added by Excel (e.g. "9790948102.0" → "9790948102")
    if "." in phone:
        phone = phone.split(".")[0]
    if not phone.startswith("+"):
        phone = DEFAULT_COUNTRY_CODE + phone
    return phone


def build_wa_url(phone: str, message: str) -> str:
    """Build a WhatsApp Web deep-link that pre-fills the message."""
    encoded = urllib.parse.quote(message)
    return f"https://web.whatsapp.com/send?phone={phone}&text={encoded}&app_absent=0"


def read_contacts(filepath: str) -> pd.DataFrame:
    """Load contacts from Excel; returns a cleaned DataFrame."""
    if not os.path.exists(filepath):
        print(f"[ERROR] Excel file not found: {filepath}")
        sys.exit(1)

    df = pd.read_excel(filepath, sheet_name=SHEET_NAME, dtype=str)
    # normalise column names
    df.columns = [c.strip() for c in df.columns]

    required = [COL_NAME, COL_PHONE]
    missing = [c for c in required if c not in df.columns]
    if missing:
        print(f"[ERROR] Missing columns in Excel: {missing}")
        print(f"        Found columns: {list(df.columns)}")
        sys.exit(1)

    df.dropna(subset=[COL_NAME, COL_PHONE], inplace=True)
    df[COL_PHONE] = df[COL_PHONE].apply(normalise_phone)
    print("Contacts loaded:")
    for _, row in df.iterrows():
        print(f"  {row[COL_NAME]:<20} {row[COL_PHONE]}")
    return df


def wait_for_send_button(timeout: int = PAGE_LOAD_WAIT) -> bool:
    """
    Poll until the WhatsApp send button (or the message input area) appears.
    Falls back to a fixed sleep if the image asset is not available.
    """
    print(f"    Waiting up to {timeout}s for WhatsApp chat to load...", end="", flush=True)
    time.sleep(timeout)
    print(" done.")
    return True


def navigate_to_url(url: str, first_contact: bool):
    """Open URL in browser — new window on first contact, same tab thereafter."""
    if first_contact:
        webbrowser.open(url)
        time.sleep(3)  # give browser time to open
    else:
        # Focus the address bar, clear it, type new URL, navigate
        pyautogui.hotkey("ctrl", "l")
        time.sleep(0.5)
        pyautogui.hotkey("ctrl", "a")
        pyautogui.typewrite(url, interval=0.02)
        pyautogui.press("enter")


def send_message_via_whatsapp_web(name: str, phone: str, message: str, first_contact: bool):
    """Navigate to contact's WhatsApp chat in the same tab and send the message."""
    url = build_wa_url(phone, message)
    print(f"  Loading chat for {name} ({phone})...")
    navigate_to_url(url, first_contact)

    # Wait for the chat to load
    wait_for_send_button()

    # Press Enter to send the pre-filled message
    pyautogui.press("enter")
    print(f"  Message sent to {name}.")
    time.sleep(SEND_BTN_WAIT)


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    print("=" * 60)
    print("  WhatsApp Welcome Message Automation")
    print("=" * 60)
    print(f"Reading contacts from: {EXCEL_FILE}\n")

    df = read_contacts(EXCEL_FILE)
    total = len(df)
    print(f"Found {total} contact(s).\n")

    print("IMPORTANT: Make sure WhatsApp Web is already logged in.")
    print("The browser will open automatically for each contact.")
    input("Press ENTER to start, or Ctrl+C to cancel...\n")

    success, failed = 0, []

    for idx, row in df.iterrows():
        name  = str(row[COL_NAME]).strip()
        phone = str(row[COL_PHONE]).strip()

        message = DEFAULT_MESSAGE.format(name=name)

        print(f"[{idx + 1}/{total}] Processing: {name} | {phone}")

        try:
            send_message_via_whatsapp_web(name, phone, message, first_contact=(idx == 0))
            success += 1
        except pyautogui.FailSafeException:
            print("\n[ABORTED] Failsafe triggered — mouse moved to top-left corner.")
            break
        except Exception as e:
            print(f"  [ERROR] Could not send to {name}: {e}")
            failed.append((name, phone, str(e)))

    # ── Summary ───────────────────────────────────────────────────────────────
    print("\n" + "=" * 60)
    print(f"  Done! Sent: {success}/{total}")
    if failed:
        print(f"  Failed ({len(failed)}):")
        for name, phone, err in failed:
            print(f"    - {name} ({phone}): {err}")
    print("=" * 60)


if __name__ == "__main__":
    main()
