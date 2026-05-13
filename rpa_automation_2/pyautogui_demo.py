"""
PyAutoGUI Operations Demo
Covers: mouse, keyboard, screenshots, hotkeys, message boxes, and screen info.
Run each section individually or comment out sections you don't need.
"""

import pyautogui
import time
import os

# Safety: move mouse to top-left corner to abort (FAILSAFE)
pyautogui.FAILSAFE = True
# Pause between each PyAutoGUI call (seconds)
pyautogui.PAUSE = 0.5


# ─── 1. SCREEN INFO ────────────────────────────────────────────────────────────

def demo_screen_info():
    print("\n=== Screen Info ===")
    width, height = pyautogui.size()
    print(f"Screen resolution: {width} x {height}")

    x, y = pyautogui.position()
    print(f"Current mouse position: ({x}, {y})")


# ─── 2. MOUSE MOVEMENT ─────────────────────────────────────────────────────────

def demo_mouse_movement():
    print("\n=== Mouse Movement ===")

    # Move to absolute position (x, y) over 1 second
    print("Moving to (500, 400)...")
    pyautogui.moveTo(500, 400, duration=1)

    # Move relative to current position
    print("Moving right by 200px...")
    pyautogui.moveRel(200, 0, duration=0.5)

    # Move with a tween (easing) function
    print("Moving to (300, 300) with easeInOutQuad...")
    pyautogui.moveTo(300, 300, duration=1, tween=pyautogui.easeInOutQuad)


# ─── 3. MOUSE CLICKS ───────────────────────────────────────────────────────────

def demo_mouse_clicks():
    print("\n=== Mouse Clicks ===")

    # Single left click at a position
    print("Left click at (500, 400)...")
    pyautogui.click(500, 400)

    # Right click
    print("Right click at (500, 400)...")
    pyautogui.rightClick(500, 400)

    # Double click
    print("Double click at (500, 400)...")
    pyautogui.doubleClick(500, 400)

    # Click with interval between clicks
    print("Triple click at (500, 400)...")
    pyautogui.tripleClick(500, 400)

    # Click and drag from one point to another
    print("Click and drag from (300, 300) to (600, 300)...")
    pyautogui.dragTo(600, 300, duration=1, button='left')

    # Drag relative
    print("Drag relative by (-300, 0)...")
    pyautogui.dragRel(-300, 0, duration=1, button='left')


# ─── 4. MOUSE SCROLL ───────────────────────────────────────────────────────────

def demo_mouse_scroll():
    print("\n=== Mouse Scroll ===")

    # Scroll up (positive) or down (negative)
    print("Scrolling up 3 clicks...")
    pyautogui.scroll(3)

    time.sleep(0.5)

    print("Scrolling down 3 clicks...")
    pyautogui.scroll(-3)

    # Horizontal scroll (on supported platforms)
    print("Horizontal scroll right...")
    pyautogui.hscroll(3)


# ─── 5. KEYBOARD TYPING ────────────────────────────────────────────────────────

def demo_keyboard_typing():
    print("\n=== Keyboard Typing ===")
    print("Opening Notepad for typing demo...")

    # Open Notepad (Windows)
    os.startfile("notepad.exe")
    time.sleep(1.5)

    # Type a string with an interval between keystrokes
    print("Typing text...")
    pyautogui.typewrite("Hello from PyAutoGUI!", interval=0.05)

    # Press Enter
    pyautogui.press("enter")

    # Type another line
    pyautogui.typewrite("Automating keyboard input is easy.", interval=0.05)
    pyautogui.press("enter")

    time.sleep(0.5)

    # Close Notepad without saving (discard changes)
    pyautogui.hotkey("alt", "F4")
    time.sleep(0.5)
    pyautogui.press("tab")       # move focus to "Don't Save"
    pyautogui.press("enter")


# ─── 6. HOTKEYS & KEY PRESSES ──────────────────────────────────────────────────

