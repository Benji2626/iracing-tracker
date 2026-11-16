"""Discord message formats (nothing is actually sent). Run: py -m unittest discover tests"""
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tracker import config, notify

RACE = dict(series="Rookie Formula Vee", car="Formula Vee", track="Summit Point Raceway - Main", category="Formula",
            finished=7, qualified=11, field_size=18, incidents=2, sof=1214, ir_before=1250, ir_after=1281, lic="R",
            sr_before=2.62, my_best=87.877, fastest_time=87.104, fastest_by="D. Ferreira", fastest_lic="D",
            fastest_sr=3.31, fastest_ir=1588, fastest_is_me=0)


def text(embed):
    return " ".join([embed["title"], embed.get("description", "")] +
                    [f"{x['name']} {x['value']}" for x in embed.get("fields", [])])


class FormatTests(unittest.TestCase):
    def test_race(self):
        t = text(notify.race_message(RACE))
        for want in ("P7 of 18", "P11 → P7", "(+4)", "2x", "1,214", "1,250 → ~1,281  (+31)", "1:27.104 by D. Ferreira",
                     "D 3.31", "1,588 iR", "+0.773s"):
            self.assertIn(want, t)

    def test_race_fastest_lap_was_mine_and_missing_values(self):
        t = text(notify.race_message(dict(RACE, fastest_is_me=1, qualified=None, sof=None)))
        self.assertIn("You set the fastest lap", t)
        self.assertIn("P7", t)

    def test_session_new_record(self):
        e = notify.session_message(dict(type="Test Drive", car="Caterham Academy", car_short="Caterham",
                                        track="Lime Rock Park - Full", category="Sports Car", laps=50, valid=43,
                                        best=60.533, record_before=60.9, theoretical=60.431, focus=(2, 0.32)))
        t = text(e)
        self.assertIn("**NEW RECORD** (-0.367s)", t)
        self.assertIn("43 valid, 86%", t)
        self.assertIn("Sector 2", t)
        self.assertEqual(e["color"], notify.RECORD_PURPLE)

    def test_session_no_record_no_valid_laps(self):
        t = text(notify.session_message(dict(type="Practice", car="Toyota GR86", track="Spa", category="Sports Car",
                                             laps=4, valid=0, best=None, record_before=96.2, theoretical=None,
                                             focus=None)))
        self.assertIn("0 valid, 0%", t)

    def test_rating(self):
        t = text(notify.rating_message(dict(category="Formula", ir=1281, ir_before=1250, estimate=1283, sr=2.74,
                                            sr_before=2.62, lic="R", series="Rookie Formula Vee", track="Summit Point")))
        for want in ("1250 → **1,281**  (+31)", "estimate was 1,283", "R 2.74  (+0.12)"):
            self.assertIn(want, t)


class WebhookTests(unittest.TestCase):
    def test_reads_link_and_ignores_instructions(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "discord_webhook.txt"
            p.write_text("Paste your link below\n\n  https://discord.com/api/webhooks/123/abc  \n", encoding="utf-8")
            with mock.patch.object(config, "DISCORD_WEBHOOK_FILE", p):
                self.assertEqual(notify.webhook_url(), "https://discord.com/api/webhooks/123/abc")
            p.write_text("Paste your link below\n", encoding="utf-8")
            with mock.patch.object(config, "DISCORD_WEBHOOK_FILE", p):
                self.assertIsNone(notify.webhook_url())

    def test_creates_file_with_instructions_when_missing(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "discord_webhook.txt"
            with mock.patch.object(config, "DISCORD_WEBHOOK_FILE", p):
                self.assertIsNone(notify.webhook_url())
            self.assertIn("paste your Discord webhook link", p.read_text(encoding="utf-8"))

    def test_off_without_link_and_respects_settings(self):
        n = notify.DiscordNotifier(log=lambda m: None, url="")
        self.assertFalse(n.enabled)
        n.handle("race", RACE)                       # no link: nothing happens
        n = notify.DiscordNotifier(log=lambda m: None, url="https://discord.com/api/webhooks/1/x")
        with mock.patch.object(n, "send") as send:
            n.handle("race", RACE)
            self.assertEqual(send.call_count, 1)
            with mock.patch.object(config, "NOTIFY_RACE_RESULTS", False):
                n.handle("race", RACE)
            self.assertEqual(send.call_count, 1)     # turned off in settings


if __name__ == "__main__":
    unittest.main()
