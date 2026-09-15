# Teams Auto-Join Bot

Automatically opens and joins your Microsoft Teams classes at the scheduled
time. Two versions exist — **use the native app version** (`teams_app_join.py`);
it's the one that actually works reliably. The web version is kept for
reference but has a real limitation explained below.

## Two versions: native app (recommended) vs. web

- **`teams_app_join.py`** (native app — **use this one**): hands the
  meeting link straight to your installed Teams desktop app via macOS's
  `open -a "Microsoft Teams" <link>`, then uses AppleScript to click
  "Join now" (or press Return on the default button as a fallback) in
  whichever Teams window turns out to be the join screen. A real,
  signed-in native client isn't subject to the anonymous-web bot
  screening described below. This is the version that got tested end to
  end and confirmed working.
- **`teams_auto_join.py`** (web): joins via a throwaway browser as an
  anonymous guest. Simpler in theory, but Microsoft Teams' bot-detection
  flagged it as an "unverified bot" needing the host to manually admit it
  from a screened lobby during testing — a real problem for actual
  classes if your teachers' Teams has that screening on. Left in the repo
  for reference, but the app version is the one to actually use.

## Setup (native app version)

1. **Accessibility permission**: System Settings → Privacy & Security →
   Accessibility → add and enable whatever actually runs the script.
   This matters more than it sounds — during testing, both **Terminal**
   and **Visual Studio Code** needed to be listed separately, since
   permission is tied to whichever app is actually the parent process of
   the Python script (VS Code's integrated terminal ≠ Terminal.app).
   Without this, macOS silently blocks every automated click — no error,
   it just does nothing.
2. Make sure the **Microsoft Teams desktop app** is installed and you're
   signed in.
3. ```bash
   pip install schedule
   ```
   (Playwright isn't required for this version — it doesn't touch a
   browser at all.)

## Configure your classes

Edit `classes.json`:

```json
[
  {
    "name": "Data Structures",
    "day": "tuesday",
    "time": "09:00",
    "link": "https://teams.microsoft.com/meet/..."
  }
]
```

- `day`: monday–sunday (lowercase)
- `time`: 24-hour `HH:MM`, in your machine's local timezone
- `link`: the Teams meeting join link (from your class invite/calendar)
- `meeting_id` / `passcode` fields are harmless to leave in from the web
  version's config but aren't used by `teams_app_join.py` — the Teams
  app handles that itself once it has the link.

Add one entry per class. It repeats weekly automatically.

## Run it

```bash
python teams_app_join.py
```

Leave the terminal open (or run it in `tmux`/`screen`, or set it up as a
background service) — it checks the schedule every 20 seconds and joins
each class at the right time.

## How it actually works (and what to do if a step misses)

1. `open -a "Microsoft Teams" <link>` launches/activates the Teams app
   with the meeting link — no browser, no "Open Microsoft Teams?"
   permission dialog, since that dialog only exists when a _webpage_
   requests permission to open an external app.
2. AppleScript raises **every** open Teams window in turn (Teams often
   has more than one — e.g. the main "Classes" window plus a separate
   "Meeting join" popup) and tries to click a button named "Join now" /
   "Join Now" / "Join" on each.
3. If no named button is found on any window, it falls back to pressing
   **Return** on each raised window — Teams' primary action button is
   usually the highlighted/default one, so Return activates it without
   needing to locate it by name at all. This fallback is what actually
   ended up working in testing, since Teams' own dialogs sometimes
   expose buttons with no accessible name for AppleScript to match on.

Caveat worth knowing: pressing Return on _every_ window (since we don't
know in advance which one is the real join popup) means if your main
Teams window happens to have something else focused, Return could
trigger that too — low risk in practice, but worth watching once.

If a real class link behaves differently than the "Meet now" test
meetings this was debugged against (different lobby layout, a waiting
room, etc.), the button-name list in `click_teams_app_button([...])`
may need another label added — screenshot what's on screen and adjust
from there, same as before.

## Notes

- **Staying in the meeting**: the script keeps things open for
  `KEEP_OPEN_MINUTES` (default 60) after joining. Adjust this to match
  your class length.
- **Always-on machine**: this only fires while the script is running, so
  your Mac needs to be on and awake at class time. If you want it to
  survive reboots/sleep, use a `launchd` agent (the Mac equivalent of a
  background service) so it starts automatically, combined with
  disabling sleep during class hours.
- **Academic policy**: check with your institution whether auto-joining
  without being actively present counts as attendance in a way that's
  allowed — some schools require active participation, not just an open
  meeting window.