def demo_hotkeys():
    print("\n=== Hotkeys & Key Presses ===")

    # Press a single key
    print("Pressing 'esc'...")
    pyautogui.press("esc")

    # Press a list of keys sequentially
    print("Pressing arrow keys...")
    pyautogui.press(["up", "up", "down", "down", "left", "right"])

    # Hold modifier + key (hotkey)
    print("Ctrl+A (select all)...")
    pyautogui.hotkey("ctrl", "a")

    print("Ctrl+C (copy)...")
    pyautogui.hotkey("ctrl", "c")

    # keyDown / keyUp for holding a key
    print("Hold shift while pressing home...")
    pyautogui.keyDown("shift")
    pyautogui.press("home")
    pyautogui.keyUp("shift")


# ─── 7. SCREENSHOTS ────────────────────────────────────────────────────────────

def demo_screenshots():
    print("\n=== Screenshots ===")

    # Full-screen screenshot
    screenshot = pyautogui.screenshot()
    screenshot.save("fullscreen.png")
    print("Full-screen screenshot saved as 'fullscreen.png'")

    # Region screenshot: (left, top, width, height)
    region_shot = pyautogui.screenshot(region=(0, 0, 800, 600))
    region_shot.save("region.png")
    print("Region screenshot (800x600 from top-left) saved as 'region.png'")

    # Get pixel colour at a coordinate
    pixel = pyautogui.pixel(100, 100)
    print(f"Pixel colour at (100, 100): RGB{pixel}")

    # Check if a pixel matches a colour
    matches = pyautogui.pixelMatchesColor(100, 100, pixel)
    print(f"Pixel at (100,100) matches {pixel}: {matches}")


# ─── 8. IMAGE LOCATING ─────────────────────────────────────────────────────────

def demo_image_locating():
    """
    locateOnScreen searches the screen for a given image file.
    Requires an image file that actually exists on screen to work.
    """
    print("\n=== Image Locating ===")

    # Take a screenshot first and crop a small region to use as the needle
    full = pyautogui.screenshot()
    needle = full.crop((0, 0, 50, 50))
    needle.save("needle.png")

    location = pyautogui.locateOnScreen("needle.png", confidence=0.9)
    if location:
        print(f"Image found at: {location}")
        center = pyautogui.center(location)
        print(f"Center of located image: {center}")
    else:
        print("Image not found on screen.")


# ─── 9. MESSAGE BOXES ──────────────────────────────────────────────────────────

def demo_message_boxes():
    print("\n=== Message Boxes ===")

    # Alert box
    pyautogui.alert("This is a PyAutoGUI alert box!")

    # Confirm box (returns 'OK' or 'Cancel')
    result = pyautogui.confirm("Do you want to continue?")
    print(f"Confirm result: {result}")

    # Prompt box (returns typed text or None)
    name = pyautogui.prompt("Enter your name:")
    print(f"Prompt result: {name}")

    # Password box (masks input)
    # pwd = pyautogui.password("Enter password:")
    # print(f"Password entered (length): {len(pwd) if pwd else 0}")


# ─── MAIN ──────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("PyAutoGUI Demo — move mouse to TOP-LEFT corner to abort at any time.\n")

    demos = {
        "1": ("Screen Info",       demo_screen_info),
        "2": ("Mouse Movement",    demo_mouse_movement),
        "3": ("Mouse Clicks",      demo_mouse_clicks),
        "4": ("Mouse Scroll",      demo_mouse_scroll),
        "5": ("Keyboard Typing",   demo_keyboard_typing),
        "6": ("Hotkeys & Keys",    demo_hotkeys),
        "7": ("Screenshots",       demo_screenshots),
        "8": ("Image Locating",    demo_image_locating),
        "9": ("Message Boxes",     demo_message_boxes),
        "0": ("Run ALL demos",     None),
    }

    print("Choose a demo to run:")
    for key, (label, _) in demos.items():
        print(f"  [{key}] {label}")

    choice = input("\nEnter choice: ").strip()

    if choice == "0":
        for key, (label, fn) in demos.items():
            if fn:
                print(f"\n--- Running: {label} ---")
                fn()
                time.sleep(1)
    elif choice in demos and demos[choice][1]:
        demos[choice][1]()
    else:
        print("Invalid choice.")
