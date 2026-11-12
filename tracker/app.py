"""The tracker window: connects to iRacing, records, and keeps the Excel workbook up to date."""
import os
import threading
import time
import traceback
from datetime import datetime

from . import config, db, workbook
from .recorder import SESSION_INFO, TELEMETRY, Recorder


def log(msg):
    print(f"[{datetime.now():%H:%M:%S}] {msg}", flush=True)


class WorkbookWriter:
    """Rebuilds the Excel file in the background so recording never stutters.

    If Excel has the file open, Windows won't let it be replaced; the data is safe in the database and the
    workbook is rebuilt as soon as the file is closed.
    """

    def __init__(self, db_path, out_path):
        self.db_path, self.out_path = db_path, out_path
        self.dirty = True
        self.last = 0.0
        self.thread = None
        self.blocked = False

    def request(self, now=False):
        self.dirty = True
        if now:
            self.last = 0.0

    def tick(self):
        if self.thread and self.thread.is_alive():
            return
        wait = 5 if self.blocked else config.WORKBOOK_UPDATE_SECONDS
        if self.dirty and time.time() - self.last >= wait:
            self.dirty, self.last = False, time.time()
            self.thread = threading.Thread(target=self.write, daemon=True)
            self.thread.start()

    def write(self):
        tmp = self.out_path.with_name(self.out_path.stem + ".tmp.xlsx")
        try:
            conn = db.connect(self.db_path)
            data = db.load_all(conn)
            conn.close()
            workbook.build(data, tmp)
            os.replace(tmp, self.out_path)
            if self.blocked:
                log("Excel file updated (thanks for closing it).")
            self.blocked = False
        except PermissionError:
            self.dirty = True
            if not self.blocked:
                log("Excel has the workbook open, so it can't be updated yet. Your laps are saved; close Excel "
                    "and it updates within a few seconds.")
            self.blocked = True
        except Exception:
            self.dirty = True
            log("Couldn't update the Excel file:\n" + traceback.format_exc())
        finally:
            try:
                tmp.unlink(missing_ok=True)
            except OSError:
                pass


def run():
    import irsdk

    log("iRacing Tracker is running. Leave this window open while you drive (close it or press Ctrl+C to stop).")
    log(f"Excel file: {config.WORKBOOK_PATH}")
    conn = db.connect(config.DB_PATH)
    writer = WorkbookWriter(config.DB_PATH, config.WORKBOOK_PATH)
    from .notify import DiscordNotifier
    notifier = DiscordNotifier(log)
    log("Discord: results will be sent to your channel." if notifier.enabled else
        "Discord: off (paste a webhook link into discord_webhook.txt to get results on your phone).")
    rec = Recorder(conn, log, events=notifier.handle)
    ir = irsdk.IRSDK()
    connected = False
    last_update = None
    info = {}
    waiting_logged = False
    try:
        while True:
            if not connected:
                if ir.startup() and ir.is_initialized and ir.is_connected:
                    connected, last_update = True, None
                    log("Connected to iRacing.")
                else:
                    if not waiting_logged:
                        log("Waiting for iRacing...")
                        waiting_logged = True
                    writer.tick()
                    time.sleep(1)
                    continue
            if not (ir.is_initialized and ir.is_connected):
                connected, waiting_logged = False, False
                rec.close()
                ir.shutdown()
                log("iRacing closed.")
                writer.request(now=True)
                continue

            ir.freeze_var_buffer_latest()
            t = {k: ir[k] for k in TELEMETRY}
            changed = ir.session_info_update != last_update
            if changed:
                last_update = ir.session_info_update
                info = {k: ir[k] for k in SESSION_INFO}
            ir.unfreeze_var_buffer_latest()

            before = rec.session["id"] if rec.session else None
            if rec.tick(t, info, changed):
                after = rec.session["id"] if rec.session else None
                writer.request(now=before is not None and before != after)  # session ended: update right away
            writer.tick()
            time.sleep(1 / 60)
    except KeyboardInterrupt:
        pass
    finally:
        rec.close()
        log("Stopping: saving the Excel file...")
        writer.write()
        notifier.flush()
        conn.close()


def test_discord():
    from .notify import DiscordNotifier, race_message
    notifier = DiscordNotifier(log)
    if not notifier.enabled:
        print(f"No webhook link found in {config.DISCORD_WEBHOOK_FILE.name}. Paste the link from Discord on its own "
              "line, save the file, and try again.")
        return
    notifier.send({"title": "✅ iRacing Tracker is connected", "color": 0x16A34A,
                   "description": "Your results will show up here. Below is what a race result looks like."}, wait=True)
    notifier.send(race_message(dict(
        series="Example: Rookie Formula Vee", car="Formula Vee", track="Summit Point Raceway - Main",
        category="Formula", finished=7, qualified=11, field_size=18, incidents=2, sof=1214, ir_before=1250,
        ir_after=1281, lic="R", sr_before=2.62, my_best=87.877, fastest_time=87.104, fastest_by="D. Ferreira",
        fastest_lic="D", fastest_sr=3.31, fastest_ir=1588)), wait=True)


def rebuild(demo=False):
    if demo:
        path = config.ROOT / "iRacing Tracker (MOCK).xlsx"
        conn = db.connect(":memory:")
        from . import demo as demo_data
        demo_data.fill(conn)
        banner = "MOCK DATA — example only, to preview the layout."
    else:
        path = config.WORKBOOK_PATH
        conn = db.connect(config.DB_PATH)
        banner = None
    data = db.load_all(conn)
    tmp = path.with_name(path.stem + ".tmp.xlsx")
    workbook.build(data, tmp, banner=banner)
    try:
        os.replace(tmp, path)
    except PermissionError:
        tmp.unlink(missing_ok=True)
        print(f"Couldn't save {path.name}: it's open in Excel. Close it and try again.")
        return
    print(f"Saved {path}")
