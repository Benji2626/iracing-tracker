"""The tracker's database: the master copy of every session, lap and race.

Excel can't be written while it's open, so everything is saved here first and the workbook is rebuilt from it.
"""
import sqlite3
from datetime import datetime
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
    id           INTEGER PRIMARY KEY,
    started_at   TEXT NOT NULL,          -- ISO timestamp
    category     TEXT NOT NULL,          -- Sports Car, Formula, Oval, ...
    session_type TEXT NOT NULL,          -- Test Drive, Time Attack, Official Race, ...
    car          TEXT NOT NULL,
    car_short    TEXT,
    track        TEXT NOT NULL,
    track_short  TEXT,
    series       TEXT,
    series_id    INTEGER,
    subsession_id INTEGER,
    ir_start     INTEGER,                -- your iRating for this category when the session started
    lic_start    TEXT,                   -- license class letter
    sr_start     REAL
);
CREATE TABLE IF NOT EXISTS laps (
    id         INTEGER PRIMARY KEY,
    session_id INTEGER NOT NULL REFERENCES sessions(id),
    lap        INTEGER NOT NULL,
    time       REAL NOT NULL,            -- seconds
    s1 REAL, s2 REAL, s3 REAL,           -- sector times, seconds (thirds of the lap)
    valid      INTEGER NOT NULL,         -- 1 valid, 0 invalid
    reason     TEXT                      -- why invalid
);
CREATE TABLE IF NOT EXISTS races (
    session_id   INTEGER PRIMARY KEY REFERENCES sessions(id),
    series       TEXT,
    sof          INTEGER,
    field_size   INTEGER,
    qualified    INTEGER,
    finished     INTEGER,
    incidents    INTEGER,
    ir_before    INTEGER,
    ir_after     INTEGER,
    ir_status    TEXT,                   -- Estimated / Actual
    lic          TEXT,
    sr_before    REAL,
    sr_after     REAL,
    fastest_time REAL,
    fastest_by   TEXT,
    fastest_lic  TEXT,
    fastest_sr   REAL,
    fastest_ir   INTEGER,
    fastest_is_me INTEGER DEFAULT 0,
    outcome      TEXT                    -- Finished / DNF (left, disconnected or disqualified before the flag)
);
"""

RACE_FIELDS = ["series", "sof", "field_size", "qualified", "finished", "incidents", "ir_before", "ir_after",
               "ir_status", "lic", "sr_before", "sr_after", "fastest_time", "fastest_by", "fastest_lic",
               "fastest_sr", "fastest_ir", "fastest_is_me", "outcome"]


def connect(path):
    path = Path(path)
    if str(path) != ":memory:":
        path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    # columns added after the first version
    if "outcome" not in {r[1] for r in conn.execute("PRAGMA table_info(races)")}:
        conn.execute("ALTER TABLE races ADD COLUMN outcome TEXT")
        conn.execute("UPDATE races SET outcome = 'Finished' WHERE finished IS NOT NULL")
    # Older versions saved short track names like "Grand Prix Grand Prix" (the layout twice)
    for sid, track, short in conn.execute("SELECT id, track, track_short FROM sessions").fetchall():
        words = (short or "").split()
        half = len(words) // 2
        if words and len(words) % 2 == 0 and words[:half] == words[half:]:
            conn.execute("UPDATE sessions SET track_short = ? WHERE id = ?", (track.replace(" - ", " "), sid))
    # Test drives report placeholder ratings (iRating 1, "R 0.01"), which older versions saved as real ones.
    conn.execute("UPDATE sessions SET ir_start = NULL, lic_start = NULL, sr_start = NULL WHERE ir_start <= 1")
    conn.commit()
    return conn


def apply_series_names(conn, names):
    """Use the names from SERIES_NAMES for races already saved under a series number."""
    for series_id, name in names.items():
        conn.execute("UPDATE sessions SET series = ? WHERE series_id = ? AND series IS NOT ?", (name, series_id, name))
        conn.execute("UPDATE races SET series = ? WHERE series IS NOT ? AND session_id IN "
                     "(SELECT id FROM sessions WHERE series_id = ?)", (name, name, series_id))
    conn.commit()


def start_session(conn, *, category, session_type, car, track, car_short=None, track_short=None, series=None,
                  series_id=None, subsession_id=None, ir_start=None, lic_start=None, sr_start=None, started_at=None):
    started_at = (started_at or datetime.now()).isoformat(timespec="seconds")
    cur = conn.execute(
        "INSERT INTO sessions (started_at, category, session_type, car, car_short, track, track_short, series,"
        " series_id, subsession_id, ir_start, lic_start, sr_start) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (started_at, category, session_type, car, car_short, track, track_short, series, series_id, subsession_id,
         ir_start, lic_start, sr_start))
    conn.commit()
    return cur.lastrowid


def add_lap(conn, session_id, lap, time, s1, s2, s3, valid, reason=None):
    conn.execute("INSERT INTO laps (session_id, lap, time, s1, s2, s3, valid, reason) VALUES (?,?,?,?,?,?,?,?)",
                 (session_id, lap, time, s1, s2, s3, 1 if valid else 0, reason))
    conn.commit()


def upsert_race(conn, session_id, **fields):
    fields = {k: v for k, v in fields.items() if k in RACE_FIELDS}
    conn.execute("INSERT OR IGNORE INTO races (session_id) VALUES (?)", (session_id,))
    if fields:
        sets = ", ".join(f"{k} = ?" for k in fields)
        conn.execute(f"UPDATE races SET {sets} WHERE session_id = ?", (*fields.values(), session_id))
    conn.commit()


def best_valid_lap(conn, car, track, exclude_session=None):
    row = conn.execute(
        "SELECT MIN(l.time) FROM laps l JOIN sessions s ON s.id = l.session_id"
        " WHERE s.car = ? AND s.track = ? AND l.valid = 1 AND s.id IS NOT ?", (car, track, exclude_session)).fetchone()
    return row[0]


def session_best_lap(conn, session_id):
    return conn.execute("SELECT MIN(time) FROM laps WHERE session_id = ? AND valid = 1", (session_id,)).fetchone()[0]


def confirm_latest_estimate(conn, category, ir, lic, sr):
    """Your real rating has arrived: replace the estimate on your most recent race in this category.

    Returns a dict describing the update, or None if there was nothing to fix.
    """
    row = conn.execute(
        "SELECT r.session_id, r.ir_after, r.ir_before, r.sr_before, r.series, s.car, s.track"
        " FROM races r JOIN sessions s ON s.id = r.session_id"
        " WHERE s.category = ? AND r.ir_status = 'Estimated' AND (r.finished IS NOT NULL OR r.outcome = 'DNF')"
        " ORDER BY s.started_at DESC LIMIT 1", (category,)).fetchone()
    if row is None:
        return None
    if ir == row["ir_before"] and sr == row["sr_before"]:
        return None  # iRacing hasn't processed the race yet; keep the estimate for now
    conn.execute("UPDATE races SET ir_after = ?, sr_after = ?, ir_status = 'Actual' WHERE session_id = ?",
                 (ir, sr, row["session_id"]))
    conn.commit()
    return dict(session_id=row["session_id"], estimate=row["ir_after"], ir=ir, ir_before=row["ir_before"],
                sr=sr, sr_before=row["sr_before"], lic=lic, category=category, series=row["series"],
                car=row["car"], track=row["track"])


def session_summary(conn, session_id):
    """Lap counts, best lap, theoretical best and the sector to work on, for one session."""
    laps = [dict(r) for r in conn.execute("SELECT * FROM laps WHERE session_id = ?", (session_id,))]
    valid = [l for l in laps if l["valid"]]
    out = dict(laps=len(laps), valid=len(valid), best=min((l["time"] for l in valid), default=None),
               theoretical=None, focus=None)
    timed = [l for l in valid if l["s1"] is not None]
    if timed:
        mins = [min(l[k] for l in timed) for k in ("s1", "s2", "s3")]
        out["theoretical"] = round(sum(mins), 3)
        losses = [sum(l[k] for l in timed) / len(timed) - m for k, m in zip(("s1", "s2", "s3"), mins)]
        worst = max(range(3), key=lambda i: losses[i])
        if len(timed) >= 2:
            out["focus"] = (worst + 1, round(losses[worst], 3))
    return out


def load_all(conn):
    """Everything the workbook needs, oldest first."""
    sessions = [dict(r) for r in conn.execute("SELECT * FROM sessions ORDER BY started_at, id")]
    laps = [dict(r) for r in conn.execute("SELECT * FROM laps ORDER BY session_id, lap, id")]
    races = [dict(r) for r in conn.execute(
        "SELECT r.* FROM races r JOIN sessions s ON s.id = r.session_id ORDER BY s.started_at, s.id")]
    return {"sessions": sessions, "laps": laps, "races": races}
