"""Made-up sessions for previewing the workbook: `py -m tracker --demo`."""
import math
import random
from datetime import datetime

from . import db

CAT7, CLIO, VEE, GT3, MX5 = ("Caterham Academy", "Renault Clio Cup", "Formula Vee", "Porsche 911 GT3 Cup (992)",
                             "Global Mazda MX-5 Cup")
LRP, SPA, SUM, WGB = ("Lime Rock Park - Full", "Spa-Francorchamps - Grand Prix", "Summit Point Raceway - Main",
                      "Watkins Glen - Boot")
SHORT = {CAT7: "Caterham", CLIO: "Clio Cup", VEE: "Formula Vee", GT3: "911 GT3 Cup", MX5: "MX-5 Cup",
         LRP: "Lime Rock", SPA: "Spa", SUM: "Summit Point", WGB: "Watkins Glen Boot"}
SPLITS = {LRP: [0.36, 0.33, 0.31], SPA: [0.29, 0.42, 0.29], SUM: [0.33, 0.35, 0.32], WGB: [0.30, 0.36, 0.34]}
CATEGORY = {CAT7: "Sports Car", CLIO: "Sports Car", GT3: "Sports Car", MX5: "Sports Car", VEE: "Formula"}
RATING = {"Sports Car": (636, "D", 2.71), "Formula": (1250, "R", 2.62)}
SESSIONS = [  # start time, type, car, track, laps, starting pace (s), seconds gained over the session
    (datetime(2026, 11, 3, 19, 0), "Test Drive", CAT7, LRP, 50, 62.4, 1.6),
    (datetime(2026, 11, 5, 20, 0), "Test Drive", CLIO, SPA, 25, 174.8, 3.2),
    (datetime(2026, 11, 7, 21, 0), "Official Qualify", VEE, SUM, 3, 88.4, 0.2),
    (datetime(2026, 11, 7, 21, 10), "Official Race", VEE, SUM, 16, 88.6, 0.7),
    (datetime(2026, 11, 9, 18, 0), "Time Attack", GT3, WGB, 8, 114.6, 1.4),
    (datetime(2026, 11, 10, 19, 0), "Test Drive", MX5, LRP, 15, 60.1, 1.0),
    (datetime(2026, 11, 11, 19, 30), "Test Drive", CAT7, LRP, 18, 61.2, 0.9),
    (datetime(2026, 11, 12, 20, 0), "Test Drive", CAT7, SUM, 14, 79.6, 1.2),
]


def fill(conn):
    rng = random.Random(7)
    for started, typ, car, trk, n, base, gain in SESSIONS:
        cat = CATEGORY[car]
        ir, lic, sr = RATING[cat]
        sid = db.start_session(conn, category=cat, session_type=typ, car=car, car_short=SHORT[car], track=trk,
                               track_short=SHORT[trk], series="Rookie Formula Vee" if car == VEE else None,
                               ir_start=ir, lic_start=lic, sr_start=sr, started_at=started)
        scale = base / 97.0
        for lap in range(1, n + 1):
            t = base - gain * (1 - math.exp(-lap / max(n / 3, 1))) + rng.gauss(0, 0.25 * scale)
            if rng.random() < 0.12:
                t += rng.uniform(0.8, 2.0) * scale
            if typ == "Official Race" and lap == 1:
                t += 3.2 * scale
            reason = None
            if rng.random() < 0.12 and lap > 1:
                reason = rng.choice(["Off track", "Loss of control", "Contact"])
            secs = [round(t * p + rng.gauss(0, 0.08 * scale), 3) for p in SPLITS[trk]]
            db.add_lap(conn, sid, lap, round(sum(secs), 3), *secs, reason is None, reason)
        if typ == "Official Race":
            db.upsert_race(conn, sid, series="Rookie Formula Vee", sof=1214, field_size=18, qualified=11, finished=7,
                           incidents=2, ir_before=1250, ir_after=1281, ir_status="Actual", lic="R", sr_before=2.62,
                           sr_after=2.74, fastest_time=87.104, fastest_by="D. Ferreira", fastest_lic="D",
                           fastest_sr=3.31, fastest_ir=1588, fastest_is_me=0)
