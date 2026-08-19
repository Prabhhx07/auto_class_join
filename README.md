# Teams Auto-Join Bot

Automatically opens and joins your Microsoft Teams classes at the scheduled
time, using the web client (no desktop app required).

## Setup

```bash
pip install playwright schedule
playwright install chromium
```

## Why this doesn't use your real Chrome profile

An earlier version launched your real, signed-in Chrome so Teams would
recognize you automatically. That turned out to cause real problems:
Google's automation detection flags a signed-in profile being driven via
Chrome's remote-debugging protocol, and combined with force-quitting
Chrome between runs, it triggered forced sign-outs across accounts —
not just Teams. This version uses a completely separate, throwaway
browser instead, so it never touches your real session data and can't
log you out of anything. The trade-off: you join each class as a guest
(typing your name) rather than pre-authenticated, and you may land in
a waiting room if your teacher requires it for non-logged-in accounts.

## Configure your classes

Edit `classes.json`:

```json
[
  {
    "name": "Data Structures",
    "day": "monday",
    "time": "09:00",
    "link": "https://teams.microsoft.com/l/meetup-join/...",
    "meeting_id": "",
    "passcode": ""
  }
]
```

- `day`: monday–sunday (lowercase)
- `time`: 24-hour `HH:MM`, in your machine's local timezone
- `link`: the Teams meeting join link (from your class invite/calendar)
- `meeting_id` / `passcode` (optional): only needed if your link lands on
  a generic "Join a meeting" page that asks you to type these in manually,
  rather than joining straight away. Leave both as `""` if your link joins
  directly — most `teams.live.com/meet/...` and `.../l/meetup-join/...`
  links do.

Add one entry per class. It repeats weekly automatically.

Also set `YOUR_NAME` near the top of `teams_auto_join.py` — it's used to
fill the "Type your name" guest prompt if one appears (e.g. when the
browser isn't logged into your Teams account).

## Run it

```bash
python teams_auto_join.py
```

Leave the terminal open (or run it in `tmux`/`screen`, or set it up as a
background service) — it checks the schedule every 20 seconds and joins
each class at the right time.

## Notes

- **First run**: set `headless=False` (already the default in the script)
  so you can watch it click through and confirm the selectors match your
  Teams UI. Microsoft changes button text/layout occasionally — if a step
  fails, open the meeting link manually once and check what the button is
  actually labeled, then update the `get_by_text` / `get_by_role` calls.
- **Permissions**: the browser context denies mic/camera permission
  prompts by default, and the script also clicks the mic/camera toggles
  off before joining.
- **Staying in the meeting**: the script keeps the browser tab open for
  `KEEP_OPEN_MINUTES` (default 60) after joining. Adjust this to match
  your class length.
- **Always-on machine**: this only fires while the script is running, so
  your laptop/PC needs to be on and awake at class time. If you want it
  to survive reboots/sleep, run it via:
  - **Windows**: Task Scheduler, set to run `python teams_auto_join.py`
    at login, and disable sleep during class hours.
  - **Linux/Mac**: a `systemd --user` service or a `cron @reboot` entry.
- **Academic policy**: check with your institution whether auto-joining
  without being actively present counts as attendance in a way that's
  allowed — some schools require active participation, not just an open
  tab.