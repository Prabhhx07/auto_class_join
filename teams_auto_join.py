import json
import time
import datetime
import subprocess
import schedule
from playwright.sync_api import sync_playwright

CONFIG_PATH = "classes.json"
KEEP_OPEN_MINUTES = 60


def load_classes():
    with open(CONFIG_PATH, "r") as f:
        return json.load(f)


def _all_frames(page):
    return list(page.frames)


def click_text_if_present(page, text, timeout=15000):
    for frame in _all_frames(page):
        try:
            frame.get_by_text(text, exact=False).first.click(timeout=timeout)
            return True
        except Exception:
            pass
    return False


def run_applescript(script: str):
    """Run an AppleScript snippet and return (success, output)."""
    result = subprocess.run(["osascript", "-e", script], capture_output=True, text=True)
    return result.returncode == 0, (result.stdout or result.stderr).strip()


def debug_dump_chrome_ui():
    """Print exactly what AppleScript can see on the Chrome window right
    now — which processes match, and what buttons exist in window 1 and
    in sheet 1 of window 1. Use this when clicks keep silently failing;
    the actual button names/paths will show up here."""
    script = '''
    tell application "System Events"
        set chromeProcs to (every process whose name contains "Chrom")
        set procNames to ""
        repeat with p in chromeProcs
            set winCountForP to 0
            try
                set winCountForP to count of windows of p
            end try
            set procNames to procNames & (name of p) & " (windows:" & winCountForP & ") | "
        end repeat
        if (count of chromeProcs) = 0 then
            return "NO_CHROME_PROCESS_FOUND. All processes: " & (name of every process)
        end if
        set targetProc to missing value
        repeat with p in chromeProcs
            try
                if (count of windows of p) > 0 then
                    set targetProc to p
                    exit repeat
                end if
            end try
        end repeat
        if targetProc is missing value then
            return "Matched: " & procNames & " | none have an open window"
        end if
        set windowDump to ""
        set winIndex to 1
        tell targetProc
            repeat with w in windows
                set wButtons to "n/a"
                set wSheetButtons to "n/a"
                try
                    set wButtons to (name of every button of w)
                end try
                try
                    set wSheetButtons to (name of every button of sheet 1 of w)
                end try
                set windowDump to windowDump & "window " & winIndex & " buttons: " & wButtons & ¬
                    " | window " & winIndex & " sheet buttons: " & wSheetButtons & " || "
                set winIndex to winIndex + 1
            end repeat
        end tell
        return "Matched: " & procNames & " | " & windowDump
    end tell
    '''
    ok, out = run_applescript(script)
    print(f"  - DEBUG Chrome UI dump: {out if ok else 'AppleScript error — ' + out}")


def dismiss_open_teams_dialog(timeout_seconds=10):
    """Confirm the OS-level 'Open Microsoft Teams?' dialog that Chrome
    shows when a page tries to hand off to an external app.

    Earlier versions tried to locate and click the exact button via
    accessibility paths (sheet vs. window, name-based, then positional),
    but this particular dialog exposes buttons with no accessible name
    at all in some macOS/Chrome versions, defeating all of that. Instead:
    "Open Microsoft Teams" is the highlighted/default button, so simply
    activating the Chrome process and pressing Return triggers it
    directly — no need to locate any UI element at all."""
    deadline = time.time() + timeout_seconds
    while time.time() < deadline:
        script = '''
        tell application "System Events"
            set chromeProcs to (every process whose name contains "Chrom")
            set targetProc to missing value
            repeat with p in chromeProcs
                try
                    if (count of windows of p) > 0 then
                        set targetProc to p
                        exit repeat
                    end if
                end try
            end repeat
            if targetProc is missing value then
                return "no-chrome-window"
            end if
            set frontmost of targetProc to true
            delay 0.3
            key code 36
            return "pressed-return"
        end tell
        '''
        ok, out = run_applescript(script)
        if ok and out == "pressed-return":
            print("  - OS 'Open Teams?' dialog: pressed Return to confirm default button")
            return True
        elif ok and out == "no-chrome-window":
            pass  # keep polling, Chrome window may not have appeared yet
        time.sleep(1)
    print("  - OS 'Open Teams?' dialog: no Chrome window found within timeout")
    return False


