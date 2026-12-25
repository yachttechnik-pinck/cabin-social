import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse
from zoneinfo import ZoneInfo

HIER = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Meta(BaseHTTPRequestHandler):
    """Nachgebaute Graph API und Medienserver."""
    aufrufe, username, online = [], "cabin.denmark", []

    def antwort(self, daten):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps(daten).encode())

    def do_HEAD(self):
        self.send_response(200)
        self.end_headers()

    def do_GET(self):
        p = urlparse(self.path).path
        if p.endswith("/media"):
            self.antwort({"data": Meta.online})
        elif p.endswith("/42"):
            self.antwort({"username": Meta.username})
        else:
            self.antwort({"status_code": "FINISHED"})

    def do_POST(self):
        q = parse_qs(self.rfile.read(int(self.headers["Content-Length"])).decode())
        Meta.aufrufe.append((urlparse(self.path).path, {k: v[0] for k, v in q.items()}))
        self.antwort({"id": str(100 + len(Meta.aufrufe))})

    def log_message(self, *a):
        pass


class PostTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), Meta)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()

    def setUp(self):
        Meta.aufrufe, Meta.username, Meta.online = [], "cabin.denmark", []
        self.d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.d)
        shutil.copy(os.path.join(HIER, "config.json"), self.d)
        os.makedirs(f"{self.d}/docs/m")
        for n in "12":
            with open(f"{self.d}/docs/m/{n}.jpg", "wb") as f:
                f.write(n.encode())
        self.plan(-5)
        self.schreibe("freigaben.json", {})
        self.schreibe("posted.json", {})

    def schreibe(self, name, daten):
        with open(f"{self.d}/{name}", "w") as f:
            json.dump(daten, f)

    def lies(self, name):
        with open(f"{self.d}/{name}") as f:
            return json.load(f)

    def plan(self, minuten, **mehr):
        t = datetime.now(ZoneInfo("Europe/Berlin")) + timedelta(minutes=minuten)
        self.schreibe("schedule.json", [{"id": "a", "titel": "A", "termin": t.strftime("%Y-%m-%dT%H:%M"), "type": "carousel",
                                         "media": ["m/1.jpg", "m/2.jpg"], "caption": "Hallo", **mehr}])

    def start(self, skript, *args, **env):
        basis = f"http://127.0.0.1:{self.srv.server_port}"
        umgebung = {**os.environ, "PLAN_ROOT": self.d, "IG_API_BASE": basis, "MEDIA_BASE_URL": basis, "IG_ACCESS_TOKEN": "x",
                    "IG_USER_ID": "42", "POLL_SECONDS": "0", "no_proxy": "127.0.0.1", "NO_PROXY": "127.0.0.1", **env}
        return subprocess.run([sys.executable, os.path.join(HIER, skript), *args], env=umgebung, capture_output=True, text=True)

    def stand(self):
        code = "import sys;sys.path.insert(0,sys.argv[1]);import plan;print(plan.fingerabdruck(plan.laden('schedule.json')[0])[:8])"
        return subprocess.run([sys.executable, "-c", code, f"{HIER}/scripts"], env={**os.environ, "PLAN_ROOT": self.d},
                              capture_output=True, text=True, check=True).stdout.strip()

    def freigeben(self):
        r = self.start("tools/freigeben.py", "--von", "CABIN", "--am", "2026-12-25", f"a:{self.stand()}")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_ohne_freigabe_geht_nichts_online(self):
        for env in ({}, {"POST_ID": "a"}):
            r = self.start("scripts/post.py", **env)
            self.assertIn("GESPERRT", r.stdout)
            self.assertEqual(Meta.aufrufe, [])

    def test_freigegeben_wird_einmal_gepostet(self):
        self.freigeben()
        r = self.start("scripts/post.py")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(len(Meta.aufrufe), 4)
        self.assertEqual(Meta.aufrufe[2][1]["children"], "101,102")
        self.assertEqual(Meta.aufrufe[3][0].rsplit("/", 1)[1], "media_publish")
        self.assertIn("a", self.lies("posted.json"))
        self.start("scripts/post.py")
        self.assertEqual(len(Meta.aufrufe), 4)

    def test_aenderung_nach_freigabe_sperrt(self):
        self.freigeben()
        for aendern in (lambda: self.plan(-5, caption="Anders"), lambda: open(f"{self.d}/docs/m/1.jpg", "wb").close()):
            aendern()
            self.assertIn("GESPERRT", self.start("scripts/post.py").stdout)
        self.assertEqual(Meta.aufrufe, [])

    def test_alter_stand_kann_nicht_freigegeben_werden(self):
        alt = self.stand()
        self.plan(-5, caption="Anders")
        r = self.start("tools/freigeben.py", "--von", "CABIN", "--am", "2026-12-25", f"a:{alt}")
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(self.lies("freigaben.json"), {})

    def test_falsches_konto(self):
        self.freigeben()
        Meta.username = "andere.marke"
        r = self.start("scripts/post.py")
        self.assertIn("Falsches Konto", r.stderr)
        self.assertEqual(Meta.aufrufe, [])

    def test_termin(self):
        for minuten, text in ((120, "Nichts zu posten"), (-60 * 30, "ÜBERFÄLLIG")):
            self.plan(minuten)
            self.freigeben()
            self.assertIn(text, self.start("scripts/post.py").stdout)
        self.assertEqual(Meta.aufrufe, [])

    def test_schon_online_wird_nur_vermerkt(self):
        self.freigeben()
        Meta.online = [{"id": "77", "caption": "Hallo"}]
        self.start("scripts/post.py")
        self.assertEqual(Meta.aufrufe, [])
        self.assertEqual(self.lies("posted.json")["a"]["media_id"], "77")

    def test_vorschau(self):
        self.start("tools/vorschau.py", self.lies("schedule.json")[0]["termin"][:7])
        with open(f"{self.d}/vorschau.html") as f:
            self.assertIn("Wartet auf Freigabe", f.read())


if __name__ == "__main__":
    unittest.main()
