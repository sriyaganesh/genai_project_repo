"""
daily_report_bot.py
===================

A PyAutoGUI bot that prepares a daily status report the way a person would:

  1. Opens Microsoft Edge (via the Windows Run dialog) and loads a public weather page.
  2. Selects the page text and copies it to the clipboard (Ctrl+A, Ctrl+C).
  3. Opens Microsoft Excel (new blank workbook, or today's report if it already exists).
  4. Adds a row:  <date & time generated at run time> | <fetched data> | <comment>
  5. Saves the workbook as  daily_report_YYYY-MM-DD.xlsx
  6. Takes a screenshot of the final sheet and saves it as a PNG.

Platform : Windows + Microsoft Edge + Microsoft Excel
Install  : pip install pyautogui pyperclip pygetwindow pillow
Run      : python daily_report_bot.py               (default city: London)
           python daily_report_bot.py --city Chennai --keep-open

Safety   : PyAutoGUI FAILSAFE is ON - slam the mouse into any screen corner to abort.
           Do not touch the mouse/keyboard while the bot is running.

Timing / focus strategy
-----------------------
* No blind "sleep and hope": every step that depends on an app waits for a
  *condition* (a window title appears, the clipboard changes, a file exists)
  with a timeout, polling in short intervals.
* Before sending keys, the bot (re)activates the target window and verifies it
  is really in the foreground; otherwise it retries.
* The weather site used (wttr.in with a format string) returns one plain line
  of text, so "select all + copy" yields exactly the value we want. Copying is
  retried until the clipboard holds a valid temperature (handles slow loads).
* Data is entered into Excel by pasting a tab-separated row, which avoids
  Excel's AutoComplete changing typed text and handles non-ASCII chars (°).
"""

from __future__ import annotations

import argparse
import logging
import re
import sys
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

import pyautogui
import pygetwindow as gw
import pyperclip

# --------------------------------------------------------------------------- #
# Configuration
# --------------------------------------------------------------------------- #
BASE_DIR = Path(__file__).resolve().parent
REPORT_DIR = BASE_DIR / "reports"
SCREENSHOT_DIR = BASE_DIR / "screenshots"

pyautogui.FAILSAFE = True   # move mouse to a corner to abort
pyautogui.PAUSE = 0.25      # small pause after every PyAutoGUI call

APP_TIMEOUT = 30            # seconds to wait for an app window
PAGE_TIMEOUT = 30           # seconds to wait for the web page data
SAVE_TIMEOUT = 20           # seconds to wait for the file to appear on disk

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("daily_report_bot")


class BotError(RuntimeError):
    """Raised when a step cannot be completed within its timeout."""


