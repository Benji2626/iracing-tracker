"""Feeds simulated iRacing telemetry into the recorder. Run: py -m unittest discover tests"""
import unittest
from datetime import datetime, timedelta

from tracker import db
from tracker.ratings import estimate_irating_change, parse_license, strength_of_field
from tracker.recorder import Recorder, categorize, session_label


def driver(idx, name, ir, lic, car="Formula Vee", cls=1):
    return dict(CarIdx=idx, UserName=name, UserID=1000 + idx, IRating=ir, LicString=lic, CarScreenName=car,
                CarScreenNameShort=car, CarClassID=cls, CarIsPaceCar=0, IsSpectator=0)


def make_info(*, official, session_type, event_type, drivers, session_id=0, results=None, qual=None,
              car_category="Road"):
    return {
        "WeekendInfo": dict(TrackDisplayName="Summit Point Raceway", TrackConfigName="Main",
                            TrackDisplayShortName="Summit Point", TrackID=7, SessionID=session_id,
                            SubSessionID=session_id, Official=1 if official else 0, Category=car_category,
                            EventType=event_type, SeriesID=74 if official else 0),
        "SessionInfo": {"Sessions": [dict(SessionNum=0, SessionType=session_type, ResultsPositions=results)]},
        "DriverInfo": dict(DriverCarIdx=0, Drivers=drivers),
        "QualifyResultsInfo": {"Results": qual} if qual else None,
    }


class Sim:
    """Drives a car around a track at 60 Hz, producing telemetry snapshots."""

    def __init__(self, rec, info, pct=0.9, state=4):
        self.rec, self.info, self.pct, self.time, self.state = rec, info, pct, 1000.0, state
        self.incidents, self.off, self.last_lap_time, self.pending_official = 0, False, -1.0, None
        self.changed = True

    def frame(self):
        t = dict(SessionTime=self.time, SessionNum=0, SessionState=self.state, IsOnTrack=True, IsReplayPlaying=False,
                 LapDistPct=self.pct, LapLastLapTime=self.last_lap_time, PlayerTrackSurface=0 if self.off else 3,
                 OnPitRoad=False, PlayerCarMyIncidentCount=self.incidents,
                 PlayerCarClassPosition=getattr(self, "pos", 0))
        self.rec.tick(t, self.info, self.changed)
        self.changed = False

    def drive(self, seconds, lap_time, hz=60):
        dt = 1 / hz
        for _ in range(int(seconds * hz)):
            self.time += dt
            new = self.pct + dt / lap_time
            if new >= 1:
                new -= 1
                cross = self.time - (new * lap_time)
                self.lap_started = cross
                if getattr(self, "lap_began", None) is not None:
                    self.pending_official = (self.time + 0.4, round(cross - self.lap_began, 3))
                self.lap_began = cross
            self.pct = new
            if self.pending_official and self.time >= self.pending_official[0]:
                self.last_lap_time = self.pending_official[1]   # iRacing posts its time a moment later
                self.pending_official = None
            self.frame()

    def lap(self, lap_time, off_track=False, incident=0):
        """Drive one full lap from the line, optionally going off track mid-lap."""
        self.drive(lap_time * 0.4, lap_time)
        if off_track:
            self.off = True
            self.incidents += incident
            self.drive(0.5, lap_time)
            self.off = False
            self.drive(lap_time * 0.6 - 0.5, lap_time)
        else:
            self.drive(lap_time * 0.6, lap_time)


