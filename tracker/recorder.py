"""Turns iRacing's live data into sessions, laps and races in the database.

`Recorder.tick()` is called ~60 times a second with a snapshot of the live telemetry (`t`) and the latest
session info (`info`, the parsed YAML iRacing publishes). Keeping it free of the SDK makes it easy to test.
"""
from datetime import datetime

from . import config, db
from .ratings import estimate_irating_change, parse_license, strength_of_field

# Telemetry values read every tick
TELEMETRY = ["SessionTime", "SessionNum", "SessionState", "IsOnTrack", "IsReplayPlaying", "LapDistPct",
             "LapLastLapTime", "PlayerTrackSurface", "OnPitRoad", "PlayerCarMyIncidentCount", "PlayerCarClassPosition"]
# Session-info sections read whenever iRacing updates them
SESSION_INFO = ["WeekendInfo", "SessionInfo", "DriverInfo", "QualifyResultsInfo"]

OFF_TRACK = 0          # PlayerTrackSurface values
NOT_IN_WORLD = -1
RACING, CHECKERED = 4, 5   # SessionState values
SECTOR_BOUNDS = (1 / 3, 2 / 3)
OFFICIAL_TIME_WAIT = 2.5  # seconds to wait for iRacing's own lap time after crossing the line


def fmt_time(sec):
    if sec is None:
        return "-"
    m, s = divmod(sec, 60)
    return f"{int(m)}:{s:06.3f}"


def categorize(weekend_category, car):
    cat = str(weekend_category or "").lower().replace("_", " ")
    name = (car or "").lower()
    if "dirt" in cat:
        return "Dirt Road" if "road" in cat else "Dirt Oval"
    if "oval" in cat:
        return "Oval"
    if "formula" in cat:
        return "Formula"
    if any(w in name for w in config.FORMULA_CAR_WORDS):
        return "Formula"
    return "Sports Car"


def race_mode(wi, drivers, my_idx):
    """"Official", "Career" (iRacing's single-player career mode), "AI" (other races against AI) or None."""
    if str(wi.get("Official", 0)) == "1":
        return "Official"
    text = " ".join(str(v) for k, v in wi.items() if isinstance(v, (str, int))).lower()
    if "career" in text or "career" in str(wi.get("WeekendOptions") or "").lower():
        return "Career"
    if any(d.get("CarIsAI") and d.get("CarIdx") != my_idx for d in drivers or []):
        return "AI"
    return None


def session_label(raw_type, event_type, official=False, mode=None):
    mode = mode or ("Official" if official else None)
    r, e = (raw_type or "").lower(), (event_type or "").lower()
    if "test" in r or "test" in e:
        return "Test Drive"
    if ("time" in r and ("trial" in r or "attack" in r)) or "time trial" in e or "time attack" in e:
        return "Time Attack"
    if "qual" in r:
        base = "Qualify"
    elif any(w in r for w in ("race", "heat", "feature")):
        base = "Race"
    elif "warm" in r:
        base = "Warmup"
    elif "practice" in r:
        base = "Practice"
    else:
        base = (raw_type or "Session").title()
    return f"{mode} {base}" if mode else base


