#!/usr/bin/env python3
"""Tests du garde-fou des pages (web_guard.py) et de son branchement dans les 4 pages et le menu commun.
Aucun noeud, aucun Docker : de faux serveurs locaux.
Lancer :  python3 interface/test_web_guard.py"""
import http.client
import json
import os
import socket
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
_TMP = tempfile.mkdtemp(prefix="radthal-test-")
with open(os.path.join(_TMP, "pass"), "w") as _f:
    _f.write("__cookie__:test\n")
os.environ.setdefault("PASSFILE", os.path.join(_TMP, "pass"))
os.environ.setdefault("STATE_DIR", _TMP)
os.environ.setdefault("RPC", "http://127.0.0.1:1")          # rien n'ecoute : le « noeud » est eteint

import web_guard  # noqa: E402


class HostTest(unittest.TestCase):
    def setUp(self):
        os.environ.pop("ALLOWED_HOSTS", None)

    def tearDown(self):
        os.environ.pop("ALLOWED_HOSTS", None)

    def test_accepted_names(self):
        for h in ("127.0.0.1:3781", "localhost:3781", "localhost", "LOCALHOST.", "[::1]:3781", "[fe80::1]", "192.168.1.20",
                  "10.0.0.5:3790", "umbrel", "umbrel:3785", "umbrel.local", "umbrel.local:3785", "raspberrypi.lan",
                  "abcdefghijklmnop.onion", "pc.tail1234.ts.net", "monpc.home.arpa", "8.8.8.8", None, ""):
            self.assertTrue(web_guard.host_allowed(h), h)

    def test_refused_names(self):
        for h in ("pirate.example.com", "pirate.example.com:3781", "127.0.0.1.evil.com", "localhost.evil.com",
                  "192.168.1.1.nip.io", "umbrel.local.evil.com", "evil.com.", "a b", "x\r\nHost: y", "evil.com@127.0.0.1",
                  "127.0.0.1:abc", "[::1", "é.fr", "a" * 300, "http://evil.com"):
            self.assertFalse(web_guard.host_allowed(h), h)

    def test_extra_names_from_settings(self):
        os.environ["ALLOWED_HOSTS"] = "nas.example.org, *.mon-domaine.fr"
        self.assertTrue(web_guard.host_allowed("nas.example.org:3781"))
        self.assertTrue(web_guard.host_allowed("a.mon-domaine.fr"))
        self.assertTrue(web_guard.host_allowed("x.y.mon-domaine.fr"))
        self.assertFalse(web_guard.host_allowed("mon-domaine.fr"))
        self.assertFalse(web_guard.host_allowed("evilmon-domaine.fr"))
        self.assertFalse(web_guard.host_allowed("pirate.example.com"))

    def test_star_turns_the_check_off(self):
        os.environ["ALLOWED_HOSTS"] = "*"
        self.assertTrue(web_guard.host_allowed("pirate.example.com"))

    def test_origin(self):
        ok = lambda o: web_guard.origin_allowed(o)
        self.assertTrue(ok(None))
        self.assertTrue(ok("null"))
        self.assertTrue(ok("http://127.0.0.1:3781"))
        self.assertTrue(ok("http://umbrel.local:3785"))
        self.assertFalse(ok("http://pirate.example.com"))
        self.assertFalse(ok("https://pirate.example.com:3781"))
        self.assertFalse(ok("pirate.example.com"))


# ------------------------------------------------------------------ les vraies pages et le vrai menu commun

def serve(handler_cls):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), handler_cls)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def request(port, method, path, headers=None, body=None):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    try:
        h = dict(headers or {})
        c.request(method, path, body, h)
        r = c.getresponse()
        return r.status, {k.lower(): v for k, v in r.getheaders()}, r.read()
    finally:
        c.close()


def load_pages():
    """Les 4 pages, importees avec la vue qui leur correspond (les pages lisent leur reglage a l'import)."""
    pages = {}
    for mod, view in (("ui_node", "node"), ("ui_dashboard", "dashboard"), ("ui_wallet", "wallet"), ("ui_horodatage", "stamp")):
        os.environ["VIEW"] = view
        pages[view] = __import__(mod)
    return pages


class PagesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pages = load_pages()
        cls.servers = {v: serve(m.H) for v, m in cls.pages.items()}

    def each(self):
        for v, s in self.servers.items():
            yield v, s.server_address[1]

    def test_normal_access_still_works_and_has_security_headers(self):
        for v, port in self.each():
            st, h, body = request(port, "GET", "/", {"Host": "127.0.0.1:%d" % port})
            self.assertEqual(st, 200, v)
            self.assertIn(b"<html", body)
            self.assertEqual(h.get("x-frame-options"), "DENY", v)
            self.assertEqual(h.get("x-content-type-options"), "nosniff", v)
            self.assertEqual(h.get("referrer-policy"), "same-origin", v)
            csp = h.get("content-security-policy", "")
            for want in ("frame-ancestors 'none'", "default-src 'none'", "connect-src 'self'", "base-uri 'none'", "object-src 'none'"):
                self.assertIn(want, csp, (v, want))
            self.assertNotIn("'unsafe-eval'", csp)
            self.assertEqual(h.get("cache-control"), "no-store", v)
            st, h, _ = request(port, "GET", "/api/state", {"Host": "localhost:%d" % port})
            self.assertEqual(st, 200, v)
            self.assertIn("application/json", h["content-type"])

    def test_foreign_site_name_is_refused_before_anything_runs(self):
        bad = {"Host": "pirate.example.com:3781", "Origin": "http://pirate.example.com:3781", "Sec-Fetch-Site": "same-origin",
               "Content-Type": "application/json"}
        for v, port in self.each():
            for method, path, body in (("GET", "/", None), ("GET", "/api/state", None),
                                       ("POST", "/api/preview", b'{"address":"rdt1qxx","amount":"1"}'),
                                       ("POST", "/api/miner", b'{"add":"192.168.1.50"}'),
                                       ("POST", "/api/send", b'{"token":"x"}')):
                st, h, out = request(port, method, path, dict(bad, **({"Content-Length": str(len(body))} if body else {})), body)
                self.assertEqual(st, 421, (v, method, path))
                self.assertNotIn(b'"ok"', out, (v, path))
                self.assertEqual(h.get("x-frame-options"), "DENY")
                self.assertIn("text/plain", h["content-type"])

    def test_foreign_origin_with_good_host_is_refused(self):
        for v, port in self.each():
            st, _, out = request(port, "POST", "/api/miner", {"Host": "127.0.0.1:%d" % port, "Origin": "http://pirate.example.com",
                                                             "Content-Type": "application/json", "Content-Length": "2"}, b"{}")
            self.assertEqual(st, 403, v)
            # le meme appel avec la bonne origine arrive jusqu'a la page (qui repond a sa facon)
            st, _, out = request(port, "POST", "/api/miner", {"Host": "127.0.0.1:%d" % port, "Origin": "http://127.0.0.1:%d" % port,
                                                             "Content-Type": "application/json", "Content-Length": "2"}, b"{}")
            self.assertEqual(st, 400, v)
            self.assertIn(b"illisible", out)

    def test_silent_connection_is_dropped(self):
        class Fast(self.pages["wallet"].H):
            timeout = 1
        srv = serve(Fast)
        s = socket.create_connection(("127.0.0.1", srv.server_address[1]))
        s.settimeout(6)
        t = time.time()
        s.sendall(b"GET / HTTP/1.1\r\nHost: 127.0.0.1\r\n")             # la requete n'est jamais terminee
        try:
            data = s.recv(100)
        except socket.timeout:
            self.fail("le serveur garde la connexion ouverte")
        self.assertEqual(data, b"")
        self.assertLess(time.time() - t, 4)
        s.close()
        srv.shutdown()

    def test_default_timeout_is_set_on_every_page(self):
        for v, m in self.pages.items():
            self.assertEqual(m.H.timeout, web_guard.TIMEOUT, v)
        self.assertTrue(10 <= web_guard.TIMEOUT <= 60)


class HubTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import hub
        seen = {}

        class P(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                seen["h"] = {k.lower(): v for k, v in self.headers.items()}
                body = b"<!doctype html><body><p>ok</p>"
                self.send_response(200)
                self.send_header("Content-Type", "text/html")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            do_POST = do_GET
        cls.seen = seen
        cls.page = serve(P)
        cls.hub = serve(hub.make_handler(["node"], {"node": cls.page.server_address[1]}))
        cls.port = cls.hub.server_address[1]

    def test_headers_and_host(self):
        st, h, body = request(self.port, "GET", "/p/node/", {"Host": "umbrel.local:3785"})
        self.assertEqual(st, 200)
        self.assertEqual(h.get("x-frame-options"), "DENY")
        self.assertIn("frame-ancestors 'none'", h.get("content-security-policy", ""))
        self.assertIn(b"rdt-hub", body)                                  # le menu est toujours ajoute
        st, h, _ = request(self.port, "GET", "/p/node/", {"Host": "pirate.example.com"})
        self.assertEqual(st, 421)
        self.assertEqual(h.get("x-frame-options"), "DENY")

    def test_each_header_is_sent_only_once(self):
        import http.client
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        c.request("GET", "/p/node/", headers={"Host": "umbrel.local"})
        r = c.getresponse(); r.read()
        names = [k.lower() for k, _ in r.getheaders()]
        c.close()
        for k in ("content-type", "content-length", "cache-control"):
            self.assertEqual(names.count(k), 1, k)

    def test_cross_site_marks_reach_the_page(self):
        request(self.port, "POST", "/p/node/api/send", {"Host": "umbrel.local", "Sec-Fetch-Site": "cross-site", "Origin": "http://x.test",
                                                        "Content-Type": "application/json", "Content-Length": "2"}, b"{}")
        # une origine etrangere est deja refusee par le menu lui-meme ; avec une origine de la maison, l'en-tete passe
        self.seen.clear()
        request(self.port, "POST", "/p/node/api/send", {"Host": "umbrel.local", "Sec-Fetch-Site": "same-site", "Origin": "http://umbrel.local:3785",
                                                        "Content-Type": "application/json", "Content-Length": "2"}, b"{}")
        self.assertEqual(self.seen["h"].get("sec-fetch-site"), "same-site")
        self.assertEqual(self.seen["h"].get("origin"), "http://umbrel.local:3785")


# ------------------------------------------------------------------ le nom du portefeuille et la memoire des apercus

class FakeNode:
    """Un faux noeud qui note l'adresse demandee."""
    def __init__(self):
        outer = self
        self.paths = []

        class R(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_POST(self):
                outer.paths.append(self.path)
                req = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)))
                one = lambda r: {"result": {"ok": True}, "error": None, "id": r.get("id")}
                out = [one(r) for r in req] if isinstance(req, list) else one(req)
                body = json.dumps(out).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
        self.srv = serve(R)
        self.url = "http://127.0.0.1:%d" % self.srv.server_address[1]


class WalletNameTest(unittest.TestCase):
    NAME = "mon portefeuille é"
    WANT = "/wallet/mon%20portefeuille%20%C3%A9"

    def test_every_page_encodes_the_wallet_name(self):
        node = FakeNode()
        for view, m in load_pages().items():
            m.RPC, m.PASSFILE = node.url, os.environ["PASSFILE"]
            node.paths.clear()
            self.assertEqual(m.rpc("getwalletinfo", wallet=self.NAME), {"ok": True}, view)
            self.assertEqual(m.rpc_batch([("getwalletinfo", [])], wallet=self.NAME), [{"ok": True}], view)
            self.assertEqual(node.paths, [self.WANT, self.WANT], view)


class PreviewMemoryTest(unittest.TestCase):
    def test_previews_are_capped_and_old_ones_dropped(self):
        for view in ("wallet", "stamp"):
            m = load_pages()[view]
            store = {}
            now = time.time()
            store["vieux"] = {"t": now - 1000}
            for i in range(200):
                m._remember(store, "t%d" % i, {"t": now + i})
            self.assertNotIn("vieux", store, view)
            self.assertLessEqual(len(store), 50, view)
            self.assertIn("t199", store, view)               # le plus recent est toujours la
            self.assertNotIn("t0", store, view)


if __name__ == "__main__":
    unittest.main()
