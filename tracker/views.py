"""Turns the database into the data each page of the app shows. Everything here returns plain dicts and lists,
which are sent to the app window as JSON."""
from collections import defaultdict
from datetime import datetime
from statistics import mean, pstdev

from . import config, db

MAIN_CATEGORIES = ["Sports Car", "Formula", "Oval", "Dirt Road", "Dirt Oval"]   # iRacing's five license categories


# ---------------------------------------------------------------------------- helpers
class Data:
    """Everything in the database, indexed for quick lookups."""

    def __init__(self, raw):
        self.sessions = raw["sessions"]
        self.by_id = {s["id"]: s for s in self.sessions}
        self.laps = defaultdict(list)
        for lap in raw["laps"]:
            self.laps[lap["session_id"]].append(lap)
        self.races = {r["session_id"]: r for r in raw["races"]}
        self.records, self.record_lap, self.broken = self._records()

    def _records(self):
        """Best valid lap for every car + track, which lap set it, and how many sessions beat the record that
        stood before them (a first visit sets a record but doesn't break one)."""
        best, lap_of, broken = {}, {}, defaultdict(int)
        for s in self.sessions:
            key = (s["car"], s["track"])
            before = best.get(key)
            for lap in self.laps[s["id"]]:
                if lap["valid"] and (key not in best or lap["time"] < best[key]):
                    best[key], lap_of[key] = lap["time"], lap["id"]
            if before is not None and best[key] < before:
                broken[key] += 1
        return best, lap_of, broken


def load(conn):
    return Data(db.load_all(conn))


def day(iso):
    return iso[:10]


def stats(laps):
    """Lap counts, best, theoretical best, average, consistency and the sector to work on."""
    valid = [l for l in laps if l["valid"]]
    out = dict(laps=len(laps), valid=len(valid), valid_pct=(len(valid) / len(laps)) if laps else None,
               best=min((l["time"] for l in valid), default=None), theoretical=None, average=None,
               consistency=None, focus=None, sector_loss=None, best_sectors=None)
    if valid:
        times = [l["time"] for l in valid]
        out["average"] = round(mean(times), 3)
        out["consistency"] = round(pstdev(times), 3) if len(times) > 1 else None
    timed = [l for l in valid if l["s1"] is not None]
    if timed:
        mins = [min(l[k] for l in timed) for k in ("s1", "s2", "s3")]
        out["best_sectors"] = mins
        out["theoretical"] = round(sum(mins), 3)
        losses = [round(mean(l[k] for l in timed) - m, 3) for k, m in zip(("s1", "s2", "s3"), mins)]
        out["sector_loss"] = losses
        if len(timed) >= 2:
            worst = max(range(3), key=lambda i: losses[i])
            out["focus"] = dict(sector=worst + 1, loss=losses[worst])
    return out


def session_row(d, s):
    st = stats(d.laps[s["id"]])
    key = (s["car"], s["track"])
    holds_record = any(l["id"] == d.record_lap.get(key) for l in d.laps[s["id"]])
    race = d.races.get(s["id"])
    return dict(id=s["id"], started_at=s["started_at"], date=day(s["started_at"]), type=s["session_type"],
                category=s["category"], car=s["car"], car_short=s["car_short"] or s["car"], track=s["track"],
                track_short=s["track_short"] or s["track"], series=s["series"], holds_record=holds_record,
                finished=race["finished"] if race else None, outcome=race["outcome"] if race else None, **st)


def ratings(d):
    """Current license, iRating and SR for each category, plus the iRating history for the charts."""
    cur, history = {}, defaultdict(list)
    for s in d.sessions:
        cat = s["category"]
        if s["ir_start"]:
            cur[cat] = dict(ir=s["ir_start"], lic=s["lic_start"], sr=s["sr_start"])
            history[cat].append(dict(date=day(s["started_at"]), value=s["ir_start"]))
        r = d.races.get(s["id"])
        if r and r["finished"] is not None and r["ir_after"]:
            cur[cat] = dict(ir=r["ir_after"], lic=r["lic"] or cur.get(cat, {}).get("lic"),
                            sr=r["sr_after"] if r["sr_after"] is not None else cur.get(cat, {}).get("sr"),
                            estimated=r["ir_status"] != "Actual")
            history[cat].append(dict(date=day(s["started_at"]), value=r["ir_after"], race=True))
    # collapse repeated values on the same day so the chart shows changes, not every session
    for cat, pts in history.items():
        slim = []
        for p in pts:
            if slim and slim[-1]["value"] == p["value"]:
                continue
            slim.append(p)
        history[cat] = slim
    return cur, history