class Recorder:
    def __init__(self, conn, log=print, now=datetime.now, events=None):
        self.conn = conn
        self.log = log
        self.now = now
        self.events = events or (lambda kind, data: None)   # e.g. sends results to Discord
        self.key = None
        self.session = None      # dict describing the current session
        self._reset_lap()
        self.last_pct = None
        self.last_time = None
        self.last_t = {}
        self.last_lap = None     # the most recent finished lap, for the live screen

    # ------------------------------------------------------------------ public
    def live(self):
        """A snapshot of what's happening right now, for the app's live screen."""
        s = self.session
        if not s:
            return None
        t = self.last_t
        lap = None
        if self.lap_start is not None and self.last_time is not None:
            start = self.lap_start
            sectors = []
            for k in (1, 2):
                if k in self.splits:
                    sectors.append(round(self.splits[k] - start, 3))
                    start = self.splits[k]
            inc = 0
            if self.inc_start is not None and t.get("PlayerCarMyIncidentCount") is not None:
                inc = t["PlayerCarMyIncidentCount"] - self.inc_start
            lap = dict(number=s["lap_no"] + (2 if self.pending else 1), elapsed=round(self.last_time - self.lap_start, 3),
                       sectors=sectors, invalid=self._reason(self.flags, inc))
        return dict(session=dict(id=s["id"], type=s["type"], car=s["car"], track=s["track"], category=s["category"],
                                 series=s["series"], is_race=s["is_race"], ir=s["ir"], lic=s["lic"], sr=s["sr"],
                                 laps=s["lap_no"], best=s["best"], record=s["record"],
                                 record_before=s["record_before"]),
                    lap=lap, last_lap=self.last_lap, on_track=bool(t.get("IsOnTrack")),
                    on_pit_road=bool(t.get("OnPitRoad")),
                    pct=round(self.last_pct, 4) if self.last_pct is not None else None)   # how far round the lap

    def tick(self, t, info, info_changed=False):
        """Process one telemetry snapshot. Returns True if anything was saved."""
        if not t or not info or t.get("IsReplayPlaying"):
            return False
        self.last_t = t
        try:
            me = self._me(info)
        except (KeyError, TypeError, StopIteration):
            return False
        saved = False
        key = self._session_key(t, info, me)
        if key != self.key:
            self.close()
            self._open(key, t, info, me)
            saved = True
            info_changed = True
        state = t.get("SessionState")
        if self.session.get("is_race"):
            s = self.session
            if (t.get("PlayerCarClassPosition") or 0) > 0:
                s["live_pos"] = t["PlayerCarClassPosition"]
            if t.get("PlayerCarMyIncidentCount") is not None:
                s["live_inc"] = t["PlayerCarMyIncidentCount"]
            if (state or 0) >= CHECKERED and t.get("IsOnTrack"):
                s["saw_checkered"] = True
            if info_changed or state != s.get("state"):
                saved |= self._update_race(t, info)
        self.session["state"] = state
        saved |= self._track_lap(t)
        return saved

    def close(self):
        """Finish the current session (iRacing closed, or a new session started)."""
        if self.pending:
            self._finish_lap(self.pending, None)
        if self.session:
            s = self.session
            if s.get("is_race"):
                self._wrap_up_race()
            summary = db.session_summary(self.conn, s["id"])
            self.log(f"Session ended: {summary['laps']} laps, best {fmt_time(summary['best'])}")
            race = self.conn.execute("SELECT * FROM races WHERE session_id = ?", (s["id"],)).fetchone()
            base = dict(category=s["category"], type=s["type"], car=s["car"], car_short=s.get("car_short"),
                        track=s["track"])
            if race is not None and race["finished"] is not None:
                self._emit("race", dict(base, **dict(race), my_best=summary["best"]))
            elif race is not None and race["outcome"] == "DNF":
                self._emit("race", dict(base, **dict(race), my_best=summary["best"]))
            elif summary["laps"] >= config.NOTIFY_MIN_LAPS:
                self._emit("session", dict(base, **summary, record_before=s["record_before"]))
        self.key = None
        self.session = None
        self.last_lap = None
        self._reset_lap()
        self.last_pct = None

    def _emit(self, kind, data):
        try:
            self.events(kind, data)
        except Exception as e:  # a notification problem must never stop recording
            self.log(f"Couldn't send {kind} notification ({e})")

    # ------------------------------------------------------------------ session
    @staticmethod
    def _me(info):
        di = info["DriverInfo"]
        idx = di["DriverCarIdx"]
        return next(d for d in di["Drivers"] if d["CarIdx"] == idx)

    @staticmethod
    def _track_names(wi):
        name, cfg = wi.get("TrackDisplayName", "Unknown track"), (wi.get("TrackConfigName") or "").strip()
        short = (wi.get("TrackDisplayShortName") or "").strip() or name
        if cfg and short.lower() == cfg.lower():
            short = name          # some tracks' short name is just the layout ("Grand Prix")
        if cfg and cfg.lower() not in short.lower():
            short = f"{short} {cfg}"
        return (f"{name} - {cfg}" if cfg else name), short

    def _session_key(self, t, info, me):
        wi = info["WeekendInfo"]
        return (wi.get("SessionID"), wi.get("SubSessionID"), t.get("SessionNum"), me.get("CarScreenName"),
                wi.get("TrackID"), wi.get("TrackConfigName"))

    def _current_session_info(self, t, info):
        for s in (info.get("SessionInfo") or {}).get("Sessions") or []:
            if s.get("SessionNum") == t.get("SessionNum"):
                return s
        return {}

    def _open(self, key, t, info, me):
        wi = info["WeekendInfo"]
        cur = self._current_session_info(t, info)
        mode = race_mode(wi, info["DriverInfo"].get("Drivers"), me.get("CarIdx"))
        typ = session_label(cur.get("SessionType"), wi.get("EventType"), mode=mode)
        rated = mode == "Official"     # only official races change your iRating and Safety Rating
        car = me.get("CarScreenName") or "Unknown car"
        track, track_short = self._track_names(wi)
        category = categorize(wi.get("Category"), car)
        lic, sr = parse_license(me.get("LicString"))
        ir = me.get("IRating") or None
        if ir is not None and ir <= 1:
            # test drives report a placeholder (iRating 1, "R 0.01") instead of your real ratings
            ir = lic = sr = None
        series_id = wi.get("SeriesID") or None
        series = config.SERIES_NAMES.get(series_id) or wi.get("SeriesName") or (
            f"{me.get('CarScreenNameShort') or car} series #{series_id}" if series_id else None)

        if ir:
            fixed = db.confirm_latest_estimate(self.conn, category, ir, lic, sr)
            if fixed:
                self.log(f"Real iRating from your last {category} race is in: {fixed['ir']} "
                         f"(estimate was {fixed['estimate']})")
                self._emit("rating", fixed)

        sid = db.start_session(self.conn, category=category, session_type=typ, car=car,
                               car_short=me.get("CarScreenNameShort"), track=track, track_short=track_short,
                               series=series, series_id=series_id, subsession_id=wi.get("SubSessionID"),
                               ir_start=ir, lic_start=lic, sr_start=sr, started_at=self.now())
        self.key = key
        record = db.best_valid_lap(self.conn, car, track, exclude_session=sid)
        self.session = dict(id=sid, type=typ, car=car, car_short=me.get("CarScreenNameShort"), track=track,
                            category=category, ir=ir, lic=lic, sr=sr, series=series, is_race=typ.endswith(" Race") and mode is not None, rated=rated,
                            lap_no=0, result_logged=False, record=record, record_before=record, best=None)
        rating = f" | {lic} {sr:.2f}, iRating {ir}" if lic and sr is not None and ir else ""
        self.log(f"Session started: {typ} | {car} @ {track} [{category}]{rating}")
        if self.session["is_race"]:
            if rated:
                db.upsert_race(self.conn, sid, series=series, ir_before=ir, lic=lic, sr_before=sr, ir_status="Estimated")
            else:
                db.upsert_race(self.conn, sid, series=series)
            if rated and series_id and series_id not in config.SERIES_NAMES:
                self.log(f"  Series number {series_id}: add its name to SERIES_NAMES in tracker/config.py")
        self._reset_lap()
        self.last_pct = None

    # ------------------------------------------------------------------ races
    def _update_race(self, t, info):
        """Fill in grid, field, results and fastest lap for an official race."""
        di = info["DriverInfo"]
        me = self._me(info)
        my_idx = me["CarIdx"]
        my_class = me.get("CarClassID")
        field = [d for d in di["Drivers"] if not d.get("CarIsPaceCar") and not d.get("IsSpectator")
                 and d.get("CarClassID") == my_class and d.get("UserID", 0) != -1]
        by_idx = {d["CarIdx"]: d for d in field}
        fields = dict(sof=strength_of_field([d.get("IRating") for d in field]) if self.session["rated"] else None,
                      field_size=len(field))
        self.session["field"] = [(d["CarIdx"], d.get("IRating") or 1350) for d in field]
        self.session["my_idx"] = my_idx

        # qualifying position (QualifyResultsInfo positions are 0-based)
        for q in ((info.get("QualifyResultsInfo") or {}).get("Results") or []):
            if q.get("CarIdx") == my_idx:
                fields["qualified"] = q.get("ClassPosition", q.get("Position", 0)) + 1
                break

        cur = self._current_session_info(t, info)
        results = [r for r in (cur.get("ResultsPositions") or []) if r.get("CarIdx") in by_idx]
        if results and t.get("SessionState", 0) >= CHECKERED:
            results.sort(key=lambda r: r.get("Position", 999))
            order = {r["CarIdx"]: i + 1 for i, r in enumerate(results)}  # finishing order within your class
            mine = next((r for r in results if r["CarIdx"] == my_idx), None)
            if mine:
                fields["finished"] = order[my_idx]
                fields["outcome"] = "Finished"
                fields["incidents"] = mine.get("Incidents")
                starters = [d for d in field if d["CarIdx"] in order]
                ratings = [d.get("IRating") or 1350 for d in starters]
                positions = [order[d["CarIdx"]] for d in starters]
                me_i = next(i for i, d in enumerate(starters) if d["CarIdx"] == my_idx)
                if self.session["ir"] and self.session["rated"]:
                    fields["ir_after"] = self.session["ir"] + estimate_irating_change(ratings, positions, me_i)
                timed = [r for r in results if (r.get("FastestTime") or 0) > 0]
                if timed:
                    fast = min(timed, key=lambda r: r["FastestTime"])
                    who = by_idx.get(fast["CarIdx"], {})
                    flic, fsr = parse_license(who.get("LicString"))
                    fields.update(fastest_time=fast["FastestTime"], fastest_by=who.get("UserName"),
                                  fastest_lic=flic, fastest_sr=fsr, fastest_ir=who.get("IRating"),
                                  fastest_is_me=1 if fast["CarIdx"] == my_idx else 0)
                if not self.session["result_logged"]:
                    self.session["result_logged"] = True
                    grid = fields.get("qualified")
                    change = (fields.get("ir_after") or 0) - (self.session["ir"] or 0)
                    extra = f" | SoF {fields['sof']} | estimated iRating {change:+d}" if self.session["rated"] else ""
                    self.log(f"{self.session['type']} finished P{fields['finished']}" +
                             (f" (started P{grid})" if grid else "") + extra)
        db.upsert_race(self.conn, self.session["id"], **fields)
        return True

    def _wrap_up_race(self):
        """The race session is over. If iRacing never posted your result (you left right after the flag, or
        didn't finish), fill in what's known: your last live position if you took the flag, otherwise a DNF."""
        s = self.session
        race = self.conn.execute("SELECT * FROM races WHERE session_id = ?", (s["id"],)).fetchone()
        if race is None or race["finished"] is not None:
            return
        if not self.conn.execute("SELECT 1 FROM laps WHERE session_id = ? LIMIT 1", (s["id"],)).fetchone() \
                and not s.get("saw_checkered"):
            return   # never started racing (left during the formation), nothing to record
        fields = dict(incidents=s.get("live_inc"))
        if s.get("saw_checkered") and s.get("live_pos"):
            fields.update(finished=s["live_pos"], outcome="Finished")
            pos = s["live_pos"]
            self.log(f"Race finished P{pos} (iRacing hadn't posted the full results yet)")
        else:
            fields["outcome"] = "DNF"
            pos = len(s.get("field") or []) or None
            self.log("Race not finished (left, disconnected or disqualified before the flag): recorded as DNF")
        field, me = s.get("field") or [], s.get("my_idx")
        if s["ir"] and s["rated"] and pos and me is not None and any(idx == me for idx, _ in field):
            ratings = [ir for _, ir in field]
            me_i = next(i for i, (idx, _) in enumerate(field) if idx == me)
            # only your own position matters to the formula; give everyone else the remaining places
            others = iter(p for p in range(1, len(field) + 1) if p != pos)
            positions = [pos if i == me_i else next(others) for i in range(len(field))]
            fields["ir_after"] = s["ir"] + estimate_irating_change(ratings, positions, me_i)
        db.upsert_race(self.conn, s["id"], **fields)

    # ------------------------------------------------------------------ laps
    def _reset_lap(self):
        self.lap_start = None     # session time the current lap started (None = not on a timed lap)
        self.splits = {}
        self.flags = set()
        self.inc_start = None
        self.pending = None       # finished lap waiting for iRacing's official time

    def _track_lap(self, t):
        saved = False
        now = t.get("SessionTime") or 0.0
        if self.pending and (self._official_time_ready(t) or now - self.pending["end"] > OFFICIAL_TIME_WAIT):
            saved |= self._finish_lap(self.pending, t)
            self.pending = None

        pct = t.get("LapDistPct")
        if not t.get("IsOnTrack") or pct is None or pct < 0 or t.get("PlayerTrackSurface") == NOT_IN_WORLD:
            self.lap_start = None     # left the car, reset or towed: this lap can't be timed
            self.last_pct = None
            return saved

        if t.get("PlayerTrackSurface") == OFF_TRACK:
            self.flags.add("off")
        if t.get("OnPitRoad"):
            self.flags.add("pit")

        if self.last_pct is not None:
            d = pct - self.last_pct
            if d < -0.5:                                   # crossed the start/finish line
                frac = (1 - self.last_pct) / ((1 - self.last_pct) + pct)
                cross = self.last_time + frac * (now - self.last_time)
                if self.lap_start is not None:
                    self.pending = dict(start=self.lap_start, end=cross, splits=dict(self.splits),
                                        flags=set(self.flags), inc_start=self.inc_start,
                                        official_before=t.get("LapLastLapTime"))
                # in a race, laps only count once the green flag is out (not pace/parade laps)
                racing = not self.session["is_race"] or (t.get("SessionState") or 0) >= RACING
                self.lap_start = cross if racing else None
                self.splits, self.flags = {}, set()
                self.inc_start = t.get("PlayerCarMyIncidentCount")
                if t.get("OnPitRoad"):
                    self.flags.add("pit")
            elif 0 < d < 0.5:
                for k, b in enumerate(SECTOR_BOUNDS, start=1):
                    if self.last_pct < b <= pct and self.lap_start is not None:
                        self.splits[k] = self.last_time + (b - self.last_pct) / d * (now - self.last_time)
            elif d >= 0.5:                                 # jumped forward (reset to pits, tow): untimed
                self.lap_start = None
        self.last_pct, self.last_time = pct, now
        return saved

    @staticmethod
    def _reason(flags, incidents):
        """Why a lap is invalid (None if it's clean)."""
        if "pit" in flags:
            return "Pit lane"
        if incidents >= 4:
            return "Contact"
        if incidents >= 2:
            return "Loss of control"
        if "off" in flags or incidents >= 1:
            return "Off track"
        return None

    def _official_time_ready(self, t):
        v = t.get("LapLastLapTime")
        return v is not None and v > 0 and v != self.pending["official_before"]

    def _finish_lap(self, p, t):
        measured = p["end"] - p["start"]
        official = t.get("LapLastLapTime") if t else None
        lap_time = official if (official and official > 0 and official != p["official_before"]
                                and abs(official - measured) < 1.0) else measured
        if lap_time <= 0:
            return False
        s1 = s2 = s3 = None
        if 1 in p["splits"] and 2 in p["splits"]:
            a, b = p["splits"][1] - p["start"], p["splits"][2] - p["splits"][1]
            c = lap_time - a - b
            if min(a, b, c) > 0:
                s1, s2, s3 = round(a, 3), round(b, 3), round(c, 3)

        inc = 0
        if t is not None and p["inc_start"] is not None and t.get("PlayerCarMyIncidentCount") is not None:
            inc = t["PlayerCarMyIncidentCount"] - p["inc_start"]
        reason = self._reason(p["flags"], inc)
        valid = reason is None

        s = self.session
        s["lap_no"] += 1
        db.add_lap(self.conn, s["id"], s["lap_no"], round(lap_time, 3), s1, s2, s3, valid, reason)

        note = ""
        prev_best, prev_record = s["best"], s["record"]
        if valid:
            if s["record"] is None or lap_time < s["record"]:
                note = "  *** NEW RECORD ***" if s["record"] is not None else "  * first record for this car + track"
                s["record"] = lap_time
            elif s["best"] is None or lap_time < s["best"]:
                note = "  + session best"
            if s["best"] is None or lap_time < s["best"]:
                s["best"] = lap_time
        self.last_lap = dict(number=s["lap_no"], time=round(lap_time, 3), sectors=[s1, s2, s3], valid=valid,
                             reason=reason, prev_best=prev_best, prev_record=prev_record,
                             new_record=valid and prev_record is not None and lap_time < prev_record,
                             session_best=valid and (prev_best is None or lap_time < prev_best))
        sectors = f"  S1 {s1:.3f}  S2 {s2:.3f}  S3 {s3:.3f}" if s1 is not None else ""
        status = "valid" if valid else f"INVALID ({reason})"
        self.log(f"Lap {s['lap_no']:>3}  {fmt_time(lap_time)}{sectors}  {status}{note}")
        return True
