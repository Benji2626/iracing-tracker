"""Settings you might want to change. Edit the values, save, and restart the tracker."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Where your data lives. The database is the master copy; the Excel file is rebuilt from it.
DATA_DIR = ROOT / "data"
DB_PATH = DATA_DIR / "tracker.db"
WORKBOOK_PATH = ROOT / "iRacing Tracker.xlsx"

# How often (seconds) the Excel file is rebuilt while you drive. It is also rebuilt when a session ends.
WORKBOOK_UPDATE_SECONDS = 30

# How many recent sessions / races the Dashboard bar charts show.
DASHBOARD_CHART_ITEMS = 20

# iRacing reports road cars as one category, so the tracker decides Sports Car vs Formula from the car name.
# If a formula car is being filed under Sports Car, add a word from its name here (lower case).
FORMULA_CAR_WORDS = [
    "formula", "ff1600", "vee", "f4", "f3", "fr2.0", "fr 2.0", "skip barber", "pro mazda", "pro 2000",
    "indy", "ir-18", "ir18", "dallara", "super formula", "usf", "w12", "w13", "mp4", "mp4-30",
    "lotus 49", "lotus 79", "williams fw", "fw31", "f1", "pm-18", "ir-01", "ir01",
]

# ---- Results on your phone (Discord) ----
# Paste your Discord channel's webhook link into this file (see README). Leave it empty to turn Discord off.
DISCORD_WEBHOOK_FILE = ROOT / "discord_webhook.txt"
NOTIFY_RACE_RESULTS = True       # after each official race
NOTIFY_SESSION_SUMMARIES = True  # after test drives, time attack, practice and qualifying (includes new records)
NOTIFY_RATING_UPDATES = True     # when your real iRating / SR replaces the estimate
NOTIFY_MIN_LAPS = 3              # don't send summaries for sessions shorter than this

# iRacing's live data has a series number but not always its name. Add names here as you race:
#   SERIES_NAMES = {231: "Toyota GR86 Cup", 74: "Rookie Formula Vee"}
# The number is shown in the tracker window when a race starts.
SERIES_NAMES = {}