def race_kind(s):
    """"Official", "Career" or "AI" for a race session (from its type, e.g. "Career Race")."""
    return s["session_type"].split(" ")[0] if s["session_type"].split(" ")[0] in ("Career", "AI") else "Official"


def race_rows(d, series=None, kind="Official"):
    """Your races of one kind (None = every kind), oldest first."""
    rows = []
    for s in d.sessions:
        r = d.races.get(s["id"])
        if not r or (series is not None and (r["series"] or s["series"]) != series):
            continue
        if kind is not None and race_kind(s) != kind:
            continue
        best = stats(d.laps[s["id"]])["best"]
        rows.append(dict(id=s["id"], kind=race_kind(s), date=day(s["started_at"]), series=r["series"] or s["series"] or "Unknown series",
                         category=s["category"], car=s["car"], track=s["track"], track_short=s["track_short"],
                         sof=r["sof"], field_size=r["field_size"], qualified=r["qualified"], finished=r["finished"],
                         outcome=r["outcome"], done=r["finished"] is not None or r["outcome"] == "DNF",
                         gained=(r["qualified"] - r["finished"]) if r["qualified"] and r["finished"] else None,
                         incidents=r["incidents"], ir_before=r["ir_before"], ir_after=r["ir_after"],
                         ir_change=(r["ir_after"] - r["ir_before"]) if r["ir_after"] and r["ir_before"] else None,
                         ir_status=r["ir_status"], lic=r["lic"], sr_before=r["sr_before"], sr_after=r["sr_after"],
                         my_best=best, fastest_time=r["fastest_time"], fastest_by=r["fastest_by"],
                         fastest_lic=r["fastest_lic"], fastest_sr=r["fastest_sr"], fastest_ir=r["fastest_ir"],
                         fastest_is_me=bool(r["fastest_is_me"]),
                         gap=round(best - r["fastest_time"], 3) if best and r["fastest_time"] else None))
    return rows


def _avg(values):
    values = [v for v in values if v is not None]
    return round(mean(values), 1) if values else None


# ---------------------------------------------------------------------------- pages
def dashboard(d):
    cur, history = ratings(d)
    races = race_rows(d)
    cats = [c for c in MAIN_CATEGORIES] + sorted({s["category"] for s in d.sessions} - set(MAIN_CATEGORIES))
    cards = []
    for cat in cats:
        rr = [r for r in races if r["category"] == cat and r["done"]]
        if cat not in MAIN_CATEGORIES and cat not in cur and not rr:
            continue
        c = cur.get(cat, {})
        cards.append(dict(category=cat, ir=c.get("ir"), lic=c.get("lic"), sr=c.get("sr"),
                          estimated=c.get("estimated", False), races=len(rr),
                          avg_finish=_avg(r["finished"] for r in rr), avg_incidents=_avg(r["incidents"] for r in rr)))
    all_laps = [l for s in d.sessions for l in d.laps[s["id"]]]
    valid = sum(1 for l in all_laps if l["valid"])
    rows = [session_row(d, s) for s in d.sessions]
    per_day = defaultdict(lambda: defaultdict(int))
    for s in d.sessions:
        per_day[day(s["started_at"])][s["category"]] += len(d.laps[s["id"]])
    days = sorted(per_day)[-config.DASHBOARD_CHART_ITEMS:]
    n = config.DASHBOARD_CHART_ITEMS
    return dict(
        ratings=cards,
        totals=dict(laps=len(all_laps), valid_pct=(valid / len(all_laps)) if all_laps else None,
                    sessions=len(d.sessions), records_broken=sum(d.broken.values()), combos=len(d.records),
                    practice=sum(1 for s in d.sessions if s["session_type"] in ("Test Drive", "Time Attack")),
                    races=len([r for r in races if r["done"]])),
        recent=list(reversed(rows))[:8],
        ir_history={k: v for k, v in history.items()},
        laps_per_day=[dict(date=dd, **per_day[dd]) for dd in days],
        valid_by_session=[dict(id=r["id"], date=r["date"], car=r["car_short"], category=r["category"],
                               valid_pct=r["valid_pct"]) for r in rows if r["laps"]][-n:],
        race_gaps=[dict(date=r["date"], series=r["series"], gap=r["gap"]) for r in races if r["gap"] is not None][-n:],
    )


