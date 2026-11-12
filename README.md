# iRacing Tracker

A small Windows program that runs alongside iRacing, records every lap you drive, and writes it all to an
Excel workbook built for getting faster.

> **Status:** planning / mock-up. `iRacing Tracker (MOCK).xlsx` shows the planned layout with made-up data.
> The live tracker is being built next.

## What it will track

- **Every lap** in test drives, time attack, practice, qualifying and races: lap time, three sector times,
  valid/invalid (with the reason), gap to your personal best.
- **Records:** session bests and all-time bests for each car + track combo, highlighted when you set them.
- **Official races:** strength of field, qualifying and finishing position, incidents, iRating and Safety Rating
  before and after (iRating estimated straight after the race, then corrected at your next session),
  the race's fastest lap and the license / SR / iRating of the driver who set it.
- **Sports Car and Formula** tracked separately, each with its own license, iRating and SR.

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

## Files

- `make_mock_spreadsheet.py`: builds the mock workbook (needs Python 3 and `openpyxl`).
- `iRacing Tracker (MOCK).xlsx`: the mock workbook.