class RecorderTests(unittest.TestCase):
    def setUp(self):
        self.conn = db.connect(":memory:")
        self.clock = [datetime(2026, 11, 12, 19, 0)]
        self.logs = []

        def now():
            self.clock[0] += timedelta(minutes=1)
            return self.clock[0]
        self.events = []
        self.rec = Recorder(self.conn, self.logs.append, now=now, events=lambda k, d: self.events.append((k, d)))

    def tearDown(self):
        self.conn.close()

    def laps(self):
        return [dict(r) for r in self.conn.execute("SELECT * FROM laps ORDER BY id")]

    def test_test_drive_laps_sectors_validity_and_records(self):
        info = make_info(official=False, session_type="Offline Testing", event_type="Test",
                         drivers=[driver(0, "Me", 1250, "R 2.62")])
        sim = Sim(self.rec, info, pct=0.9)
        sim.drive(6.5, 60.0)                 # partial lap up to the line: not timed
        sim.lap(60.0)
        sim.lap(61.2, off_track=True, incident=1)
        sim.lap(59.5)
        sim.drive(3.0, 60.0)                 # let iRacing's official time for the last lap arrive
        laps = self.laps()
        self.assertEqual(len(laps), 3)
        for got, want in zip(laps, (60.0, 61.2, 59.5)):
            self.assertAlmostEqual(got["time"], want, delta=0.02)
            self.assertAlmostEqual(got["s1"] + got["s2"] + got["s3"], got["time"], delta=0.002)
            self.assertAlmostEqual(got["s1"], want / 3, delta=0.05)
        self.assertEqual([l["valid"] for l in laps], [1, 0, 1])
        self.assertEqual(laps[1]["reason"], "Off track")
        s = self.conn.execute("SELECT * FROM sessions").fetchone()
        self.assertEqual((s["session_type"], s["category"], s["ir_start"], s["lic_start"], s["sr_start"]),
                         ("Test Drive", "Formula", 1250, "R", 2.62))
        self.assertTrue(any("first record" in m for m in self.logs))
        self.assertTrue(any("NEW RECORD" in m for m in self.logs))

        self.rec.close()   # leaving the session sends the summary
        kind, summary = self.events[-1]
        self.assertEqual(kind, "session")
        self.assertEqual((summary["laps"], summary["valid"], summary["record_before"]), (3, 2, None))
        self.assertAlmostEqual(summary["best"], 59.5, delta=0.02)
        self.assertIn(summary["focus"][0], (1, 2, 3))

    def test_official_race_results_estimate_and_correction(self):
        drivers = [driver(0, "Me", 1250, "R 2.62"), driver(1, "D. Ferreira", 1588, "D 3.31"),
                   driver(2, "A. Moreno", 1400, "D 2.90"), driver(3, "P. Ng", 1100, "R 3.10")]
        info = make_info(official=True, session_type="Race", event_type="Race", drivers=drivers, session_id=555,
                         qual=[dict(Position=2, ClassPosition=2, CarIdx=0)])
        sim = Sim(self.rec, info, pct=0.97, state=3)     # parade lap: crossing the line shouldn't start a lap
        sim.drive(2.5, 88.0)
        sim.state = 4                                    # green flag
        sim.drive(85.0, 88.0)
        sim.lap(88.0, off_track=True, incident=4)
        sim.drive(6.0, 88.0)                             # cross the line and wait for the official time
        laps = self.laps()
        self.assertEqual(len(laps), 2)
        self.assertEqual(laps[1]["reason"], "Contact")

        results = [dict(Position=1, CarIdx=1, Incidents=0, FastestTime=87.104),
                   dict(Position=2, CarIdx=0, Incidents=4, FastestTime=87.9),
                   dict(Position=3, CarIdx=2, Incidents=2, FastestTime=88.3),
                   dict(Position=4, CarIdx=3, Incidents=0, FastestTime=89.0)]
        sim.info = make_info(official=True, session_type="Race", event_type="Race", drivers=drivers, session_id=555,
                             results=results, qual=[dict(Position=2, ClassPosition=2, CarIdx=0)])
        sim.state = 5
        sim.changed = True
        sim.drive(1.0, 88.0)
        race = dict(self.conn.execute("SELECT * FROM races").fetchone())
        expected_ir = 1250 + estimate_irating_change([1250, 1588, 1400, 1100], [2, 1, 3, 4], 0)
        self.assertEqual(race["qualified"], 3)
        self.assertEqual(race["finished"], 2)
        self.assertEqual(race["incidents"], 4)
        self.assertEqual(race["sof"], strength_of_field([1250, 1588, 1400, 1100]))
        self.assertEqual(race["ir_after"], expected_ir)
        self.assertEqual(race["ir_status"], "Estimated")
        self.assertEqual((race["fastest_by"], race["fastest_lic"], race["fastest_sr"], race["fastest_ir"],
                          race["fastest_is_me"]), ("D. Ferreira", "D", 3.31, 1588, 0))
        self.assertAlmostEqual(race["fastest_time"], 87.104)
        self.assertTrue(any("Race finished P2 (started P3)" in m for m in self.logs))

        # leaving the race sends the result
        self.rec.close()
        kind, result = self.events[-1]
        self.assertEqual(kind, "race")
        self.assertEqual((result["finished"], result["qualified"], result["fastest_by"]), (2, 3, "D. Ferreira"))

        # a test drive reports placeholder ratings (iRating 1, "R 0.01"): they must not replace the estimate
        placeholder = make_info(official=False, session_type="Offline Testing", event_type="Test",
                                drivers=[driver(0, "Me", 1, "R 0.01")], session_id=556)
        Sim(self.rec, placeholder, pct=0.5).drive(1.0, 88.0)
        race = dict(self.conn.execute("SELECT * FROM races").fetchone())
        self.assertEqual((race["ir_after"], race["ir_status"]), (expected_ir, "Estimated"))
        s = self.conn.execute("SELECT * FROM sessions WHERE subsession_id = 556").fetchone()
        self.assertEqual((s["ir_start"], s["lic_start"], s["sr_start"]), (None, None, None))
        self.rec.close()

        # next official session: iRacing reports the real rating, which replaces the estimate
        new_info = make_info(official=True, session_type="Practice", event_type="Race", session_id=557,
                             drivers=[driver(0, "Me", 1281, "R 2.74")])
        Sim(self.rec, new_info, pct=0.5).drive(1.0, 88.0)
        race = dict(self.conn.execute("SELECT * FROM races").fetchone())
        self.assertEqual((race["ir_after"], race["sr_after"], race["ir_status"]), (1281, 2.74, "Actual"))
        kind, rating = self.events[-1]
        self.assertEqual((kind, rating["ir"], rating["ir_before"], rating["estimate"]), ("rating", 1281, 1250, expected_ir))

    def _race_until_lap_two(self, drivers):
        info = make_info(official=True, session_type="Race", event_type="Race", drivers=drivers, session_id=700,
                         qual=[dict(Position=5, ClassPosition=5, CarIdx=0)])
        sim = Sim(self.rec, info, pct=0.97, state=4)
        sim.pos = 4
        sim.drive(3.0, 88.0)
        sim.lap(88.0, off_track=True, incident=4)
        sim.incidents += 4                               # 8x so far
        sim.drive(6.0, 88.0)
        return sim

    def test_race_left_before_the_flag_is_a_dnf(self):
        drivers = [driver(0, "Me", 1250, "R 2.62")] + [driver(i, f"D{i}", 1300 + i * 10, "R 3.0") for i in range(1, 6)]
        self._race_until_lap_two(drivers)
        self.rec.close()                                 # disqualified / disconnected: no results ever arrive
        race = dict(self.conn.execute("SELECT * FROM races").fetchone())
        self.assertEqual((race["outcome"], race["finished"], race["incidents"], race["qualified"]), ("DNF", None, 8, 6))
        ratings = [1250] + [1300 + i * 10 for i in range(1, 6)]
        self.assertEqual(race["ir_after"], 1250 + estimate_irating_change(ratings, [6, 1, 2, 3, 4, 5], 0))
        kind, result = self.events[-1]
        self.assertEqual((kind, result["outcome"]), ("race", "DNF"))
        # the real rating at the next official session replaces the DNF estimate too
        new_info = make_info(official=True, session_type="Practice", event_type="Race", session_id=701,
                             drivers=[driver(0, "Me", 1201, "R 2.40")])
        Sim(self.rec, new_info, pct=0.5).drive(1.0, 88.0)
        race = dict(self.conn.execute("SELECT * FROM races").fetchone())
        self.assertEqual((race["ir_after"], race["ir_status"]), (1201, "Actual"))

    def test_race_left_right_after_the_flag_uses_the_live_position(self):
        drivers = [driver(0, "Me", 1250, "R 2.62")] + [driver(i, f"D{i}", 1300, "R 3.0") for i in range(1, 6)]
        sim = self._race_until_lap_two(drivers)
        sim.state, sim.pos = 5, 3                        # checkered flag, crossed the line in P3
        sim.drive(1.0, 88.0)
        self.rec.close()                                 # left before iRacing posted the results
        race = dict(self.conn.execute("SELECT * FROM races").fetchone())
        self.assertEqual((race["outcome"], race["finished"], race["incidents"]), ("Finished", 3, 8))
        self.assertIsNotNone(race["ir_after"])

    def _ai_race(self, event_type, session_id):
        ai = [dict(driver(i, f"AI {i}", 0, "R 0.00"), CarIsAI=1) for i in range(1, 4)]
        drivers = [driver(0, "Me", 1250, "R 2.62")] + ai
        info = make_info(official=False, session_type="Race", event_type=event_type, drivers=drivers,
                         session_id=session_id, qual=[dict(Position=0, ClassPosition=0, CarIdx=0)])
        sim = Sim(self.rec, info, pct=0.97, state=4)
        sim.drive(95.0, 88.0)
        results = [dict(Position=1, CarIdx=0, Incidents=1, FastestTime=87.5),
                   dict(Position=2, CarIdx=1, Incidents=0, FastestTime=87.9)]
        sim.info = make_info(official=False, session_type="Race", event_type=event_type, drivers=drivers,
                             session_id=session_id, results=results, qual=[dict(Position=0, ClassPosition=0, CarIdx=0)])
        sim.state, sim.changed = 5, True
        sim.drive(1.0, 88.0)
        self.rec.close()
        s = self.conn.execute("SELECT * FROM sessions ORDER BY id DESC").fetchone()
        race = self.conn.execute("SELECT * FROM races WHERE session_id = ?", (s["id"],)).fetchone()
        return s, race

    def test_career_mode_race_is_recorded_without_ratings(self):
        s, race = self._ai_race("Career", 800)
        self.assertEqual(s["session_type"], "Career Race")
        self.assertEqual((race["qualified"], race["finished"], race["outcome"]), (1, 1, "Finished"))
        self.assertEqual((race["sof"], race["ir_before"], race["ir_after"], race["ir_status"]), (None, None, None, None))
        self.assertEqual(self.events[-1][0], "race")

    def test_other_race_against_ai(self):
        s, race = self._ai_race("Race", 801)
        self.assertEqual(s["session_type"], "AI Race")
        self.assertEqual(race["finished"], 1)
        self.assertIsNone(race["ir_after"])

    def test_live_snapshot_for_the_app(self):
        info = make_info(official=False, session_type="Offline Testing", event_type="Test",
                         drivers=[driver(0, "Me", 1250, "R 2.62")])
        sim = Sim(self.rec, info, pct=0.9)
        sim.drive(6.5, 60.0)
        sim.lap(60.0)
        sim.drive(3.0 + 60.0 * 0.4, 60.0)    # official time arrives; then part way round the next lap
        live = self.rec.live()
        self.assertEqual((live["session"]["type"], live["session"]["laps"]), ("Test Drive", 1))
        self.assertEqual(live["lap"]["number"], 2)
        self.assertAlmostEqual(live["lap"]["elapsed"], 27.5, delta=0.1)   # each lap() ends 0.5 s past the line
        self.assertEqual(len(live["lap"]["sectors"]), 1)          # past the first third only
        self.assertAlmostEqual(live["pct"], 27.5 / 60, delta=0.01)
        self.assertIsNone(live["lap"]["invalid"])
        self.assertAlmostEqual(live["last_lap"]["time"], 60.0, delta=0.02)
        self.assertTrue(live["last_lap"]["valid"] and live["last_lap"]["session_best"])
        self.rec.close()
        self.assertIsNone(self.rec.live())

    def test_leaving_the_car_discards_the_partial_lap(self):
        info = make_info(official=False, session_type="Offline Testing", event_type="Test",
                         drivers=[driver(0, "Me", 1250, "R 2.62")])
        sim = Sim(self.rec, info, pct=0.95)
        sim.drive(4.0, 60.0)
        sim.drive(20.0, 60.0)
        self.rec.tick(dict(SessionTime=sim.time, SessionNum=0, IsOnTrack=False, LapDistPct=-1), info)  # reset
        sim.pct = 0.2
        sim.drive(60.0, 60.0)
        self.assertEqual(len(self.laps()), 0)