def sessions(d):
    return list(reversed([session_row(d, s) for s in d.sessions]))


def session(d, sid):
    s = d.by_id.get(sid)
    if not s:
        return None
    row = session_row(d, s)
    laps = d.laps[sid]
    key = (s["car"], s["track"])
    best = row["best"]
    bs = row["best_sectors"] or [None, None, None]
    out_laps = []
    for l in laps:
        out_laps.append(dict(lap=l["lap"], time=l["time"], sectors=[l["s1"], l["s2"], l["s3"]], valid=bool(l["valid"]),
                             reason=l["reason"], record=l["id"] == d.record_lap.get(key),
                             fastest=bool(l["valid"]) and l["time"] == best,
                             best_sector=[bool(l["valid"]) and v is not None and v == b for v, b in
                                          zip((l["s1"], l["s2"], l["s3"]), bs)],
                             gap=round(l["time"] - best, 3) if best is not None else None))
    race = next((r for r in race_rows(d, kind=None) if r["id"] == sid), None)
    return dict(session=row, laps=out_laps, race=race, record=d.records.get(key),
                rating=dict(ir=s["ir_start"], lic=s["lic_start"], sr=s["sr_start"]))


def laps_by_car(d):
    """For the Laps page: one column per session, grouped by car (in the order you first drove them)."""
    first_seen = {}
    for s in d.sessions:
        first_seen.setdefault(s["car"], s["started_at"])
    ordered = sorted(d.sessions, key=lambda s: (first_seen[s["car"]], s["started_at"]))
    cols = []
    for s in ordered:
        if not d.laps[s["id"]]:
            continue
        detail = session(d, s["id"])
        cols.append(dict(session=detail["session"], laps=detail["laps"]))
    return cols


RACE_MODES = ("Official", "Career", "AI")


def is_practice(s):
    """Test drives, time attacks and other sessions on your own (not official, career or AI race weekends)."""
    return s["session_type"].split(" ")[0] not in RACE_MODES


def official_events(d, mode="Official"):
    """Sessions of one mode grouped into race events (practice → qualify → race with the same car at the same
    track, within a couple of hours), newest first."""
    events = []
    for s in d.sessions:
        if s["session_type"].split(" ")[0] != mode:
            continue
        start = datetime.fromisoformat(s["started_at"])
        ev = events[-1] if events else None
        if (ev is None or ev["car"] != s["car"] or ev["track"] != s["track"] or ev["has_race"]
                or (start - ev["last"]).total_seconds() > 2 * 3600):
            ev = dict(car=s["car"], track=s["track"], last=start, has_race=False, ids=[])
            events.append(ev)
        ev["ids"].append(s["id"])
        ev["last"] = start
        ev["has_race"] = ev["has_race"] or s["session_type"] == f"{mode} Race"
    races = {r["id"]: r for r in race_rows(d, kind=None)}
    out = []
    for ev in reversed(events):
        sessions = [session(d, i) for i in ev["ids"]]
        race = next((races[i] for i in ev["ids"] if i in races), None)
        first = sessions[0]["session"]
        out.append(dict(car=ev["car"], car_short=first["car_short"], track=ev["track"], track_short=first["track_short"],
                        category=first["category"], series=race["series"] if race else first["series"],
                        date=first["date"], race=race, mode=mode,
                        sessions=[dict(session=x["session"], laps=x["laps"]) for x in sessions]))
    return out


def tracks(d):
    by_track = defaultdict(list)
    for s in d.sessions:
        by_track[s["track"]].append(s)
    out = []
    for trk, ss in by_track.items():
        laps = [l for s in ss for l in d.laps[s["id"]]]
        recs = [(t, car) for (car, tr), t in d.records.items() if tr == trk]
        best = min(recs) if recs else (None, None)
        out.append(dict(track=trk, track_short=ss[0]["track_short"] or trk, cars=len({s["car"] for s in ss}),
                        sessions=len(ss), laps=len(laps), best=best[0], best_car=best[1],
                        last_visit=day(max(s["started_at"] for s in ss))))
    return sorted(out, key=lambda t: t["last_visit"], reverse=True)


