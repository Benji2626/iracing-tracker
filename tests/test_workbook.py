"""Builds the Excel export from the demo data, so a broken export is caught by the tests."""
import tempfile
import unittest
from pathlib import Path

from openpyxl import load_workbook

from tracker import db, demo, workbook


class WorkbookTests(unittest.TestCase):
    def test_export_builds_from_demo_data(self):
        conn = db.connect(":memory:")
        demo.fill(conn)
        db.upsert_race(conn, 4, outcome="DNF", finished=None)   # a race you didn't finish must not break it
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "export.xlsx"
            workbook.build(db.load_all(conn), path)
            wb = load_workbook(path)
            self.assertIn("Dashboard", wb.sheetnames)
            self.assertIn("All Laps", wb.sheetnames)
            self.assertEqual(wb["Dashboard"]["A1"].value, "Baron Lap Lab")
        conn.close()


if __name__ == "__main__":
    unittest.main()
