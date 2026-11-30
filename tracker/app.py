"""Baron Lap Lab: records laps from iRacing in the background and shows them in the app window.

The window is a page served by tracker/server.py and opened in Microsoft Edge's app mode (no address bar or
tabs), so nothing extra needs installing. Closing the window stops the app.
"""
import ctypes
import os
import subprocess
import sys
import tempfile
import threading
import time
import traceback
from collections import deque
from datetime import datetime
from pathlib import Path

from . import config, db, workbook
from .recorder import SESSION_INFO, TELEMETRY, Recorder

_lines = deque(maxlen=500)
_log_lock = threading.Lock()


def log(msg):
    line = f"[{datetime.now():%H:%M:%S}] {msg}"
    with _log_lock:
        _lines.append(line)
        if sys.stdout:
            try:
                print(line, flush=True)
            except (OSError, ValueError):
                pass
        try:
            config.DATA_DIR.mkdir(parents=True, exist_ok=True)
            with open(config.LOG_PATH, "a", encoding="utf-8") as f:
                f.write(f"{datetime.now():%Y-%m-%d} {line}\n")
        except OSError:
            pass


def _trim_log_file():
    try:
        if config.LOG_PATH.stat().st_size > 1_000_000:
            config.LOG_PATH.write_text("", encoding="utf-8")
    except OSError:
        pass


# ---------------------------------------------------------------------------- recording
class Tracker(threading.Thread):
    """Reads iRacing's live data ~60 times a second and records it (runs in the background)."""

    def __init__(self, db_path):
        super().__init__(daemon=True, name="tracker")
        self.db_path = db_path
        self.stop_event = threading.Event()
        self.connected = False
        self.version = 0          # goes up whenever something is saved, so the window knows to refresh
        self.rec = None
        self.error = None

    def run(self):
        try:
            self._run()
        except Exception:
            self.error = traceback.format_exc()
            log("The tracker hit a problem and stopped recording:\n" + self.error)

    def _run(self):
        import irsdk
        from .notify import DiscordNotifier

        conn = db.connect(self.db_path)
        notifier = DiscordNotifier(log)
        log("Discord: results will be sent to your channel." if notifier.enabled else
            "Discord: off (paste a webhook link into discord_webhook.txt to get results on your phone).")
        rec = self.rec = Recorder(conn, log, events=notifier.handle)
        ir = irsdk.IRSDK()
        last_update, info, waiting_logged = None, {}, False
        try:
            while not self.stop_event.is_set():
                if not self.connected:
                    if ir.startup() and ir.is_initialized and ir.is_connected:
                        self.connected, last_update = True, None
                        log("Connected to iRacing.")
                    else:
                        if not waiting_logged:
                            log("Waiting for iRacing...")
                            waiting_logged = True
                        self.stop_event.wait(1)
                        continue
                if not (ir.is_initialized and ir.is_connected):
                    self.connected, waiting_logged = False, False
                    rec.close()
                    ir.shutdown()
                    log("iRacing closed.")
                    self.version += 1
                    continue

                ir.freeze_var_buffer_latest()
                t = {k: ir[k] for k in TELEMETRY}
                changed = ir.session_info_update != last_update
                if changed:
                    last_update = ir.session_info_update
                    info = {k: ir[k] for k in SESSION_INFO}
                ir.unfreeze_var_buffer_latest()

                if rec.tick(t, info, changed):
                    self.version += 1
                self.stop_event.wait(1 / 60)
        finally:
            rec.close()
            notifier.flush()
            conn.close()
            log("Recording stopped.")

    def stop(self):
        self.stop_event.set()
        self.join(timeout=10)


# ---------------------------------------------------------------------------- the app
class App:
    def __init__(self, demo=False):
        self.demo = demo
        self.last_seen = time.time()
        self.page_seen = False
        self.done = threading.Event()
        if demo:
            from . import demo as demo_data
            self.db_path = Path(tempfile.gettempdir()) / "baron-lap-lab-demo.db"
            self.db_path.unlink(missing_ok=True)
            conn = db.connect(self.db_path)
            demo_data.fill(conn)
            conn.close()
            self.tracker = None
        else:
            self.db_path = config.DB_PATH
            conn = db.connect(self.db_path)
            db.apply_series_names(conn, config.SERIES_NAMES)
            conn.close()
            self.tracker = Tracker(self.db_path)

    # called by the server
    def touch(self):
        self.last_seen = time.time()
        self.page_seen = True

    def log(self, msg):
        log(msg)

    def log_lines(self):
        with _log_lock:
            return list(_lines)

    def live(self):
        tr = self.tracker
        live = None
        if tr and tr.rec and tr.connected:
            try:
                live = tr.rec.live()
            except Exception:   # the recorder changed mid-read; the next poll gets it
                live = None
        return dict(connected=bool(tr and tr.connected), demo=self.demo, version=tr.version if tr else 0,
                    live=live, error=tr.error if tr else None)

    def export_excel(self):
        path = config.ROOT / "Baron Lap Lab (DEMO).xlsx" if self.demo else config.WORKBOOK_PATH
        try:
            conn = db.connect(self.db_path)
            data = db.load_all(conn)
            conn.close()
            tmp = path.with_name(path.stem + ".tmp.xlsx")
            workbook.build(data, tmp, banner="DEMO DATA: made-up example." if self.demo else None)
            os.replace(tmp, path)
        except PermissionError:
            return dict(ok=False, message=f"{path.name} is open in Excel. Close it and try again.")
        try:
            os.startfile(path)
        except OSError:
            pass
        log(f"Exported {path}")
        return dict(ok=True, message=f"Saved {path.name} in the app folder and opened it.")

    def quit(self):
        self.done.set()

    # running
    def run(self):
        from .server import AppServer
        log(f"{config.APP_NAME} is starting" + (" with demo data." if self.demo else "."))
        if self.tracker:
            self.tracker.start()
        server = AppServer(self)
        server.start()
        window = open_window(server.url)
        try:
            self._wait(window, server.url)
        except KeyboardInterrupt:
            pass
        finally:
            log("Closing...")
            if self.tracker:
                self.tracker.stop()
            server.stop()
            if window and window.poll() is None:
                window.terminate()

    def _wait(self, window, url):
        """Stay open until the window is closed (or Quit is pressed)."""
        started = time.time()
        browser_tried = window is None
        while not self.done.is_set():
            if window is not None and window.poll() is not None:
                if self.page_seen and time.time() - started > 15:
                    return  # the window was closed
                # Edge exited straight away (or handed the window to a copy already running): watch the page instead
                window = None
            if not self.page_seen and time.time() - started > 20:
                if not browser_tried:
                    log("The app window didn't open, so trying your web browser instead.")
                    import webbrowser
                    webbrowser.open(url)
                    browser_tried, started = True, time.time()
                else:
                    log("The app window couldn't be opened.")
                    message_box("Baron Lap Lab couldn't open its window.\n\n"
                                f"Details are in {config.LOG_PATH}")
                    return
            if window is None and self.page_seen and time.time() - self.last_seen > 180:
                return      # the page hasn't checked in for 3 minutes: it was closed
            self.done.wait(0.5)