def track(d, trk):
    ss = [s for s in d.sessions if s["track"] == trk]
    if not ss:
        return None
    laps = [l for s in ss for l in d.laps[s["id"]]]
    valid = sum(1 for l in laps if l["valid"])
    cars = []
    for car in {s["car"] for s in ss}:
        cs = [s for s in ss if s["car"] == car]
        clap = [l for s in cs for l in d.laps[s["id"]]]
        st = stats(clap)
        rows = [session_row(d, s) for s in cs]
        bests = [r["best"] for r in rows if r["best"] is not None]
        series, window = [], []
        for s in cs:
            for l in d.laps[s["id"]]:
                if l["valid"]:
                    window = (window + [l["time"]])[-5:]
                    series.append(dict(date=day(s["started_at"]), time=l["time"], avg=round(mean(window), 3)))
        cars.append(dict(car=car, car_short=cs[0]["car_short"] or car, category=cs[0]["category"],
                         record=d.records.get((car, trk)), broken=d.broken.get((car, trk), 0),
                         improvement=round(bests[0] - min(bests), 3) if len(bests) > 1 else None,
                         sessions=list(reversed(rows)), lap_series=series, **st))
    cars.sort(key=lambda c: (c["record"] is None, c["record"] or 0))
    recs = [c for c in cars if c["record"] is not None]
    return dict(track=trk, track_short=ss[0]["track_short"] or trk,
                totals=dict(best=recs[0]["record"] if recs else None, best_car=recs[0]["car"] if recs else None,
                            cars=len(cars), laps=len(laps), valid_pct=(valid / len(laps)) if laps else None,
                            sessions=len(ss), last_visit=day(max(s["started_at"] for s in ss))),
                cars=cars)


def series_list(d):
    by = defaultdict(list)
    for r in race_rows(d):
        by[r["series"]].append(r)
    out = []
    for name, rr in by.items():
        done = [r for r in rr if r["done"]]
        out.append(dict(series=name, category=rr[0]["category"], races=len(done),
                        best_finish=min((r["finished"] for r in done if r["finished"]), default=None),
                        ir_change=sum(r["ir_change"] or 0 for r in done), last=rr[-1]["date"]))
    return sorted(out, key=lambda s: s["last"], reverse=True)


def series(d, name):
    rr = race_rows(d, series=name)
    if not rr:
        return None
    done = [r for r in rr if r["done"]]
    return dict(series=name, category=rr[0]["category"], races=list(reversed(rr)),
                totals=dict(races=len(done), best_finish=min((r["finished"] for r in done if r["finished"]), default=None),
                            avg_finish=_avg(r["finished"] for r in done), avg_sof=_avg(r["sof"] for r in done),
                            ir_change=sum(r["ir_change"] or 0 for r in done),
                            avg_incidents=_avg(r["incidents"] for r in done)))


def records(d):
    out = []
    for (car, trk), t in d.records.items():
        ss = [s for s in d.sessions if s["car"] == car and s["track"] == trk]
        st = stats([l for s in ss for l in d.laps[s["id"]]])
        set_in = next(s for s in ss if any(l["id"] == d.record_lap[(car, trk)] for l in d.laps[s["id"]]))
        out.append(dict(car=car, car_short=ss[0]["car_short"] or car, track=trk, track_short=ss[0]["track_short"] or trk,
                        category=ss[0]["category"], record=t, date=day(set_in["started_at"]), session_id=set_in["id"],
                        theoretical=st["theoretical"], laps=st["laps"], broken=d.broken.get((car, trk), 0)))
    return sorted(out, key=lambda r: r["date"], reverse=True)


