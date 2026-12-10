"""The app's page data, built from the demo sessions."""
import unittest

from tracker import db, demo, views
from tracker.recorder import categorize


class ViewTests(unittest.TestCase):
    def setUp(self):
        self.conn = db.connect(":memory:")
        demo.fill(self.conn)
        self.d = views.load(self.conn)

    def tearDown(self):
        self.conn.close()

    def test_all_five_categories_on_the_dashboard(self):
        cats = [r["category"] for r in views.dashboard(self.d)["ratings"]]
        self.assertEqual(cats, ["Sports Car", "Formula", "Oval", "Dirt Road", "Dirt Oval"])

    def test_career(self):
        c = views.career(self.d)
        by = {r["category"]: r for r in c["categories"]}
        self.assertEqual((by["Dirt Oval"]["starts"], by["Dirt Oval"]["podiums"], by["Dirt Oval"]["wins"]), (1, 1, 0))
        self.assertEqual((by["Formula"]["starts"], by["Formula"]["top5"]), (1, 0))
        self.assertEqual((c["totals"]["starts"], c["totals"]["podiums"]), (2, 1))
        self.assertEqual(by["Oval"]["sessions"], 1)
        titles = [m["title"] for m in c["milestones"]]
        for t in ("First session", "First official race", "First podium", "First Oval session"):
            self.assertIn(t, titles)
        self.assertNotIn("First win", titles)

    def test_career_mode_kept_apart_from_official_stats(self):
        m = views.career_mode(self.d)["career"]
        self.assertEqual((m["totals"]["starts"], m["totals"]["wins"], m["totals"]["podiums"]), (2, 1, 2))
        self.assertEqual(len(m["championships"]), 1)
        self.assertEqual(len(m["events"]), 2)
        self.assertEqual([len(e["sessions"]) for e in m["events"]], [1, 3])   # newest first; practice, qualify, race
        self.assertEqual(views.career(self.d)["totals"]["starts"], 2)          # official races only
        self.assertTrue(all(e["mode"] == "Official" for e in views.official_events(self.d)))
        self.assertNotIn(demo.CAREER, [s["series"] for s in views.series_list(self.d)])

    def test_iracing_category_names(self):
        self.assertEqual(categorize("DirtOval", "Dirt Street Stock"), "Dirt Oval")
        self.assertEqual(categorize("DirtRoad", "Pro 2 Lite"), "Dirt Road")
        self.assertEqual(categorize("Oval", "Late Model Stock"), "Oval")
        self.assertEqual(categorize("FormulaCar", "Ray FF1600"), "Formula")
        self.assertEqual(categorize("SportsCar", "Toyota GR86"), "Sports Car")


if __name__ == "__main__":
    unittest.main()