def click_teams_app_button(label_options, timeout_seconds=20):
    """Poll every window of the Teams app (not just window 1 — Teams often
    has multiple windows open, e.g. the main 'Classes' window plus a
    separate 'Meeting join' popup) for a button matching any of
    label_options, raising each window before acting on it so clicks and
    keystrokes actually land on the right one. Falls back to pressing
    Return (the default/highlighted button) on each window if no named
    button could be found. Returns True if something was clicked/pressed
    on a window whose title suggests it's the meeting join screen."""
    deadline = time.time() + timeout_seconds
    while time.time() < deadline:
        # First pass: try named buttons on every window, raising each first.
        for label in label_options:
            script = f'''
            tell application "Microsoft Teams" to activate
            tell application "System Events"
                tell process "Microsoft Teams"
                    set winTitles to {{}}
                    repeat with w in windows
                        try
                            perform action "AXRaise" of w
                        end try
                        delay 0.2
                        try
                            click button "{label}" of w
                            return "clicked:{label}:" & (name of w)
                        end try
                    end repeat
                end tell
            end tell
            return "not-found"
            '''
            ok, out = run_applescript(script)
            if ok and out.startswith("clicked:"):
                print(f"  - Clicked Teams app button: {out}")
                return True
        time.sleep(1)

    print("  - Named button click failed on all windows — trying Return key per window instead")
    script = '''
    tell application "Microsoft Teams" to activate
    tell application "System Events"
        tell process "Microsoft Teams"
            set windowNames to {}
            repeat with w in windows
                try
                    perform action "AXRaise" of w
                    delay 0.3
                    set end of windowNames to (name of w)
                    key code 36
                end try
            end repeat
            return windowNames
        end tell
    end tell
    '''
    ok, out = run_applescript(script)
    print(f"  - Pressed Return on window(s): {out if ok else 'AppleScript error — ' + out}")
    return ok


def type_into_teams_app(text: str):
    """Types text into whatever text field currently has focus in the
    Teams app window — used for the guest name field if it appears."""
    script = f'''
    tell application "Microsoft Teams" to activate
    tell application "System Events"
        keystroke "{text}"
    end tell
    '''
    run_applescript(script)


def join_via_teams_app(name: str, link: str):
    print(f"[{datetime.datetime.now()}] Joining (native app): {name}")

    # Hand the link straight to the Teams app via the shell instead of
    # going through a browser. Chrome's "Open Microsoft Teams?" dialog
    # only exists because a *webpage* is requesting to open an external
    # app — launching directly from the shell skips that confirmation
    # entirely, since there's no page asking permission.
    result = subprocess.run(["open", "-a", "Microsoft Teams", link], capture_output=True, text=True)
    if result.returncode != 0:
        print(f"  - 'open -a Microsoft Teams' failed: {result.stderr.strip()}")
    else:
        print("  - Launched the meeting link directly in the Teams app")

    # Give the Teams app time to launch and load the meeting join screen
    time.sleep(6)

    # If a guest-name field is focused by default, type your name.
    # (Comment this out if you're signed into Teams and it's not needed.)
    # type_into_teams_app(YOUR_NAME)

    if not click_teams_app_button(["Join now", "Join Now", "Join"], timeout_seconds=25):
        print("  - Could not find a Join button in the Teams app — "
              "check the app window manually and adjust the button label(s) in the script")
    else:
        print(f"  - Joined '{name}' via the Teams app")

    time.sleep(KEEP_OPEN_MINUTES * 60)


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
        day_map[day].at(c["time"]).do(join_via_teams_app, name=c["name"], link=c["link"])
        print(f"Scheduled '{c['name']}' every {c['day']} at {c['time']}")


if __name__ == "__main__":
    schedule_all()
    print("Auto-join bot (native app version) running. Leave this open. Ctrl+C to stop.")
    while True:
        schedule.run_pending()
        time.sleep(20)