def find_edge():
    for base in (os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles"), os.environ.get("LOCALAPPDATA")):
        if base:
            p = Path(base) / "Microsoft" / "Edge" / "Application" / "msedge.exe"
            if p.is_file():
                return p
    return None


def open_window(url):
    """Open the app window. Returns the Edge process (or None if it opened in the normal browser)."""
    edge = find_edge()
    if edge:
        profile = config.WINDOW_PROFILE_DIR
        profile.mkdir(parents=True, exist_ok=True)
        return subprocess.Popen([str(edge), f"--app={url}", f"--user-data-dir={profile}", "--no-first-run",
                                 "--no-default-browser-check", "--window-size=1440,920", "--disable-sync"])
    import webbrowser
    log("Microsoft Edge wasn't found, so the app opened in your web browser. Use Quit in the app to stop it.")
    webbrowser.open(url)
    return None


# ---------------------------------------------------------------------------- one copy at a time
def already_running():
    """True if Baron Lap Lab is already open (then its window is brought to the front instead)."""
    if os.name != "nt":
        return False
    k32, u32 = ctypes.windll.kernel32, ctypes.windll.user32
    already_running.handle = k32.CreateMutexW(None, False, "BaronLapLab.SingleInstance")
    if k32.GetLastError() != 183:   # ERROR_ALREADY_EXISTS
        return False
    hwnd = u32.FindWindowW(None, config.APP_NAME)
    if hwnd:
        u32.ShowWindow(hwnd, 9)      # SW_RESTORE
        u32.SetForegroundWindow(hwnd)
    return True


def message_box(text):
    if os.name == "nt":
        ctypes.windll.user32.MessageBoxW(None, text, config.APP_NAME, 0x10)


def main(demo=False):
    _trim_log_file()
    if not demo and already_running():
        return
    try:
        App(demo=demo).run()
    except Exception:
        err = traceback.format_exc()
        log("Baron Lap Lab crashed:\n" + err)
        message_box(f"Baron Lap Lab hit a problem and has to close.\n\nDetails are in {config.LOG_PATH}\n\n"
                    + err[-600:])


# ---------------------------------------------------------------------------- command-line extras
def test_discord():
    from .notify import DiscordNotifier, race_message
    notifier = DiscordNotifier(log)
    if not notifier.enabled:
        print(f"No webhook link found in {config.DISCORD_WEBHOOK_FILE.name}. Paste the link from Discord on its own "
              "line, save the file, and try again.")
        return
    notifier.send({"title": f"✅ {config.APP_NAME} is connected", "color": 0x16A34A,
                   "description": "Your results will show up here. Below is what a race result looks like."}, wait=True)
    notifier.send(race_message(dict(
        series="Example: Rookie Formula Vee", car="Formula Vee", track="Summit Point Raceway - Main",
        category="Formula", finished=7, qualified=11, field_size=18, incidents=2, sof=1214, ir_before=1250,
        ir_after=1281, lic="R", sr_before=2.62, my_best=87.877, fastest_time=87.104, fastest_by="D. Ferreira",
        fastest_lic="D", fastest_sr=3.31, fastest_ir=1588)), wait=True)


def rebuild():
    """Build the Excel file from your saved data (same as Export to Excel in the app)."""
    path = config.WORKBOOK_PATH
    conn = db.connect(config.DB_PATH)
    data = db.load_all(conn)
    tmp = path.with_name(path.stem + ".tmp.xlsx")
    workbook.build(data, tmp)
    try:
        os.replace(tmp, path)
    except PermissionError:
        tmp.unlink(missing_ok=True)
        print(f"Couldn't save {path.name}: it's open in Excel. Close it and try again.")
        return
    print(f"Saved {path}")
