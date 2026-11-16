# iRacing Tracker

A small Windows program that runs alongside iRacing, records every lap you drive, and writes it all to an
Excel workbook built for getting faster.

## How to use it

1. Double-click **`iRacing Tracker.exe`** (or `Start Tracker.bat`). The first time, it installs what it needs
   (Python 3 is required). The .exe can live on your desktop: it finds the tracker in `Documents\iRacing Tracker`.
2. Leave the window open and drive. Each lap is printed as you finish it, along with session bests and new records.
3. Open **`iRacing Tracker.xlsx`** whenever you like. It updates every 30 seconds while you drive and again when a
   session ends.

> Excel locks a file while it's open, so the tracker can't update the workbook then. Your laps are still saved to
> the database (`data/tracker.db`), and the workbook catches up within a few seconds of you closing it.

`Rebuild Excel.bat` rebuilds the workbook from your saved data at any time.

## Results on your phone (Discord)

The tracker can post your results to a channel in your own Discord server, and the Discord app on your phone shows
them as notifications:

- **Race results:** finish, places gained, incidents, SoF, estimated iRating, and the fastest lap (who set it, their
  license, SR and iRating, and your gap).
- **Session summaries:** laps, valid %, best lap (with **new records** highlighted), theoretical best, and the
  sector to work on.
- **Real iRating updates:** when the real numbers replace the estimate.

Setup (once):

1. In Discord, click **+** (Add a Server) → **Create My Own** → **For me and my friends**, and name it, e.g. "iRacing".
2. Hover over the **#general** channel → click the gear (**Edit Channel**) → **Integrations** → **Webhooks** →
   **New Webhook** → **Copy Webhook URL**.
3. Open `discord_webhook.txt` in this folder, paste the link on the empty line, and save.
4. Double-click **`Test Discord.bat`**. A test message and a sample race result should appear in the channel.

The link stays on your PC (it's never uploaded to GitHub). Anyone who has the link can post to that channel, so
don't share it. Turn individual message types on or off in `tracker/config.py`.

## What it records

- **Every lap** in test drives, time attack, practice, qualifying and races: lap time, three sector times
  (each a third of the lap), and whether it was valid. Invalid laps are kept, along with the reason: off track,
  loss of control, contact, or pit lane.
- **Records:** session bests and all-time bests for each car + track combo.
- **Official races:** strength of field, qualifying and finishing position, incidents, and iRating and Safety
  Rating before and after. The new iRating is estimated as soon as the race ends, then replaced with the real
  number when you join your next session. The race's fastest lap is recorded too, with the license, SR and
  iRating of whoever set it.
- **Sports Car and Formula** are tracked separately, each with its own license, iRating and SR.

## The workbook

| Tab | What's on it |
|---|---|
| Dashboard | Ratings for each category, practice totals, links to every page, overview charts |
| Laps | Every lap you've driven |
| Sessions | One row per session: best lap, theoretical best, consistency, which sector to work on |
| Races | Every official race |
| Records | Your best lap for every car + track combo |
| Track - *name* | One page per track, with a section for each car you've driven there |
| Series - *name* | One page per official series |

To see the layout with made-up data, run `py -m tracker --demo`. It writes `iRacing Tracker (MOCK).xlsx`, which
you can delete afterwards.

## Settings

`tracker/config.py` has the settings you might want to change:

- **`SERIES_NAMES`:** iRacing's live data has a series number but not always its name. When a race starts, the
  tracker window prints the number, and you can add the name here.
- **`FORMULA_CAR_WORDS`:** iRacing reports road cars as one category, so the tracker decides Sports Car vs
  Formula from the car name. If a formula car shows up under Sports Car, add a word from its name.
- How often the workbook updates, and how many items the Dashboard charts show.

## For developers

- `tracker/recorder.py`: turns live telemetry into sessions, laps and races.
- `tracker/workbook.py`: builds the Excel file from the database.
- `tracker/db.py`, `tracker/ratings.py`, `tracker/app.py`: database, rating math, main loop.
- Tests (simulated telemetry, no iRacing needed): `py -m unittest discover tests`
- `launcher/Launcher.cs`: the source of `iRacing Tracker.exe`, a small launcher that runs `py -m tracker`.
  `Build Exe.bat` compiles it with the C# compiler built into Windows (no installs needed).
