"""Made-up sessions for previewing the app and the workbook: `py -m tracker --demo`."""
import math
import random
from datetime import datetime

from . import db

CAT7, CLIO, VEE, GT3, MX5 = ("Caterham Academy", "Renault Clio Cup", "Formula Vee", "Porsche 911 GT3 Cup (992)",
                             "Global Mazda MX-5 Cup")
LMS, DSS, PRO2 = "Late Model Stock", "Dirt Street Stock", "Pro 2 Lite"
LRP, SPA, SUM, WGB = ("Lime Rock Park - Full", "Spa-Francorchamps - Grand Prix", "Summit Point Raceway - Main",
                      "Watkins Glen - Boot")
LAN, USA, WHP = "Lanier National Speedway", "USA International Speedway - Dirt", "Wild Horse Pass - Short"
SHORT = {CAT7: "Caterham", CLIO: "Clio Cup", VEE: "Formula Vee", GT3: "911 GT3 Cup", MX5: "MX-5 Cup",
         LMS: "Late Model", DSS: "Street Stock", PRO2: "Pro 2 Lite",
         LRP: "Lime Rock", SPA: "Spa", SUM: "Summit Point", WGB: "Watkins Glen Boot",
         LAN: "Lanier", USA: "USA Dirt", WHP: "Wild Horse Pass"}
SPLITS = {LRP: [0.36, 0.33, 0.31], SPA: [0.29, 0.42, 0.29], SUM: [0.33, 0.35, 0.32], WGB: [0.30, 0.36, 0.34],
          LAN: [0.34, 0.33, 0.33], USA: [0.33, 0.34, 0.33], WHP: [0.31, 0.36, 0.33]}
CATEGORY = {CAT7: "Sports Car", CLIO: "Sports Car", GT3: "Sports Car", MX5: "Sports Car", VEE: "Formula",
            LMS: "Oval", DSS: "Dirt Oval", PRO2: "Dirt Road"}
RATING = {"Sports Car": (636, "D", 2.71), "Formula": (1250, "R", 2.62), "Oval": (1350, "D", 3.05),
          "Dirt Oval": (1350, "R", 2.48), "Dirt Road": (1350, "R", 2.50)}
SERIES = {VEE: "Rookie Formula Vee", DSS: "Rookie Dirt Street Stock"}
CAREER = "Sports Car Ladder: MX-5 Rookie Championship"
CAREER_RACES = [dict(field_size=20, qualified=4, finished=2, incidents=2, fastest_time=59.402, fastest_by="AI driver",
                     fastest_is_me=0),
                dict(field_size=20, qualified=1, finished=1, incidents=0, fastest_time=78.311, fastest_by="You",
                     fastest_is_me=1)]
SESSIONS = [  # start time, type, car, track, laps, starting pace (s), seconds gained over the session
    (datetime(2026, 11, 3, 19, 0), "Test Drive", CAT7, LRP, 50, 62.4, 1.6),
    (datetime(2026, 11, 5, 20, 0), "Test Drive", CLIO, SPA, 25, 174.8, 3.2),
    (datetime(2026, 11, 7, 21, 0), "Official Qualify", VEE, SUM, 3, 88.4, 0.2),
    (datetime(2026, 11, 7, 21, 10), "Official Race", VEE, SUM, 16, 88.6, 0.7),
    (datetime(2026, 11, 9, 18, 0), "Time Attack", GT3, WGB, 8, 114.6, 1.4),
    (datetime(2026, 11, 10, 19, 0), "Test Drive", MX5, LRP, 15, 60.1, 1.0),
    (datetime(2026, 11, 11, 19, 30), "Test Drive", CAT7, LRP, 18, 61.2, 0.9),
    (datetime(2026, 11, 12, 20, 0), "Test Drive", CAT7, SUM, 14, 79.6, 1.2),
    (datetime(2026, 11, 13, 19, 0), "Test Drive", LMS, LAN, 30, 17.9, 0.4),
    (datetime(2026, 11, 14, 20, 0), "Official Race", DSS, USA, 20, 21.6, 0.5),
    (datetime(2026, 11, 15, 18, 30), "Test Drive", PRO2, WHP, 12, 52.4, 1.1),
    (datetime(2026, 12, 6, 19, 0), "Career Practice", MX5, LRP, 6, 60.3, 0.4),
    (datetime(2026, 12, 6, 19, 20), "Career Qualify", MX5, LRP, 2, 59.6, 0.1),
    (datetime(2026, 12, 6, 19, 30), "Career Race", MX5, LRP, 12, 59.9, 0.3),
    (datetime(2026, 12, 7, 18, 0), "Career Race", MX5, SUM, 10, 78.8, 0.3),
]
RACES = {  # results for the official races above
    VEE: dict(sof=1214, field_size=18, qualified=11, finished=7, incidents=2, ir_before=1250, ir_after=1281,
              sr_before=2.62, sr_after=2.74, fastest_time=87.104, fastest_by="D. Ferreira", fastest_lic="D",
              fastest_sr=3.31, fastest_ir=1588, fastest_is_me=0),
    DSS: dict(sof=1180, field_size=16, qualified=6, finished=3, incidents=4, ir_before=1350, ir_after=1392,
              sr_before=2.48, sr_after=2.55, fastest_time=20.987, fastest_by="J. Ortega", fastest_lic="R",
              fastest_sr=2.91, fastest_ir=1460, fastest_is_me=0),
}


def fill(conn):
    rng = random.Random(7)
    career_results = iter(CAREER_RACES)
    for started, typ, car, trk, n, base, gain in SESSIONS:
        cat = CATEGORY[car]
        ir, lic, sr = RATING[cat]
        career = typ.startswith("Career")
        sid = db.start_session(conn, category=cat, session_type=typ, car=car, car_short=SHORT[car], track=trk,
                               track_short=SHORT[trk], series=CAREER if career else SERIES.get(car),
                               ir_start=ir, lic_start=lic, sr_start=sr, started_at=started)
        scale = base / 97.0
        for lap in range(1, n + 1):
            t = base - gain * (1 - math.exp(-lap / max(n / 3, 1))) + rng.gauss(0, 0.25 * scale)
            if rng.random() < 0.12:
                t += rng.uniform(0.8, 2.0) * scale
            if typ.endswith("Race") and lap == 1:
                t += 3.2 * scale
            reason = None
            if rng.random() < 0.12 and lap > 1:
                reason = rng.choice(["Off track", "Loss of control", "Contact"])
            secs = [round(t * p + rng.gauss(0, 0.08 * scale), 3) for p in SPLITS[trk]]
            db.add_lap(conn, sid, lap, round(sum(secs), 3), *secs, reason is None, reason)
        if typ == "Career Race":
            db.upsert_race(conn, sid, series=CAREER, outcome="Finished", **next(career_results))
        if typ == "Official Race":
            db.upsert_race(conn, sid, series=SERIES[car], ir_status="Actual", lic=lic, outcome="Finished", **RACES[car])