def career(d):
    """Career totals, stats per category, iRating history and milestones."""
    races = [r for r in race_rows(d) if r["done"]]
    cur, history = ratings(d)
    present = {s["category"] for s in d.sessions}
    cats = MAIN_CATEGORIES + sorted(present - set(MAIN_CATEGORIES))
    rows = []
    for cat in cats:
        rr = [r for r in races if r["category"] == cat]
        fin = [r["finished"] for r in rr if r["finished"]]
        ss = [s for s in d.sessions if s["category"] == cat]
        c = cur.get(cat, {})
        rows.append(dict(
            category=cat, sessions=len(ss), laps=sum(len(d.laps[s["id"]]) for s in ss), starts=len(rr),
            wins=sum(f == 1 for f in fin), podiums=sum(f <= 3 for f in fin), top5=sum(f <= 5 for f in fin),
            poles=sum(r["qualified"] == 1 for r in rr), dnfs=sum(r["outcome"] == "DNF" for r in rr),
            avg_start=_avg(r["qualified"] for r in rr), avg_finish=_avg(fin), avg_incidents=_avg(r["incidents"] for r in rr),
            ir=c.get("ir"), lic=c.get("lic"), sr=c.get("sr"),
            peak_ir=max((p["value"] for p in history.get(cat, [])), default=None),
            ir_change=sum(r["ir_change"] or 0 for r in rr)))
    keys = ("sessions", "laps", "starts", "wins", "podiums", "top5", "poles", "dnfs")
    totals = {k: sum(r[k] for r in rows) for k in keys}

    milestones = []

    def add(when, title, detail):
        milestones.append(dict(date=when, title=title, detail=detail))

    if d.sessions:
        s = d.sessions[0]
        add(day(s["started_at"]), "First session", f'{s["car"]} at {s["track"]}')
    for cat in cats:
        ss = [s for s in d.sessions if s["category"] == cat]
        if ss and cat != (d.sessions[0]["category"] if d.sessions else None):
            add(day(ss[0]["started_at"]), f"First {cat} session", f'{ss[0]["car"]} at {ss[0]["track"]}')
    if races:
        add(races[0]["date"], "First official race", f'{races[0]["series"]} at {races[0]["track"]}')
    for limit, title in ((10, "First top 10"), (5, "First top 5"), (3, "First podium"), (1, "First win")):
        r = next((r for r in races if r["finished"] and r["finished"] <= limit), None)
        if r:
            add(r["date"], title, f'P{r["finished"]} in {r["series"]} at {r["track"]}')
    for cat, pts in history.items():
        if len(pts) > 1:
            best = max(pts, key=lambda p: p["value"])
            add(best["date"], f"Peak {cat} iRating", f'{best["value"]:,}')
    milestones.sort(key=lambda m: m["date"], reverse=True)
    return dict(categories=rows, totals=totals, ir_history=history, milestones=milestones)


def _results(rr):
    fin = [r["finished"] for r in rr if r["finished"]]
    return dict(starts=len(rr), wins=sum(f == 1 for f in fin), podiums=sum(f <= 3 for f in fin),
                top5=sum(f <= 5 for f in fin), poles=sum(r["qualified"] == 1 for r in rr),
                dnfs=sum(r["outcome"] == "DNF" for r in rr), avg_start=_avg(r["qualified"] for r in rr),
                avg_finish=_avg(fin), avg_incidents=_avg(r["incidents"] for r in rr))


def career_mode(d):
    """iRacing's single-player Career Mode (and other races against AI): results per championship, and every
    race weekend in its own box."""
    out = {}
    for mode in ("Career", "AI"):
        rr = [r for r in race_rows(d, kind=mode) if r["done"]]
        by = defaultdict(list)
        for r in rr:
            by[r["series"]].append(r)
        champs = [dict(series=name, category=x[0]["category"], car=x[0]["car"], last=x[-1]["date"],
                       best_finish=min((r["finished"] for r in x if r["finished"]), default=None), **_results(x))
                  for name, x in by.items()]
        champs.sort(key=lambda c: c["last"], reverse=True)
        out[mode.lower()] = dict(totals=_results(rr), championships=champs, events=official_events(d, mode))
    return out


def everything(conn):
    """All the history pages at once (the app caches this and asks again only when something changes)."""
    d = load(conn)
    return dict(dashboard=dashboard(d), sessions=sessions(d), tracks=tracks(d), series=series_list(d),
                records=records(d), career=career(d), career_mode=career_mode(d), generated=datetime.now().isoformat(timespec="seconds"))
