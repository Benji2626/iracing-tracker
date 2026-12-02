"""Settings you might want to change. Edit the values, save, and restart the app."""
import os
from pathlib import Path

APP_NAME = "Baron Lap Lab"
ROOT = Path(__file__).resolve().parent.parent

# Where your data lives. The database is the master copy; "Export to Excel" builds the spreadsheet from it.
DATA_DIR = ROOT / "data"
DB_PATH = DATA_DIR / "tracker.db"
LOG_PATH = DATA_DIR / "app.log"
WORKBOOK_PATH = ROOT / "Baron Lap Lab.xlsx"
# Edge keeps the app window's own settings here. It's outside Documents on purpose: Windows' ransomware protection
# (Controlled Folder Access) can stop Edge from saving inside Documents.
WINDOW_PROFILE_DIR = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "Baron Lap Lab" / "window"

# How many recent sessions / races the Dashboard charts show.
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
SERIES_NAMES = {
    139: "Mazda MX-5 Cup",
    514: "Toyota GR86 Cup",
}
