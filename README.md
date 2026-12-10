# Baron Lap Lab

A free Windows app that runs alongside iRacing, records every lap you drive, and helps you get faster. It shows
a live timing screen while you drive, your full history afterwards (lap records, sector times, which sector to
work on, race results with strength of field and iRating), and charts of your progress. It can export everything
to Excel and send your results to your phone through Discord.

> **Made with AI:** I'm new to coding. I designed Baron Lap Lab and tested it on my own sessions, and the code was
> written with an AI coding assistant (Claude Code). It's an early version, so please report anything odd in
> [Issues](../../issues).

![Live screen](docs/live.png)

*(Screenshots use made-up example data.)*

## What it does

- **Live screen while you drive:** a running lap timer, sector times as you complete them (green = your best this
  session, yellow = slower), whether the lap is still valid, your last lap compared with your session best and your
  record, and a **New record!** banner when you beat it.
- **Every lap recorded** in test drives, time attack, practice, qualifying and races: lap time, three sector times
  (each a third of the lap), and whether it was valid. Invalid laps are kept, along with the reason: off track,
  loss of control, contact, or pit lane.
- **Records:** each session's fastest lap and your current record for every car + track combo, plus your
  theoretical best (your best sectors added up).
- **Official races:** strength of field, qualifying and finishing position, incidents, and iRating and Safety
  Rating before and after. Your new iRating is estimated as soon as the race ends, then replaced with the real
  number at your next official session. The race's fastest lap is recorded too, with the license, SR and iRating
  of whoever set it.
- **All five iRacing categories** are tracked separately: Sports Car, Formula, Oval, Dirt Road and Dirt Oval, each with its own license, iRating and SR.

It only reads iRacing's live telemetry (the same data overlays use). It doesn't log in to your iRacing account or
change anything in the sim. Your data stays on your PC.

## Pages

| Page | What's on it |
|---|---|
| Live | The timing screen while you drive, plus every lap of the current session |
| Dashboard | Ratings for each category, practice totals, charts, recent sessions |
| Career Mode | iRacing's single-player Career Mode: totals, results per championship, and every race weekend against the AI (kept out of your official stats, since they don't change your ratings) |
| Career | Career totals (starts, wins, podiums, top 5s, poles, DNFs), stats per category, iRating over time and milestones |
| Test Drives | Test drive and time attack laps: a box for each car, a column for each session |
| Official Races | Each race event in its own box: practice, qualifying and race laps, with your result |
| Sessions | Every session; click one for every lap, a lap-time chart and where you lose time |
| Tracks | One page per track, with a section for each car you've driven there |
| Series | One page per official series |
| Records | Your best lap for every car + track combo, and how much is still to find |
| Log | What the app has been doing |

![Dashboard](docs/dashboard.png)

![Test drives](docs/practice.png)

![Official races](docs/official.png)

![Track page](docs/track.png)

![Session page](docs/session.png)

## Install

You need **Windows 10 or 11**, **iRacing** and **Python 3**. Microsoft Edge (built into Windows) draws the app
window. Excel is only needed for the Export to Excel button.

1. Install Python from [python.org/downloads](https://www.python.org/downloads/) (the default options are fine).
2. On this page, click the green **Code** button → **Download ZIP**.
3. Extract the ZIP, rename the folder to **`Baron Lap Lab`** and move it into your **Documents** folder.
4. Double-click **`Start Baron Lap Lab.bat`**. The first time, it installs the three Python packages it needs
   (`pyirsdk`, `openpyxl`, `PyYAML`), then the app opens.

### A desktop icon

Double-click **`Build Exe.bat`** in the app folder. It makes **`Baron Lap Lab.exe`** using the C# compiler that
comes with Windows, so nothing else is downloaded. Copy the .exe to your desktop. It finds the app in
`Documents\Baron Lap Lab`, or in the same folder as the .exe.

The .exe is a small launcher, and Python does the recording. Its code is in
[`launcher/Launcher.cs`](launcher/Launcher.cs). Windows may show "Windows protected your PC" the first time,
because the program is new and unsigned. Click **More info → Run anyway**.

## How to use it

1. Open Baron Lap Lab (the .exe or `Start Baron Lap Lab.bat`), then start iRacing. The status in the bottom left
   turns green when it's connected.
2. Drive. Laps are recorded automatically and the pages update as you go.
3. Close the window (or click **Quit**) when you're done. Laps are only recorded while the app is open.

**Export to Excel** builds `Baron Lap Lab.xlsx` in the app folder and opens it: a colorful workbook with the same
pages, for when you want a spreadsheet. `Export to Excel.bat` does the same without opening the app.

To look around with example data, run `py -m tracker --demo` in the app folder.

## Results on your phone (Discord)

Baron Lap Lab can post your results to a channel in your own Discord server, and the Discord app on your phone
shows them as notifications:

- **Race results:** finish, places gained, incidents, SoF, estimated iRating, and the fastest lap (who set it, their
  license, SR and iRating, and your gap).
- **Session summaries:** laps, valid %, best lap (with **new records** highlighted), theoretical best, and the
  sector to work on.
- **Real iRating updates:** when the real numbers replace the estimate.

Setup (once):

1. In Discord, click **+** (Add a Server) → **Create My Own** → **For me and my friends**, and name it, e.g. "iRacing".
2. Hover over the **#general** channel → click the gear (**Edit Channel**) → **Integrations** → **Webhooks** →
   **New Webhook** → **Copy Webhook URL**.
3. Open `discord_webhook.txt` in the app folder (it's created the first time you run the app), paste the link on
   the empty line, and save.
4. Double-click **`Test Discord.bat`**. A test message and a sample race result should appear in the channel.

Anyone who has the link can post to that channel, so don't share it. Turn individual message types on or off in
`tracker/config.py`.

## Settings

`tracker/config.py` has the settings you might want to change:

- **`SERIES_NAMES`:** iRacing's live data has a series number but not always its name. When a race starts, the
  Log page shows the number, and you can add the name here.
- **`FORMULA_CAR_WORDS`:** iRacing reports road cars as one category, so the app decides Sports Car vs Formula
  from the car name. If a formula car shows up under Sports Car, add a word from its name.

## Known limits

- iRacing doesn't report your real ratings in test drives, so your license, SR and iRating appear after your first
  official session.
- If you leave, disconnect or get disqualified before the flag, the race is recorded as a DNF (iRacing doesn't say
  which), with the iRating estimate as if you finished last.
- The iRating estimate uses the community formula, so it can be a few points off until the real number arrives.
- Sectors are thirds of the lap, not iRacing's official sector splits.
- Road racing is what's been tested. Ovals, dirt and multi-class races haven't been tried yet.
- Official-race details (qualifying position, series name, Sports Car vs Formula) have been tested with
  simulated data more than with real races so far.

## For developers

- `tracker/recorder.py`: turns live telemetry into sessions, laps and races.
- `tracker/app.py`: the main program. Records in a background thread, serves the app, opens the window.
- `tracker/server.py`: a web server bound to 127.0.0.1. Data requests need a random token that only the app window
  knows.
- `tracker/views.py`: builds each page's data from the database. `tracker/ui/`: the pages (plain HTML, CSS and
  JavaScript; no libraries).
- `tracker/db.py`, `tracker/ratings.py`, `tracker/notify.py`, `tracker/workbook.py`: database, rating math,
  Discord messages, Excel export.
- `launcher/Launcher.cs`: the source of `Baron Lap Lab.exe`.
- Tests (simulated telemetry, no iRacing needed): `py -m unittest discover tests`

## License

MIT: free to use, change and share. See [LICENSE](LICENSE).
