"""Sends results to a Discord channel, so they show up on your phone.

Setup: paste your channel's webhook link into discord_webhook.txt (see the README).
Messages are sent in the background so recording never waits on the internet.
"""
import json
import threading
import time
import urllib.error
import urllib.request

from . import config
from .recorder import fmt_time

COLORS = {"Sports Car": 0x1D4ED8, "Formula": 0xDC2626, "Oval": 0x0F766E, "Dirt Road": 0xC2410C, "Dirt Oval": 0xA16207}
RECORD_PURPLE = 0x7E22CE
GOLD = 0xF59E0B
GREEN = 0x16A34A


WEBHOOK_TEMPLATE = """\
Optional: paste your Discord webhook link on the empty line below and save this file.
The tracker will then post your results to that Discord channel (see README.md, "Results on your phone").
Keep this link private: anyone who has it can post to your channel.

"""


def webhook_url():
    """The webhook link from discord_webhook.txt, or None if it hasn't been set up.
    Creates the file with instructions the first time, so it's there to paste into."""
    try:
        text = config.DISCORD_WEBHOOK_FILE.read_text(encoding="utf-8")
    except FileNotFoundError:
        try:
            config.DISCORD_WEBHOOK_FILE.write_text(WEBHOOK_TEMPLATE, encoding="utf-8")
        except OSError:
            pass
        return None
    except OSError:
        return None
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("https://") and "/api/webhooks/" in line:
            return line
    return None


def _signed(v, fmt="{:+d}"):
    return fmt.format(v) if v is not None else "?"


# ---------------------------------------------------------------- message formats
def race_message(d):
    fin, grid = d.get("finished"), d.get("qualified")
    dnf = fin is None and d.get("outcome") == "DNF"
    gained = (grid - fin) if fin and grid else None
    shown = "DNF" if dnf else f"P{fin}"
    title = ("🏳️ DNF" if dnf else f"🏁 P{fin}") + (f" of {d['field_size']}" if d.get("field_size") and not dnf else "") + \
        f"  ·  {d.get('series') or d.get('type') or 'Official race'}"
    fields = [
        {"name": "Start → Finish", "value": (f"P{grid} → {shown}" if grid else shown) +
            (f"  ({_signed(gained)})" if gained is not None else ""), "inline": True},
        {"name": "Incidents", "value": f"{d.get('incidents') if d.get('incidents') is not None else '?'}x", "inline": True},
    ]
    if d.get("sof") or str(d.get("type") or "").startswith("Official"):
        fields.append({"name": "Strength of Field", "value": f"{d['sof']:,}" if d.get("sof") else "?", "inline": True})
    if d.get("ir_before") and d.get("ir_after"):
        change = d["ir_after"] - d["ir_before"]
        fields.append({"name": "iRating (estimate)", "value": f"{d['ir_before']:,} → ~{d['ir_after']:,}  ({change:+d})",
                       "inline": True})
    if d.get("sr_before") is not None:
        fields.append({"name": "Safety Rating", "value": f"{d.get('lic') or ''} {d['sr_before']:.2f} → updates next session",
                       "inline": True})
    if d.get("my_best"):
        fields.append({"name": "Your best lap", "value": fmt_time(d["my_best"]), "inline": True})
    if d.get("fastest_is_me"):
        fields.append({"name": "Fastest lap", "value": "⚡ **You set the fastest lap of the race!**", "inline": False})
    elif d.get("fastest_time"):
        who = d.get("fastest_by") or "someone"
        extra = ", ".join(x for x in (
            f"{d['fastest_lic']} {d['fastest_sr']:.2f}" if d.get("fastest_lic") and d.get("fastest_sr") is not None else None,
            f"{d['fastest_ir']:,} iR" if d.get("fastest_ir") else None) if x)
        gap = f"  ·  you were +{d['my_best'] - d['fastest_time']:.3f}s off" if d.get("my_best") else ""
        fields.append({"name": "Fastest lap", "value": f"{fmt_time(d['fastest_time'])} by {who}" +
                       (f" ({extra})" if extra else "") + gap, "inline": False})
    color = GOLD if fin and fin <= 3 else COLORS.get(d.get("category"), 0x475569)
    return {"title": title, "description": f"{d['car']} @ {d['track']}", "color": color, "fields": fields}


