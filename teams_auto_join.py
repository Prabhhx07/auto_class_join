"""
Teams Auto-Join Bot
--------------------
Reads classes.json and, at the scheduled time, opens each Teams meeting
link in a fresh, separate browser (not your real Chrome profile), joins
via the web client as a guest, turns mic/camera off, and clicks "Join now".

This deliberately does NOT use your real signed-in Chrome profile.
Driving a real, signed-in profile through Chrome's remote-debugging
protocol gets flagged by Google's automation detection, and combined
with force-quitting Chrome between runs, it can trigger a broad forced
sign-out across your accounts. A fresh, throwaway browser context never
touches your real session data, so it can't log you out of anything.

Setup:
    pip install playwright schedule
    playwright install chromium

Run:
    python teams_auto_join.py

Leave it running in the background (or wrap it in a systemd service /
Task Scheduler entry / tmux session) and it will auto-join each class
in classes.json at the configured day + time.
"""

import json
import time
import datetime
import schedule
from playwright.sync_api import sync_playwright

CONFIG_PATH = "classes.json"
JOIN_LEAD_TIME_SECONDS = 5   # small buffer so page has time to load
KEEP_OPEN_MINUTES = 60       # how long to leave the tab open after joining
YOUR_NAME = "Prabhjot Singh"  # shown to the meeting host as your guest name


def load_classes():
    with open(CONFIG_PATH, "r") as f:
        return json.load(f)


def fill_if_present(page, label_options, value):
    """Try a list of possible field labels/placeholders and fill the first match."""
    for label in label_options:
        try:
            field = page.get_by_placeholder(label, exact=False)
            if field.count() > 0:
                field.first.fill(value)
                return True
        except Exception:
            pass
        try:
            field = page.get_by_label(label, exact=False)
            if field.count() > 0:
                field.first.fill(value)
                return True
        except Exception:
            pass
    return False


def join_meeting(name: str, link: str, meeting_id: str = "", passcode: str = ""):
    print(f"[{datetime.datetime.now()}] Joining: {name}")
    with sync_playwright() as p:
        # Fresh, throwaway browser — no connection to your real Chrome
        # profile or its signed-in sessions.
        browser = p.chromium.launch(headless=False)  # headless=True once selectors are confirmed working
        context = browser.new_context(permissions=[])  # deny mic/cam permission prompts
        page = context.new_page()
        page.goto(link, wait_until="networkidle")

        try:
            # Step 1: "Continue on this browser" (skip the "open Teams app?" prompt)
            page.get_by_text("Continue on this browser", exact=False).click(timeout=15000)
        except Exception:
            print("  - 'Continue on this browser' not found, may already be on join screen")

        # Step 2: some links land on a generic "Join a meeting" page that asks
        # for the Meeting ID and Passcode instead of joining directly.
        if meeting_id:
            if fill_if_present(page, ["Meeting ID", "Enter meeting ID"], meeting_id):
                print("  - Filled meeting ID")
        if passcode:
            if fill_if_present(page, ["Passcode", "Enter passcode", "Meeting passcode"], passcode):
                print("  - Filled passcode")
        if meeting_id or passcode:
            try:
                page.get_by_role("button", name="Submit").click(timeout=5000)
            except Exception:
                pass

        # Step 3: guest name field (always shown in a fresh, signed-out browser)
        try:
            fill_if_present(page, ["Type your name", "Enter your name", "Your name"], YOUR_NAME)
        except Exception:
            pass

        try:
            # Step 4: Turn mic and camera off before joining
            page.get_by_role("button", name="Mic").click(timeout=5000)
        except Exception:
            print("  - Mic toggle not found/already off")

        try:
            page.get_by_role("button", name="Camera").click(timeout=5000)
        except Exception:
            print("  - Camera toggle not found/already off")

        try:
            # Step 5: Click the final join button
            page.get_by_role("button", name="Join now").click(timeout=15000)
            print(f"  - Joined '{name}' successfully")
        except Exception as e:
            print(f"  - Could not find 'Join now' button: {e}")

        # Keep the tab open so you're actually present in the meeting
        time.sleep(KEEP_OPEN_MINUTES * 60)
        browser.close()


def schedule_all():
    classes = load_classes()
    day_map = {
        "monday": schedule.every().monday,
        "tuesday": schedule.every().tuesday,
        "wednesday": schedule.every().wednesday,
        "thursday": schedule.every().thursday,
        "friday": schedule.every().friday,
        "saturday": schedule.every().saturday,
        "sunday": schedule.every().sunday,
    }
    for c in classes:
        day = c["day"].lower()
        if day not in day_map:
            print(f"Skipping '{c['name']}': invalid day '{c['day']}'")
            continue
        day_map[day].at(c["time"]).do(
            join_meeting,
            name=c["name"],
            link=c["link"],
            meeting_id=c.get("meeting_id", ""),
            passcode=c.get("passcode", ""),
        )
        print(f"Scheduled '{c['name']}' every {c['day']} at {c['time']}")


if __name__ == "__main__":
    schedule_all()
    print("Auto-join bot running. Leave this open. Ctrl+C to stop.")
    while True:
        schedule.run_pending()
        time.sleep(20)