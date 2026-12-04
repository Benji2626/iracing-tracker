"""The app's local web server: its own port, and data only for requests that carry the window's token."""
import json
import unittest
import urllib.error
import urllib.request

from tracker import server


class FakeApp:
    db_path = None

    def live(self):
        return {"ok": True}

    def touch(self):
        pass

    def log(self, msg):
        pass


class ServerTests(unittest.TestCase):
    def test_two_servers_get_their_own_ports_and_check_the_token(self):
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        a, b = server.AppServer(FakeApp()), server.AppServer(FakeApp())
        try:
            a.start()
            b.start()
            self.assertNotEqual(a.port, b.port)
            for s in (a, b):
                req = urllib.request.Request(f"http://127.0.0.1:{s.port}/api/live", headers={"X-Token": s.token})
                self.assertEqual(json.load(opener.open(req, timeout=5)), {"ok": True})
                with self.assertRaises(urllib.error.HTTPError) as e:
                    opener.open(f"http://127.0.0.1:{s.port}/api/live", timeout=5)
                self.assertEqual(e.exception.code, 403)
                page = opener.open(f"http://127.0.0.1:{s.port}/", timeout=5).read().decode("utf-8")
                self.assertIn("Baron Lap Lab", page)
        finally:
            a.stop()
            b.stop()


if __name__ == "__main__":
    unittest.main()
