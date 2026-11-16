# iRacing Tracker

A free Windows program that runs alongside iRacing, records every lap you drive, and turns it into a colorful
Excel workbook built for getting faster: lap records, sector times, which sector to work on, race results with
strength of field and iRating, and charts of your progress. It can also send your results to your phone through
Discord.

> **Made with AI:** I'm new to coding. I designed this tracker and tested it on my own sessions, and the code was
> written with an AI coding assistant (Claude Code). It's an early version, so please report anything odd in
> [Issues](../../issues).

![Dashboard](docs/dashboard.png)

*(Screenshots use made-up example data.)*

## What it records

- **Every lap** in test drives, time attack, practice, qualifying and races: lap time, three sector times
  (each a third of the lap), and whether it was valid. Invalid laps are kept, along with the reason: off track,
  loss of control, contact, or pit lane.
- **Records:** each session's fastest lap and your current record for every car + track combo.
- **Official races:** strength of field, qualifying and finishing position, incidents, and iRating and Safety
  Rating before and after. Your new iRating is estimated as soon as the race ends, then replaced with the real
  number when you join your next session. The race's fastest lap is recorded too, with the license, SR and
  iRating of whoever set it.
- **Sports Car and Formula** are tracked separately, each with its own license, iRating and SR.

It only reads iRacing's live telemetry (the same data overlays use). It doesn't log in to your iRacing account or
change anything in the sim.

## The workbook

| Tab | What's on it |
|---|---|
| Dashboard | Ratings for each category, practice totals, links to every page, overview charts |
| Laps | Your laps side by side: one column per session, grouped by car |
| Sessions | One row per session: best lap, theoretical best, consistency, which sector to work on |
| Races | Every official race |
| Records | Your best lap for every car + track combo |
| All Laps | Every lap in one long list |
| Track - *name* | One page per track, with a section for each car you've driven there |
| Series - *name* | One page per official series |

![Laps by car](docs/laps.png)

![Track page](docs/track.png)

![Series page](docs/series.png)

## Install

You need **Windows**, **iRacing**, **Excel** and **Python 3**.

1. Install Python from [python.org/downloads](https://www.python.org/downloads/) (the default options are fine).
2. On this page, click the green **Code** button → **Download ZIP**.
3. Extract the ZIP, rename the folder to **`iRacing Tracker`** and move it into your **Documents** folder.
4. Double-click **`Start Tracker.bat`**. The first time, it installs the three Python packages it needs
   (`pyirsdk`, `openpyxl`, `PyYAML`).

### Optional: a desktop icon

Double-click **`Build Exe.bat`** in the tracker folder. It makes **`iRacing Tracker.exe`** using the C# compiler
that comes with Windows, so nothing else is downloaded. Copy the .exe to your desktop. It finds the tracker in
`Documents\iRacing Tracker`, or in the same folder as the .exe.

The .exe is a small launcher, and Python still does the recording. The code is in
[`launcher/Launcher.cs`](launcher/Launcher.cs). Windows may show "Windows protected your PC" the first time,
because the program is new and unsigned. Click **More info → Run anyway**.

## How to use it

1. Start the tracker (the .exe or `Start Tracker.bat`). Leave the window open and drive. Each lap is printed as you
   finish it, along with session bests and new records.
2. Open **`iRacing Tracker.xlsx`** in the tracker folder whenever you like. It updates every 30 seconds while
   you drive and again when a session ends.
3. To stop, close the window or press Ctrl+C.

> Excel locks a file while it's open, so the tracker can't update the workbook then. Your laps are still saved to
> the database (`data/tracker.db`), and the workbook catches up within a few seconds of you closing it.

`Rebuild Excel.bat` rebuilds the workbook from your saved data at any time. To see the layout with example data,
run `py -m tracker --demo`, which writes `iRacing Tracker (MOCK).xlsx`.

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
3. Open `discord_webhook.txt` in the tracker folder (it's created the first time you run the tracker), paste the
   link on the empty line, and save.
4. Double-click **`Test Discord.bat`**. A test message and a sample race result should appear in the channel.

Anyone who has the link can post to that channel, so don't share it. Turn individual message types on or off in
`tracker/config.py`.

## Settings

`tracker/config.py` has the settings you might want to change:

- **`SERIES_NAMES`:** iRacing's live data has a series number but not always its name. When a race starts, the
  tracker window prints the number, and you can add the name here.
- **`FORMULA_CAR_WORDS`:** iRacing reports road cars as one category, so the tracker decides Sports Car vs
  Formula from the car name. If a formula car shows up under Sports Car, add a word from its name.
- How often the workbook updates, and how many items the Dashboard charts show.

## Known limits

- The iRating estimate uses the community formula, so it can be a few points off until the real number arrives.
- Sectors are thirds of the lap, not iRacing's official sector splits.
- Road racing is what's been tested. Ovals, dirt and multi-class races haven't been tried yet.
- Official-race details (qualifying position, series name, Sports Car vs Formula) have been tested with
  simulated data more than with real races so far.

## For developers

- `tracker/recorder.py`: turns live telemetry into sessions, laps and races.
- `tracker/workbook.py`: builds the Excel file from the database.
- `tracker/db.py`, `tracker/ratings.py`, `tracker/app.py`, `tracker/notify.py`: database, rating math, main loop,
  Discord messages.
- `launcher/Launcher.cs`: the source of `iRacing Tracker.exe`.
- Tests (simulated telemetry, no iRacing needed): `py -m unittest discover tests`

## License

MIT: free to use, change and share. See [LICENSE](LICENSE).