# --------------------------------------------------------------------------- #
# Generic helpers: waiting, window focus, clipboard
# --------------------------------------------------------------------------- #
def wait_until(condition, timeout: float, interval: float = 0.5, what: str = "condition"):
    """Poll `condition()` until it returns a truthy value or the timeout expires."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        result = condition()
        if result:
            return result
        time.sleep(interval)
    raise BotError(f"Timed out after {timeout}s waiting for {what}")


def _title_matches(title: str, title_part: str, exact: bool) -> bool:
    if exact:
        return title == title_part
    return title_part.lower() in title.lower()


def find_window(title_part: str, exact: bool = False):
    """Return the first visible window whose title contains `title_part`
    (or equals it, when `exact` is True)."""
    for win in gw.getAllWindows():
        title = win.title or ""
        if title and win.visible and win.width > 100 and _title_matches(title, title_part, exact):
            return win
    return None


def wait_for_window(title_part: str, timeout: float = APP_TIMEOUT, exact: bool = False):
    log.info("Waiting for window '%s' ...", title_part)
    return wait_until(lambda: find_window(title_part, exact), timeout,
                      what=f"window '{title_part}'")


def focus_window(title_part: str, retries: int = 5, exact: bool = False):
    """Bring a window to the foreground and verify it is active before typing."""
    for attempt in range(1, retries + 1):
        active = gw.getActiveWindow()
        if active is not None and _title_matches(active.title or "", title_part, exact):
            return active                          # already in front: send no keys at all
        win = find_window(title_part, exact)
        if win is None:
            raise BotError(f"Window '{title_part}' not found")
        try:
            if win.isMinimized:
                win.restore()
            # Windows refuses SetForegroundWindow unless the caller sent the last input
            # event. Any key works; Shift is used because a lone Alt press would switch
            # Excel into ribbon KeyTips mode and hijack the next keystrokes.
            pyautogui.press("shift")
            win.activate()
        except Exception as exc:  # pygetwindow raises on some activation quirks
            log.debug("activate() attempt %d raised: %s", attempt, exc)
        time.sleep(0.5)
        log.debug("Focus attempt %d for '%s' ...", attempt, title_part)
    active = gw.getActiveWindow()
    if active is not None and _title_matches(active.title or "", title_part, exact):
        return active
    raise BotError(f"Could not bring '{title_part}' to the foreground")


def paste_text(text: str):
    """Type text via the clipboard (fast, exact, supports non-ASCII characters)."""
    pyperclip.copy(text)
    wait_until(lambda: pyperclip.paste() == text, 3, interval=0.1, what="clipboard to update")
    pyautogui.hotkey("ctrl", "v")


def copy_selection(timeout: float = 3) -> str:
    """Ctrl+C the current selection and return the clipboard text ('' if nothing came)."""
    sentinel = "__daily_report_bot_empty__"
    pyperclip.copy(sentinel)
    pyautogui.hotkey("ctrl", "c")
    try:
        return wait_until(lambda: (lambda c: c if c != sentinel else "")(pyperclip.paste()),
                          timeout, interval=0.1, what="copy")
    except BotError:
        return ""


def set_text_field(text: str, attempts: int = 3):
    """Replace the content of the focused text box with `text` and verify it,
    so a failed paste can never leave old text (e.g. a remembered command) behind."""
    for attempt in range(1, attempts + 1):
        pyautogui.hotkey("ctrl", "a")
        pyautogui.press("backspace")
        if attempt == 1:
            paste_text(text)
        else:
            pyautogui.write(text, interval=0.02)   # fallback: real keystrokes
        time.sleep(0.3)
        pyautogui.hotkey("ctrl", "a")
        if copy_selection().strip() == text:
            return
        log.info("Text box check failed (attempt %d), retyping ...", attempt)
    raise BotError(f"Could not enter text {text!r} into the text box")


def run_dialog(command: str):
    """Open Win+R and run a command, exactly as a user would."""
    pyautogui.hotkey("win", "r")
    wait_for_window("Run", timeout=10, exact=True)
    focus_window("Run", exact=True)
    # The Run box opens pre-filled with the last command used (e.g. sysdm.cpl).
    # Clear it and confirm our command is really there before pressing Enter.
    set_text_field(command)
    focus_window("Run", exact=True)
    pyautogui.press("enter")
    wait_until(lambda: find_window("Run", exact=True) is None, 10, what="Run dialog to close")


# --------------------------------------------------------------------------- #
# Step 1-2: Edge - open public site and copy the key information
# --------------------------------------------------------------------------- #
TEMP_PATTERN = re.compile(r"([+-]?\d+)\s*°\s*([CF])")

# Edge window titles look like "<page> - Personal - Microsoft Edge", but Edge puts an
# invisible zero-width space between "Microsoft" and "Edge", so match on "Edge" alone.
BROWSER_CMD = "msedge --new-window about:blank"
BROWSER_TITLE = "Edge"


def fetch_weather_from_browser(city: str) -> str:
    # %l = location, %C = condition, %t = temperature -> e.g. "London: Partly cloudy +12°C"
    url = f"https://wttr.in/{quote(city)}?format=" + quote("%l: %C %t") + "&m"

    log.info("Opening Microsoft Edge ...")
    run_dialog(BROWSER_CMD)
    wait_for_window(BROWSER_TITLE)
    focus_window(BROWSER_TITLE)

    log.info("Navigating to %s", url)
    pyautogui.hotkey("ctrl", "l")       # focus the address bar
    paste_text(url)
    pyautogui.press("enter")

    # Repeatedly select-all + copy until the page has loaded valid data.
    sentinel = "__daily_report_bot_empty__"
    deadline = time.time() + PAGE_TIMEOUT
    data = ""
    while time.time() < deadline:
        pyperclip.copy(sentinel)
        focus_window(BROWSER_TITLE)
        pyautogui.click(*_window_center(BROWSER_TITLE))  # focus page body, not the omnibox
        pyautogui.hotkey("ctrl", "a")
        pyautogui.hotkey("ctrl", "c")
        time.sleep(0.5)
        clip = pyperclip.paste().strip()
        if clip and clip != sentinel and TEMP_PATTERN.search(clip):
            data = " ".join(clip.split())   # collapse whitespace/newlines
            break
        log.info("Page not ready yet (clipboard=%r), retrying ...", clip[:60])
        time.sleep(1.5)

    if not data:
        raise BotError("Could not copy weather data from the page")

    log.info("Fetched data: %s", data)
    pyautogui.hotkey("ctrl", "w")       # close the tab/window we opened
    return data


def _window_center(title_part: str):
    win = find_window(title_part)
    return win.left + win.width // 2, win.top + win.height // 2


# --------------------------------------------------------------------------- #
# Comment generation (the bot's "own short comment")
# --------------------------------------------------------------------------- #
def make_comment(data: str) -> str:
    match = TEMP_PATTERN.search(data)
    temp = int(match.group(1))
    if match.group(2) == "F":
        temp = round((temp - 32) * 5 / 9)
    lowered = data.lower()

    if any(w in lowered for w in ("thunder", "storm")):
        return "Storm alert - stay indoors"
    if any(w in lowered for w in ("rain", "drizzle", "shower")):
        return "Carry an umbrella"
    if any(w in lowered for w in ("snow", "sleet", "blizzard")):
        return "Snowy - travel with caution"
    if temp <= 5:
        return "Very cold - dress warmly"
    if temp >= 35:
        return "Very hot - stay hydrated"
    if 18 <= temp <= 30:
        return "Good for outdoor activities"
    return "Mild weather - normal operations"


# --------------------------------------------------------------------------- #
# Step 3-5: Excel - open workbook, add row, save
# --------------------------------------------------------------------------- #
def open_excel_workbook(report_path: Path) -> str:
    """Open today's report if it exists, else a new blank workbook.
    Returns a title fragment that identifies the workbook window."""
    if report_path.exists():
        log.info("Opening existing report %s", report_path.name)
        run_dialog(f'excel "{report_path}"')
        title = report_path.stem
        wait_for_window(title)
        return title

    log.info("Starting Excel with a new blank workbook ...")
    run_dialog("excel")
    wait_for_window("Excel")
    time.sleep(2)  # let the start screen finish rendering

    # Excel 365 shows a Start screen; Esc (or Enter on "Blank workbook") opens Book1.
    if not find_window("Book"):
        focus_window("Excel")
        pyautogui.press("esc")
        try:
            wait_for_window("Book", timeout=8)
        except BotError:
            pyautogui.hotkey("ctrl", "n")
            wait_for_window("Book", timeout=10)
    return "Book"


def excel_ready(title: str):
    """Focus the workbook and leave any half-finished state (KeyTips mode,
    cell edit mode, copy marquee) so the next keystrokes act on the grid."""
    focus_window(title)
    pyautogui.press("esc")
    pyautogui.press("esc")


def paste_cells_verified(title: str, text: str, must_contain: str):
    """Paste a tab-separated row at the active cell, then copy it back and check
    it really landed in the sheet (Excel leaves the pasted range selected)."""
    for attempt in range(1, 4):
        focus_window(title)
        paste_text(text)
        time.sleep(0.7)
        if must_contain in copy_selection():
            pyautogui.press("esc")               # clear the copy marquee
            return
        log.info("Paste into Excel not confirmed (attempt %d), retrying ...", attempt)
        excel_ready(title)
    raise BotError(f"Could not paste {must_contain!r} into Excel")


def write_report_row(title: str, is_new: bool, row: list[str]):
    excel_ready(title)
    pyautogui.hotkey("ctrl", "home")    # go to A1

    if is_new:
        # A tab-separated paste fills A1:C1 in one go.
        paste_cells_verified(title, "Date & Time\tFetched Data\tComment", "Fetched Data")
        pyautogui.hotkey("ctrl", "b")     # A1:C1 is still selected -> bold header
        pyautogui.hotkey("ctrl", "home")
        pyautogui.press("down")           # move to A2
    else:
        # Jump to the last filled cell in column A, then one row below it.
        pyautogui.hotkey("ctrl", "down")
        pyautogui.press("down")

    # Check on the fetched text: Excel may reformat the timestamp as a date.
    paste_cells_verified(title, "\t".join(row), row[1])

    # Auto-fit the columns so the screenshot is readable: select all, then the
    # ribbon KeyTips Alt, H, O, I (Home > Format > AutoFit Column Width).
    excel_ready(title)
    pyautogui.hotkey("ctrl", "a")
    pyautogui.press(["alt", "h", "o", "i"], interval=0.3)
    time.sleep(0.5)
    excel_ready(title)                   # make sure KeyTips mode is closed
    pyautogui.hotkey("ctrl", "home")


def save_workbook(title: str, report_path: Path, is_new: bool) -> str:
    excel_ready(title)
    before = report_path.stat().st_mtime if report_path.exists() else 0

    if is_new:
        log.info("Saving as %s", report_path)
        pyautogui.press("f12")                       # classic "Save As" dialog
        wait_for_window("Save As", timeout=15, exact=True)
        focus_window("Save As", exact=True)
        pyautogui.hotkey("alt", "n")                 # focus "File name" box
        set_text_field(str(report_path))             # verified, never stray keys
        focus_window("Save As", exact=True)
        pyautogui.press("enter")
    else:
        log.info("Saving existing workbook %s", report_path.name)
        pyautogui.hotkey("ctrl", "s")

    wait_until(
        lambda: report_path.exists() and report_path.stat().st_mtime > before,
        SAVE_TIMEOUT,
        what=f"file {report_path.name} to be saved",
    )
    log.info("Workbook saved: %s", report_path)
    new_title = report_path.stem
    wait_for_window(new_title, timeout=10)
    return new_title


# --------------------------------------------------------------------------- #
# Step 6: Screenshot of the final sheet
# --------------------------------------------------------------------------- #
def screenshot_sheet(title: str, out_path: Path):
    win = focus_window(title)
    if not win.isMaximized:
        win.maximize()
        time.sleep(1)
    win = find_window(title)

    screen_w, screen_h = pyautogui.size()
    left, top = max(win.left, 0), max(win.top, 0)
    width = min(win.left + win.width, screen_w) - left
    height = min(win.top + win.height, screen_h) - top

    pyautogui.moveTo(screen_w // 2, 5)  # keep the cursor/tooltips off the data
    time.sleep(0.5)
    pyautogui.screenshot(str(out_path), region=(left, top, width, height))
    log.info("Screenshot saved: %s", out_path)


# --------------------------------------------------------------------------- #
# Main flow
# --------------------------------------------------------------------------- #
def main() -> int:
    parser = argparse.ArgumentParser(description="PyAutoGUI daily status report bot")
    parser.add_argument("--city", default="London", help="City for the weather lookup")
    parser.add_argument("--keep-open", action="store_true", help="Leave Excel open at the end")
    args = parser.parse_args()

    REPORT_DIR.mkdir(exist_ok=True)
    SCREENSHOT_DIR.mkdir(exist_ok=True)

    now = datetime.now()                             # generated at run time
    today = now.strftime("%Y-%m-%d")
    report_path = REPORT_DIR / f"daily_report_{today}.xlsx"
    shot_path = SCREENSHOT_DIR / f"daily_report_{today}_{now:%H%M%S}.png"

    log.info("Daily report bot starting - do not touch mouse/keyboard. "
             "Move mouse to a screen corner to abort.")
    time.sleep(3)  # give the user a moment to let go of the mouse

    try:
        data = fetch_weather_from_browser(args.city)
        comment = make_comment(data)
        row = [now.strftime("%Y-%m-%d %H:%M:%S"), data, comment]
        log.info("Row to add: %s", row)

        is_new = not report_path.exists()
        title = open_excel_workbook(report_path)
        write_report_row(title, is_new, row)
        title = save_workbook(title, report_path, is_new)
        screenshot_sheet(title, shot_path)

        if not args.keep_open:
            focus_window(title)
            pyautogui.hotkey("alt", "f4")            # already saved -> no prompt

    except pyautogui.FailSafeException:
        log.error("Aborted by user (fail-safe corner).")
        return 2
    except BotError as exc:
        log.error("Bot failed: %s", exc)
        err_shot = SCREENSHOT_DIR / f"error_{now:%Y-%m-%d_%H%M%S}.png"
        pyautogui.screenshot(str(err_shot))
        log.error("Screen at time of failure saved to %s", err_shot)
        return 1

    log.info("Done. Report: %s | Screenshot: %s", report_path, shot_path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
