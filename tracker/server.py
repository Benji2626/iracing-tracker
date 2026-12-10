"""A small web server that only this PC can reach. It serves the app's pages (tracker/ui) and answers the
page's questions about your data. Every data request must carry a secret token that's only in the app window's
address, so other web pages open on this PC can't read your data."""
import json
import secrets
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from . import db, views

UI_DIR = Path(__file__).resolve().parent / "ui"
PORT = 47821
TYPES = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8",
         ".js": "text/javascript; charset=utf-8", ".svg": "image/svg+xml", ".ico": "image/x-icon",
         ".png": "image/png"}


class _Server(ThreadingHTTPServer):
    """Claims its port for itself. (Python's web server normally sets SO_REUSEADDR, which on Windows lets a
    second program bind the same port and receive some of its requests.)"""
    allow_reuse_address = False
    daemon_threads = True

    def server_bind(self):
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


class AppServer:
    """`app` must provide: db_path, live(), log_lines(), export_excel(), quit(), touch()."""

    def __init__(self, app):
        self.app = app
        self.token = secrets.token_urlsafe(24)
        # A fixed port keeps the window's address the same between runs, so it remembers things like folded
        # boxes; if something else is using it, any free port works too.
        try:
            self.httpd = _Server(("127.0.0.1", PORT), self._handler())
        except OSError:
            self.httpd = _Server(("127.0.0.1", 0), self._handler())
        self.port = self.httpd.server_address[1]
        self.url = f"http://127.0.0.1:{self.port}/?t={self.token}"

    def start(self):
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def stop(self):
        self.httpd.shutdown()
        self.httpd.server_close()

    # ------------------------------------------------------------------ requests
    def _handler(self):
        server = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):  # keep the console quiet
                pass

            def do_GET(self):
                self._dispatch("GET")

            def do_POST(self):
                self._dispatch("POST")

            def _dispatch(self, method):
                if self.headers.get("Host") != f"127.0.0.1:{server.port}":
                    return self._send(403, b"Forbidden", "text/plain")
                url = urlparse(self.path)
                if url.path.startswith("/api/"):
                    if not secrets.compare_digest(self.headers.get("X-Token", ""), server.token):
                        return self._send(403, b"Forbidden", "text/plain")
                    q = {k: v[0] for k, v in parse_qs(url.query).items()}
                    try:
                        result = server.api(method, url.path[5:], q)
                    except KeyError:
                        return self._send(404, b"Not found", "text/plain")
                    except Exception as e:  # report problems to the page instead of crashing
                        server.app.log(f"App error on {url.path}: {e!r}")
                        result = dict(error=str(e))
                    body = json.dumps(result, default=str).encode("utf-8")
                    return self._send(200, body, "application/json")
                if method != "GET":
                    return self._send(405, b"Method not allowed", "text/plain")
                name = "index.html" if url.path in ("/", "") else url.path.lstrip("/")
                path = (UI_DIR / name).resolve()
                if UI_DIR not in path.parents or not path.is_file():
                    return self._send(404, b"Not found", "text/plain")
                self._send(200, path.read_bytes(), TYPES.get(path.suffix, "application/octet-stream"))

            def _send(self, code, body, ctype):
                self.send_response(code)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)

        return Handler

    def api(self, method, name, q):
        app = self.app
        app.touch()
        if method == "POST":
            if name == "export":
                return app.export_excel()
            if name == "quit":
                threading.Timer(0.3, app.quit).start()
                return dict(ok=True)
            raise KeyError(name)
        if name == "live":
            return app.live()
        if name == "log":
            return dict(lines=app.log_lines())
        conn = db.connect(app.db_path)
        try:
            if name == "all":
                return views.everything(conn)
            d = views.load(conn)
            if name == "session":
                return views.session(d, int(q.get("id", 0)))
            if name == "laps":
                return [c for c in views.laps_by_car(d) if c["session"]["type"].split(" ")[0] not in views.RACE_MODES]
            if name == "official":
                return views.official_events(d)
            if name == "track":
                return views.track(d, q.get("name", ""))
            if name == "series":
                return views.series(d, q.get("name", ""))
            raise KeyError(name)
        finally:
            conn.close()
