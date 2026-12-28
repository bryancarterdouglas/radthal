#!/usr/bin/env python3
"""Tests de la logique de l'application (sans GTK) et un essai de la fenetre avec une fausse bibliotheque graphique.
Lancer :  python3 packaging/ubuntu/test_radthal_app.py"""
import importlib.machinery
import importlib.util
import os
import sys
import tempfile
import types
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))


def load_script(name, module):
    loader = importlib.machinery.SourceFileLoader(module, os.path.join(HERE, "src", name))
    spec = importlib.util.spec_from_loader(module, loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


sys.dont_write_bytecode = True
app = load_script("radthal-app", "radthal_app")
upd = load_script("radthal-update", "radthal_update")


def release(tag="v0.1.17", digest=None, asset=None):
    a = {"name": asset or "radthal_%s_all.deb" % tag[1:]}
    if digest:
        a["digest"] = digest
    return {"tag_name": tag, "assets": [a]}


class Logic(unittest.TestCase):
    def test_describe_ready(self):
        self.assertEqual(app.describe("", "", "inactive", True, 0)[0], "ready")

    def test_describe_docker_missing_offers_install(self):
        c = app.describe("docker-missing", "", "active", False, 0)
        self.assertEqual((c[0], c[3]), ("docker-missing", "install"))
        self.assertEqual(app.describe("compose-missing", "", "active", False, 0)[3], "install")

    def test_describe_progress_has_no_button(self):
        for st in ("waiting-docker", "pulling", "building", "starting"):
            c = app.describe(st, "x", "activating", False, 0)
            self.assertIn(c[0], ("working", "waiting"))
            self.assertIsNone(c[3])

    def test_describe_running_then_stuck(self):
        self.assertEqual(app.describe("running", "", "active", False, 10)[0], "working")
        c = app.describe("running", "", "active", False, 400)
        self.assertEqual((c[0], c[3]), ("stuck", "restart"))

    def test_describe_stopped_error_and_no_status(self):
        self.assertEqual(app.describe("stopped", "", "inactive", False, 0)[3], "start")
        self.assertEqual(app.describe("error", "boum", "failed", False, 0)[3], "restart")
        self.assertIn("boum", app.describe("error", "boum", "failed", False, 0)[2])
        self.assertEqual(app.describe("", "", "failed", False, 0)[3], "restart")
        self.assertEqual(app.describe("", "", "inactive", False, 0)[3], "start")
        self.assertEqual(app.describe("", "", "activating", False, 0)[0], "working")

    def test_allowed_addresses(self):
        for ok in ("http://127.0.0.1:3777/", "http://127.0.0.1:3782/cert/x", "http://localhost:3781", "about:blank",
                   "blob:http://127.0.0.1:3782/abc", "data:text/plain,hi"):
            self.assertTrue(app.is_allowed(ok), ok)
        for bad in ("https://example.org/", "http://127.0.0.1:8332/", "http://127.0.0.1:3776/", "http://127.0.0.1:3783/",
                    "http://evil.example/http://127.0.0.1:3777/", "file:///etc/passwd", "", None):
            self.assertFalse(app.is_allowed(bad), bad)

    def test_downloads(self):
        self.assertTrue(app.is_download("http://127.0.0.1:3782/registre.json"))
        self.assertTrue(app.is_download("http://127.0.0.1:3782/cert/" + "a" * 64 + ".json"))
        self.assertFalse(app.is_download("http://127.0.0.1:3782/api/state"))
        self.assertFalse(app.is_download("http://127.0.0.1:3782/"))
        self.assertFalse(app.is_download("https://example.org/x.json"))

    def test_unique_path(self):
        with tempfile.TemporaryDirectory() as d:
            p1 = app.unique_path(d, "registre.json")
            open(p1, "w").close()
            p2 = app.unique_path(d, "registre.json")
            self.assertNotEqual(p1, p2)
            self.assertTrue(p2.endswith("registre (1).json"))
            self.assertEqual(os.path.dirname(app.unique_path(d, "../../etc/passwd")), d)

    def test_summarize(self):
        st = {"ok": True, "sections": [{"type": "cards", "items": [{"id": "height", "num": 23026}, {"id": "peers", "num": 1}]}]}
        self.assertEqual(app.summarize(st), "Nœud en marche · 23 026 blocs · 1 connexion")
        st["sections"][0]["items"][1]["num"] = 3
        self.assertTrue(app.summarize(st).endswith("3 connexions"))
        self.assertIn("ne répond pas", app.summarize({"ok": False, "sections": []}))
        self.assertEqual(app.summarize(None), "")
        self.assertEqual(app.summarize({"ok": True, "sections": ["bizarre", {"items": None}]}), "Nœud en marche")

    def test_menu_status(self):
        state = {"ok": True, "sections": [{"items": [{"id": "height", "num": 23026}, {"id": "peers", "num": 9}]}]}
        self.assertEqual(app.menu_status(state, "ready"), ("ok", "Nœud en marche", 23026, 9))
        self.assertEqual(app.menu_status({"ok": False, "sections": []}, "ready")[0], "wait")
        for code, color in (("working", "wait"), ("waiting", "wait"), ("stopped", "off"), ("error", "bad"),
                            ("stuck", "bad"), ("docker-missing", "bad")):
            self.assertEqual(app.menu_status(None, code)[0], color, code)
            self.assertEqual(app.menu_status(None, code)[2:], (None, None))

    def test_menu_icons(self):
        import xml.dom.minidom
        for key, _label, _port in app.PAGES:
            self.assertIn(key, app.ICONS)
        for key in app.ICONS:
            xml.dom.minidom.parseString(app.icon_svg(key, "#2dd4bf", 20))

    def test_status_file(self):
        with tempfile.TemporaryDirectory() as d:
            old = app.RUN_DIR
            app.RUN_DIR = d
            try:
                self.assertEqual(app.read_status(), ("", ""))
                with open(os.path.join(d, "status"), "w") as f:
                    f.write("pulling\nimage x\n")
                self.assertEqual(app.read_status(), ("pulling", "image x"))
                self.assertIn("pas encore de journal", app.log_tail())
                with open(os.path.join(d, "log"), "w") as f:
                    f.write("a\nb\n")
                self.assertEqual(app.log_tail(1), "b\n")
            finally:
                app.RUN_DIR = old


class NewVersion(unittest.TestCase):
    def test_only_a_newer_release_with_its_package_is_offered(self):
        self.assertEqual(app.newer_version(release("v0.1.17"), "0.1.16"), "0.1.17")
        self.assertEqual(app.newer_version(release("v0.2.0"), "0.1.16"), "0.2.0")
        self.assertEqual(app.newer_version(release("v0.1.100"), "0.1.99"), "0.1.100")       # compare des nombres, pas du texte
        self.assertIsNone(app.newer_version(release("v0.1.16"), "0.1.16"))                  # la meme
        self.assertIsNone(app.newer_version(release("v0.1.14"), "0.1.16"))                  # plus ancienne
        self.assertIsNone(app.newer_version(release("v0.1.17", asset="autre.deb"), "0.1.16"))   # paquet pas encore joint
        for bad in (None, [], {}, {"tag_name": "latest"}, {"tag_name": "0.1.17"}, release("v0.1.17-rc1")):
            self.assertIsNone(app.newer_version(bad, "0.1.16"))
        self.assertIsNone(app.newer_version(release("v0.1.17"), "@VERSION@"))

    def test_no_internet_is_silent(self):
        real = app.urllib.request.urlopen

        def offline(*a, **k):
            raise OSError("hors ligne")
        app.urllib.request.urlopen = offline
        try:
            self.assertIsNone(app.check_update())
        finally:
            app.urllib.request.urlopen = real


class Updater(unittest.TestCase):
    """radthal-update (lance en administrateur) : il ne doit installer que le bon paquet."""

    def setUp(self):
        import hashlib
        import json
        import shutil
        import subprocess
        if not shutil.which("dpkg-deb"):
            self.skipTest("dpkg-deb absent")
        self.tmp = tempfile.TemporaryDirectory()
        self.hashlib, self.json, self.subprocess = hashlib, json, subprocess
        self.saved = (upd.fetch, upd.installed_version, upd.install, upd.say)
        self.installed, self.said = [], []
        upd.installed_version = lambda: "0.1.16"
        upd.install = lambda path: self.installed.append((os.path.basename(path), os.path.exists(path),
                                                         os.stat(os.path.dirname(path)).st_mode & 0o777))
        upd.say = lambda text, stream=None: self.said.append(text)

    def tearDown(self):
        upd.fetch, upd.installed_version, upd.install, upd.say = self.saved
        self.tmp.cleanup()

    def deb(self, name="radthal", version="0.1.17"):
        root = os.path.join(self.tmp.name, "%s-%s" % (name, version))
        os.makedirs(os.path.join(root, "DEBIAN"))
        with open(os.path.join(root, "DEBIAN", "control"), "w") as f:
            f.write("Package: %s\nVersion: %s\nArchitecture: all\nMaintainer: x <x@y>\nDescription: essai\n" % (name, version))
        out = root + ".deb"
        self.subprocess.run(["dpkg-deb", "--build", root, out], check=True, capture_output=True)
        with open(out, "rb") as f:
            return f.read()

    def serve(self, data, tag="v0.1.17", digest=None):
        digest = digest or "sha256:" + self.hashlib.sha256(data).hexdigest()
        self.urls = []

        def fetch(url, accept):
            self.urls.append(url)
            return self.json.dumps(release(tag, digest)).encode() if url == upd.API_URL else data
        upd.fetch = fetch

    def run_update(self):
        try:
            upd.update()
            return ""
        except upd.Refus as e:
            return str(e)

    def test_installs_the_newer_package_from_the_official_address(self):
        self.serve(self.deb())
        self.assertEqual(self.run_update(), "")
        self.assertEqual(self.installed, [("radthal_0.1.17_all.deb", True, 0o755)])
        self.assertEqual(self.urls[1], "https://github.com/bryancarterdouglas/radthal/releases/download/"
                                       "v0.1.17/radthal_0.1.17_all.deb")

    def test_refuses_a_wrong_file(self):
        good = self.deb()
        for data, tag, digest, word in (
                (good + b"x", "v0.1.17", "sha256:" + self.hashlib.sha256(good).hexdigest(), "empreinte"),  # modifie
                (good, "v0.1.17", "md5:abc", "empreinte"),                                                 # pas d'empreinte
                (self.deb(name="autre"), "v0.1.17", None, "paquet attendu"),
                (self.deb(version="0.1.99"), "v0.1.17", None, "paquet attendu"),
                (good, "v0.1.17/../x", None, "inattendue")):
            self.serve(data, tag, digest)
            self.assertIn(word, self.run_update())
        self.assertEqual(self.installed, [])

    def test_never_goes_back_to_an_older_version(self):
        for tag in ("v0.1.16", "v0.1.14"):
            self.serve(b"peu importe", tag)
            self.assertEqual(self.run_update(), "")
            self.assertEqual(len(self.urls), 1)                    # rien n'est meme telecharge
        self.assertEqual(self.installed, [])

    def test_takes_no_option_and_needs_a_package_install(self):
        self.assertEqual(upd.main(["radthal-update", "/tmp/x.deb"]), 2)
        upd.installed_version = lambda: ""
        self.serve(b"")
        self.assertIn("paquet", self.run_update())
        self.assertEqual(self.installed, [])


# ---- essai de la fenetre avec une fausse bibliotheque : verifie l'enchainement du code, pas l'aspect ni les vrais appels GTK
class Meta(type):
    def __getattr__(cls, n):
        if n.startswith("__"):
            raise AttributeError(n)
        return Any()


class Any(metaclass=Meta):
    """Accepte tout appel et tout attribut."""
    def __init__(self, *a, **k): pass
    def __call__(self, *a, **k): return Any()
    def __getattr__(self, n):
        if n.startswith("__"):          # les outils de Python (copie, inspection...) ne doivent pas tourner en boucle sur la fausse bibliotheque
            raise AttributeError(n)
        return Any()
    def __iter__(self): return iter(())
    def __bool__(self): return True


class FakeModule(types.ModuleType):
    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        cls = type(name, (Any,), {})
        setattr(self, name, cls)
        return cls


class Fake(unittest.TestCase):
    def setUp(self):
        self.saved = {k: sys.modules.get(k) for k in ("gi", "gi.repository")}
        glib = FakeModule("GLib")
        glib.idle_add = lambda f, *a: f(*a)
        glib.timeout_add = lambda ms, f, *a: 1
        glib.timeout_add_seconds = lambda s, f, *a: 1
        glib.filename_to_uri = lambda p, h: "file://" + p
        glib.get_user_special_dir = lambda d: tempfile.gettempdir()
        glib.set_prgname = lambda n: None
        glib.set_application_name = lambda n: None
        glib.UserDirectory = types.SimpleNamespace(DIRECTORY_DOWNLOAD=1)
        # Comme le vrai PyGObject : un espace de noms importe sans version choisie avant prend la plus recente (Gdk 4, par exemple),
        # et Gtk 3 echoue ensuite. Ici, importer Gdk / Gtk / WebKit2 sans avoir demande la bonne version leve la meme erreur.
        required = self.required = {}
        want = {"Gtk": ("3.0",), "Gdk": ("3.0",), "WebKit2": ("4.1", "4.0")}

        class Repo(types.ModuleType):
            def __getattr__(self, name):
                if name in want and required.get(name) not in want[name]:
                    raise ImportError("Requiring namespace '%s' version '%s', but another version is already loaded"
                                      % (name, want[name][0]))
                raise AttributeError(name)
        repo = Repo("gi.repository")
        for n in ("Gio",):
            setattr(repo, n, FakeModule(n))
        self.faked = {n: FakeModule(n) for n in want}
        for n in want:
            self.faked[n].__name__ = n
        repo.GLib = glib
        self.faked["WebKit2"].PolicyDecisionType = types.SimpleNamespace(NAVIGATION_ACTION=0, NEW_WINDOW_ACTION=1, RESPONSE=2)
        gi = types.ModuleType("gi")

        def require_version(ns, ver):
            required[ns] = ver
            setattr(repo, ns, self.faked[ns]) if ns in self.faked and ver in want[ns] else None
        gi.require_version = require_version
        gi.repository = repo
        sys.modules["gi"], sys.modules["gi.repository"] = gi, repo

    def tearDown(self):
        for k, v in self.saved.items():
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v

    def test_window_flow(self):
        # Les "threads" de la fenetre s'executent ici tout de suite, et rien ne touche au reseau ni a systemd :
        # un vrai thread encore en cours a la fin du programme fait planter Python au hasard.
        saved = (app.threading.Thread, app.fetch_json, app.service_state, app.check_update)
        app.check_update = lambda: None
        app.threading.Thread = lambda target=None, daemon=None, **k: types.SimpleNamespace(start=lambda: target())
        app.fetch_json = lambda *a, **k: None
        app.service_state = lambda: "inactive"
        try:
            self.run_window_flow()
        finally:
            app.threading.Thread, app.fetch_json, app.service_state, app.check_update = saved

    def run_window_flow(self):
        captured = {}
        Gtk = self.faked["Gtk"]

        class App(Gtk.Application):
            def run(self, argv):
                captured["app"] = self
                return 0
        Gtk.Application = App
        self.assertEqual(app.run_gui(), 0)
        a = captured["app"]
        # l'App fabriquee par run_gui est la classe interne : on la reutilise pour creer la fenetre
        a.do_activate()
        win = a.win
        self.assertIsNotNone(win)
        # tous les etats de l'ecran d'attente
        for st, svc, state in (("docker-missing", "active", None), ("pulling", "activating", None), ("running", "active", None),
                               ("stopped", "inactive", None), ("error", "failed", None), ("", "inactive", None)):
            win.apply(st, "detail", svc, state)
        # les pages repondent : la page choisie s'affiche, une seconde fois sans recharger
        state = {"ok": True, "sections": [{"items": [{"id": "height", "num": 5}]}]}
        win.apply("running", "", "active", state)
        win.apply("running", "", "active", state)
        self.assertTrue(win.ready)
        win.apply("stopped", "", "inactive", None)        # le noeud s'arrete puis revient
        self.assertFalse(win.ready)
        win.apply("running", "", "active", state)
        # navigation
        types_ = self.faked["WebKit2"].PolicyDecisionType

        def decision(uri):
            d = Any()
            d.calls = []
            d.get_navigation_action = lambda: types.SimpleNamespace(get_request=lambda: types.SimpleNamespace(get_uri=lambda: uri))
            d.download = lambda: d.calls.append("download")
            d.ignore = lambda: d.calls.append("ignore")
            d.use = lambda: d.calls.append("use")
            d.is_mime_type_supported = lambda: False
            return d

        d = decision("http://127.0.0.1:3777/")
        self.assertFalse(win.on_policy(None, d, types_.NAVIGATION_ACTION))
        d = decision("https://example.org/")
        self.assertTrue(win.on_policy(None, d, types_.NAVIGATION_ACTION))
        self.assertIn("ignore", d.calls)
        d = decision("http://127.0.0.1:3782/registre.json")
        self.assertTrue(win.on_policy(None, d, types_.NAVIGATION_ACTION))
        self.assertIn("download", d.calls)
        d = decision("http://127.0.0.1:3777/")
        self.assertTrue(win.on_policy(None, d, types_.RESPONSE))
        self.assertIn("download", d.calls)
        self.assertIsNone(win.on_create(None, types.SimpleNamespace(get_request=lambda: types.SimpleNamespace(get_uri=lambda: "https://example.org/"))))
        # telechargement
        dl = Any()
        dl.dest = None
        dl.set_destination = lambda u: setattr(dl, "dest", u)
        self.assertTrue(win.on_destination(dl, "registre.json"))
        self.assertTrue(dl.dest.startswith("file://"))
        win.on_download_done(dl)
        # clic sur les boutons
        calls = []
        real_run = app.subprocess.run
        app.subprocess.run = lambda cmd, **k: (calls.append(cmd), types.SimpleNamespace(returncode=0, stdout="", stderr=""))[1]
        try:
            win.last_action = "install"
            win.on_action(None)
        finally:
            app.subprocess.run = real_run
        self.assertEqual(calls, [["pkexec", app.STACK, "install-docker"]])
        win.on_details(None)
        win.on_about(None)
        # bandeau « nouvelle version »
        self.assertIsNone(win.update_version)
        win.on_update_found(None)
        self.assertIsNone(win.update_version)
        app.check_update = lambda: "9.9.9"
        win.look_for_update()
        self.assertEqual(win.update_version, "9.9.9")
        win.on_update_later(None)                       # « Plus tard » : on ne redemande pas pour cette version
        win.update_version = None
        win.look_for_update()
        self.assertIsNone(win.update_version)
        win.on_update_found("9.9.10")
        self.assertEqual(win.update_version, "9.9.10")
        calls, opened, quit_ = [], [], []
        real_run, real_popen = app.subprocess.run, app.subprocess.Popen
        try:
            for rc, done in ((126, False), (1, False), (0, True)):      # mot de passe annule, echec, reussite
                app.subprocess.run = lambda cmd, **k: (calls.append(cmd),
                                                       types.SimpleNamespace(returncode=rc, stdout="", stderr="x"))[1]
                win.on_update_button(None)
                self.assertEqual((win.update_done, win.update_busy), (done, False))
            app.subprocess.Popen = lambda cmd, **k: opened.append(cmd)
            win.get_application = lambda: types.SimpleNamespace(quit=lambda: quit_.append(1))
            win.on_update_button(None)                  # le bouton est devenu « Redemarrer Radthal »
        finally:
            app.subprocess.run, app.subprocess.Popen = real_run, real_popen
        self.assertEqual(calls, [["pkexec", app.UPDATER]] * 3)
        self.assertEqual((len(opened), quit_), (1, [1]))


if __name__ == "__main__":
    unittest.main(verbosity=2)