def session_message(d):
    pct = round(100 * d["valid"] / d["laps"]) if d.get("laps") else 0
    new_record = d.get("best") is not None and (d.get("record_before") is None or d["best"] < d["record_before"])
    fields = [{"name": "Laps", "value": f"{d['laps']}  ({d['valid']} valid, {pct}%)", "inline": True}]
    if d.get("best") is not None:
        best = fmt_time(d["best"])
        if new_record and d.get("record_before") is not None:
            best += f"  ★ **NEW RECORD** ({d['best'] - d['record_before']:+.3f}s)"
        elif new_record:
            best += "  ★ first record here"
        elif d.get("record_before") is not None:
            best += f"  (record {fmt_time(d['record_before'])}, +{d['best'] - d['record_before']:.3f}s)"
        fields.append({"name": "Best lap", "value": best, "inline": False})
    if d.get("theoretical") and d.get("best"):
        fields.append({"name": "Theoretical best", "value": f"{fmt_time(d['theoretical'])}  "
                       f"(-{d['best'] - d['theoretical']:.3f}s possible)", "inline": True})
    if d.get("focus"):
        fields.append({"name": "Work on", "value": f"Sector {d['focus'][0]}  (avg {d['focus'][1]:.3f}s slower than "
                       f"your best there)", "inline": True})
    color = RECORD_PURPLE if new_record else COLORS.get(d.get("category"), 0x475569)
    return {"title": f"✅ {d['type']} done  ·  {d.get('car_short') or d['car']}",
            "description": d["track"], "color": color, "fields": fields}


def rating_message(d):
    change = d["ir"] - d["ir_before"] if d.get("ir_before") else None
    fields = [{"name": "iRating", "value": f"{d.get('ir_before') or '?'} → **{d['ir']:,}**" +
               (f"  ({change:+d})" if change is not None else "") +
               (f"  ·  estimate was {d['estimate']:,}" if d.get("estimate") else ""), "inline": False}]
    if d.get("sr") is not None:
        sr_change = f"  ({d['sr'] - d['sr_before']:+.2f})" if d.get("sr_before") is not None else ""
        fields.append({"name": "Safety Rating", "value": f"{d.get('lic') or ''} {d['sr']:.2f}{sr_change}", "inline": False})
    return {"title": f"📈 Real {d['category']} rating is in", "color": GREEN, "fields": fields,
            "description": f"From your race: {d.get('series') or ''} at {d.get('track') or ''}".strip()}


FORMATS = {"race": ("NOTIFY_RACE_RESULTS", race_message),
           "session": ("NOTIFY_SESSION_SUMMARIES", session_message),
           "rating": ("NOTIFY_RATING_UPDATES", rating_message)}


# ---------------------------------------------------------------- sending
class DiscordNotifier:
    def __init__(self, log=print, url=None):
        self.log = log
        self.url = url if url is not None else webhook_url()
        self.threads = []

    @property
    def enabled(self):
        return bool(self.url)

    def handle(self, kind, data):
        """Recorder events land here."""
        setting, fmt = FORMATS.get(kind, (None, None))
        if not fmt or not self.enabled or not getattr(config, setting, True):
            return
        try:
            embed = fmt(data)
        except Exception as e:  # a formatting slip should never stop recording
            self.log(f"Couldn't build the Discord message ({e})")
            return
        self.send(embed)

    def send(self, embed, wait=False):
        if not self.enabled:
            return False
        th = threading.Thread(target=self._post, args=(embed,), daemon=True)
        th.start()
        self.threads.append(th)
        if wait:
            th.join(15)
        return True

    def _post(self, embed):
        body = json.dumps({"username": config.APP_NAME, "embeds": [embed]}).encode("utf-8")
        for attempt in range(3):
            req = urllib.request.Request(self.url, data=body, method="POST", headers={
                "Content-Type": "application/json", "User-Agent": "iRacingTracker (personal lap tracker, 1.0)"})
            try:
                with urllib.request.urlopen(req, timeout=10):
                    self.log("Sent to Discord.")
                    return
            except urllib.error.HTTPError as e:
                if e.code == 429:  # Discord asked us to slow down
                    try:
                        wait = float(json.loads(e.read().decode()).get("retry_after", 2))
                    except Exception:
                        wait = 2
                    time.sleep(min(wait, 30))
                    continue
                if e.code in (401, 403, 404):
                    self.log("Discord rejected the webhook link. Check discord_webhook.txt (the webhook may have "
                             "been deleted).")
                    return
                self.log(f"Discord error {e.code}; trying again.")
            except (urllib.error.URLError, OSError) as e:
                self.log(f"Couldn't reach Discord ({getattr(e, 'reason', e)}); trying again.")
            time.sleep(3 * (attempt + 1))
        self.log("Gave up sending this result to Discord. It's still in your spreadsheet.")

    def flush(self, timeout=10):
        for th in self.threads:
            th.join(timeout)