class HelperTests(unittest.TestCase):
    def test_license(self):
        self.assertEqual(parse_license("D 2.71"), ("D", 2.71))
        self.assertEqual(parse_license(""), (None, None))

    def test_sof_and_estimate(self):
        self.assertEqual(strength_of_field([1500] * 10), 1500)
        win = estimate_irating_change([1500] * 10, list(range(1, 11)), 0)
        last = estimate_irating_change([1500] * 10, list(range(1, 11)), 9)
        self.assertGreater(win, 60)
        self.assertLess(last, -60)

    def test_track_names(self):
        names = Recorder._track_names
        self.assertEqual(names(dict(TrackDisplayName="Lime Rock Park", TrackDisplayShortName="Grand Prix",
                                    TrackConfigName="Grand Prix")),
                         ("Lime Rock Park - Grand Prix", "Lime Rock Park Grand Prix"))
        self.assertEqual(names(dict(TrackDisplayName="Virginia International Raceway", TrackDisplayShortName="Virginia",
                                    TrackConfigName="North")),
                         ("Virginia International Raceway - North", "Virginia North"))
        self.assertEqual(names(dict(TrackDisplayName="Tsukuba Circuit", TrackDisplayShortName="Tsukuba 2k Full",
                                    TrackConfigName="2k Full")), ("Tsukuba Circuit - 2k Full", "Tsukuba 2k Full"))

    def test_labels_and_categories(self):
        self.assertEqual(session_label("Offline Testing", "Test", False), "Test Drive")
        self.assertEqual(session_label("Race", "Race", True), "Official Race")
        self.assertEqual(session_label("Lone Qualify", "Race", True), "Official Qualify")
        self.assertEqual(session_label("Time Trial", "Time Trial", False), "Time Attack")
        self.assertEqual(categorize("Road", "Ray FF1600"), "Formula")
        self.assertEqual(categorize("Road", "Toyota GR86"), "Sports Car")
        self.assertEqual(categorize("Oval", "Street Stock"), "Oval")


if __name__ == "__main__":
    unittest.main()
