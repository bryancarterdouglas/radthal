#!/usr/bin/env python3
"""Tests de la lecture des infos du mineur (miner_info.py) avec de faux mineurs locaux, sans reseau ni Docker.
Lancer :  python3 interface/test_miner_info.py

Les exemples de reponses ne contiennent ni adresse ni identifiant de vrai mineur.
L'exemple Avalon vient d'une vraie Nano 3S (identifiant remis a zero). Ceux de l'Antminer et du Bitaxe sont
construits d'apres la documentation publique de leurs API : a confirmer avec un vrai mineur."""
import io
import json
import os
import socket
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from socketserver import StreamRequestHandler, ThreadingTCPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import miner_info as mi  # noqa: E402

AVALON_LINE = ("Ver[Nano3s-25021401_56abae7] LVer[25021401_56abae7] BVer[25021401_56abae7] FW[Release] LED[1-0] "
               "DNA[0000000000000000] MEMFREE[63256] PFCnt[3] NETFAIL[0 0 0 0 0 0 0 0] "
               "SYSTEMSTATU[Work: In Work, Hash Board: 1] Elapsed[421587] BOOTBY[0x01.00000000] LW[329411259] MH[0] DHW[0] HW[0] "
               "DH[2.432%] ITemp[-273] OTemp[79] TMax[83] TAvg[79] TarT[80] Fan1[680] FanR[17%] PS[0 0 27578 2 0 3262 62] "
               "GHSspd[3350.74] GHSmm[3427.08] GHSavg[5672.88] Freq[234.86] MTmax[82] MTavg[80] Core[A3197S] "
               "PVT_T0[ 77  78  79  80  82  80  79  77  81  79  82  78] ECHU[0] ECMM[1024] WORKMODE[0] WORKLEVEL[0] MPO[62] ADJ[1]")
AVALON = {"STATUS": [{"STATUS": "S", "Code": 70, "Msg": "CGMiner stats"}],
          "STATS": [{"STATS": 0, "ID": "AVALON0", "Elapsed": 421573, "MM ID0": AVALON_LINE, "MM Count": 1}], "id": 1}
ANTMINER = {"STATUS": [{"STATUS": "S", "Msg": "BMMiner stats"}],
            "STATS": [{"BMMiner": "2.0.0", "Miner": "uart_trans.1.3", "Type": "Antminer S19JPROWP"},
                      {"STATS": 0, "ID": "BTM_SOC0", "Elapsed": 4143, "Mode": 2, "frequency": 477, "fan_num": 4,
                       "fan1": 5786, "fan2": 5732, "fan3": 5872, "fan4": 5609, "temp_num": 3, "temp1": 66, "temp2_1": 58,
                       "temp2": 65, "temp3": 66, "temp_pcb1": "53-53-61-61", "temp_chip1": "58-58-66-66",
                       "temp_chip2": "0-0-0-0"}]}
ANT_ERR = {"STATUS": [{"STATUS": "E", "Code": 14, "Msg": "Invalid command"}], "id": 1}
AXE = {"ASICModel": "BM1370", "deviceModel": "Gamma", "hashRate": 1187.45, "temp": 52, "vrTemp": 58, "power": 12.8,
       "frequency": 525, "fanspeed": 60, "fanrpm": 4200}


class FakeCgminer(ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self, answers, mode="normal"):
        class H(StreamRequestHandler):
            def handle(h):
                data = h.request.recv(1024)
                try:
                    cmd = json.loads(data.decode().replace("\x00", ""))["command"]
                except Exception:
                    cmd = ""
                if mode == "silent":
                    time.sleep(3)
                    return
                if mode == "huge":
                    h.request.sendall(b"x" * 300000)
                    return
                h.request.sendall(json.dumps(answers.get(cmd, ANT_ERR)).encode() + b"\x00")
        super().__init__(("127.0.0.1", 0), H)
        self.port = self.server_address[1]
        threading.Thread(target=self.serve_forever, daemon=True).start()


class FakeAxe(HTTPServer):
    def __init__(self, body, status=200):
        class H(BaseHTTPRequestHandler):
            def do_GET(h):
                if h.path != "/api/system/info":
                    h.send_response(404)
                    h.end_headers()
                    return
                h.send_response(status)
                h.send_header("Content-Type", "application/json")
                h.end_headers()
                h.wfile.write(json.dumps(body).encode())

            def log_message(h, *a):
                pass
        super().__init__(("127.0.0.1", 0), H)
        self.port = self.server_address[1]
        threading.Thread(target=self.serve_forever, daemon=True).start()


def closed_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


class Base(unittest.TestCase):
    def setUp(self):
        self.save = (mi.TCP_PORT, mi.HTTP_PORT, mi.TIMEOUT, mi.valid_addr, mi.EVERY)
        self.dir = tempfile.mkdtemp()
        os.environ["STATE_DIR"] = self.dir
        mi.TIMEOUT = 1.0
        mi._S.update(addr=None, info=None, t=0, fails=0, driver=None, thread="test", used=time.time())   # pas de fil d'arriere-plan

    def tearDown(self):
        mi.TCP_PORT, mi.HTTP_PORT, mi.TIMEOUT, mi.valid_addr, mi.EVERY = self.save


class Addr(Base):
    def test_accepte_le_reseau_maison(self):
        for a in ("192.168.1.50", "10.0.0.5", "172.16.5.5", "172.31.255.254", " 192.168.0.10 "):
            self.assertEqual(mi.valid_addr(a), a.strip(), a)

    def test_refuse_le_reste(self):
        for a in ("127.0.0.1", "8.8.8.8", "169.254.169.254", "172.32.0.1", "0.0.0.0", "192.168.1.5:80", "192.168.1.5/24",
                  "mineur.local", "", "192.168.1", "192.168.001.005", "::1", "192.168.1.5\n8.8.8.8", None, 5, "256.1.1.1"):
            self.assertIsNone(mi.valid_addr(a), repr(a))


class Parse(Base):
    def test_avalon(self):
        r = mi.parse_avalon(AVALON)
        self.assertEqual((r["brand"], r["model"], r["tmax"], r["tavg"]), ("Avalon", "Nano 3S", 83.0, 79.0))
        self.assertEqual((r["fans"], r["fan_pct"]), ([680.0], 17.0))
        self.assertEqual(r["plaque"], {"k": "MODE", "v": "BAS", "n": 1})
        self.assertEqual((r["warm"], r["hot"]), (90, 100))          # cible 80 : orange a 90, rouge a 100

    def test_avalon_modes(self):
        for n, label in ((1, "MOYEN"), (2, "HAUT")):
            j = json.loads(json.dumps(AVALON).replace("WORKMODE[0]", "WORKMODE[%d]" % n))
            self.assertEqual(mi.parse_avalon(j)["plaque"], {"k": "MODE", "v": label, "n": n + 1})

    def test_antminer(self):
        r = mi.parse_antminer(ANTMINER)
        self.assertEqual((r["brand"], r["model"], r["tmax"]), ("Antminer", "S19JPROWP", 66.0))
        self.assertEqual(r["fans"], [5786.0, 5732.0, 5872.0, 5609.0])
        self.assertEqual(r["plaque"], {"k": "FRÉQ.", "v": "477 MHz", "n": None})
        self.assertIsNone(mi.parse_antminer(AVALON))                 # un Avalon n'est pas pris pour un Antminer
        self.assertIsNone(mi.parse_antminer(ANT_ERR))

    def test_bitaxe(self):
        r = mi.parse_axe(AXE)
        self.assertEqual((r["brand"], r["model"], r["tmax"], r["fans"], r["fan_pct"]), ("Bitaxe", "Gamma", 52.0, [4200.0], 60.0))
        self.assertEqual(r["plaque"]["v"], "525 MHz")
        self.assertIsNone(mi.parse_axe({"hello": 1}))
        self.assertIsNone(mi.parse_axe({"ASICModel": "BM1370", "temp": None}))     # pas de mesure : on n'invente rien

    def test_reponses_bizarres(self):
        for bad in (None, [], "x", {}, {"STATS": "x"}, {"STATS": [1, None]}, {"STATS": [{"MM ID0": 5}]}):
            for f in (mi.parse_avalon, mi.parse_antminer, mi.parse_axe):
                self.assertIsNone(f(bad))
        self.assertIsNone(mi._temp(0))
        self.assertIsNone(mi._temp(-273))
        self.assertIsNone(mi._temp("abc"))
        self.assertIsNone(mi._temp(True))


class Reseau(Base):
    def read(self, cg=None, axe=None, first=None):
        servers = []
        mi.TCP_PORT = closed_port()
        mi.HTTP_PORT = closed_port()
        if cg is not None:
            servers.append(FakeCgminer(*cg))
            mi.TCP_PORT = servers[-1].port
        if axe is not None:
            servers.append(FakeAxe(*axe))
            mi.HTTP_PORT = servers[-1].port
        try:
            return mi.read_miner("127.0.0.1", first)
        finally:
            for s in servers:
                s.shutdown()
                s.server_close()

    def test_reconnait_chaque_marque(self):
        r, d = self.read(cg=({"estats": AVALON},))
        self.assertEqual((r["brand"], d), ("Avalon", "cgminer"))
        r, d = self.read(cg=({"stats": ANTMINER},))                  # l'Antminer repond « commande inconnue » a estats
        self.assertEqual((r["brand"], d), ("Antminer", "cgminer"))
        r, d = self.read(axe=(AXE,))                                 # le Bitaxe n'ecoute pas sur 4028
        self.assertEqual((r["brand"], d), ("Bitaxe", "axe"))
        r, d = self.read(axe=(AXE,), first="axe")
        self.assertEqual(d, "axe")

    def test_rien_ne_repond(self):
        self.assertEqual(self.read(), (None, None))
        self.assertEqual(self.read(axe=(AXE, 500)), (None, None))
        self.assertEqual(self.read(cg=({"estats": {"x": 1}, "stats": {"y": 2}},)), (None, None))

    def test_mineur_muet_ne_bloque_pas(self):
        t = time.time()
        self.assertEqual(self.read(cg=({}, "silent")), (None, None))
        self.assertLess(time.time() - t, 4)

    def test_reponse_geante_coupee(self):
        t = time.time()
        self.assertEqual(self.read(cg=({}, "huge")), (None, None))
        self.assertLess(time.time() - t, 4)


class Etat(Base):
    def test_cycle_complet(self):
        mi.valid_addr = lambda t: t.strip() if isinstance(t, str) and t.strip() else None      # le test parle a 127.0.0.1
        self.assertEqual(mi.public(), {"set": False, "state": "none"})
        cg = FakeCgminer({"estats": AVALON})
        mi.TCP_PORT, mi.HTTP_PORT = cg.port, closed_port()
        self.assertEqual(mi.set_addr("127.0.0.1"), (True, ""))
        self.assertEqual(mi.public()["state"], "wait")
        mi.poll_once()
        p = mi.public()
        self.assertEqual((p["state"], p["brand"], p["model"]), ("ok", "Avalon", "Nano 3S"))
        self.assertEqual((p["temp"], p["fans"], p["fan_pct"], p["mode"]),
                         ({"max": 83, "avg": 79, "level": 0}, [680], 17, {"k": "MODE", "v": "BAS", "n": 1}))
        txt = json.dumps(p)
        self.assertNotIn("127.0.0.1", txt)                           # ni l'adresse...
        self.assertNotIn("DNA", txt)                                 # ...ni l'identifiant ne sortent
        cg.shutdown()
        cg.server_close()
        for _ in range(mi.FAILS_BEFORE_BLANK - 1):                   # une coupure courte ne vide pas la carte
            mi.poll_once()
            self.assertEqual(mi.public()["state"], "ok")
        mi.poll_once()
        self.assertEqual(mi.public()["state"], "fail")
        self.assertEqual(mi.set_addr(""), (True, ""))                # retirer l'adresse
        self.assertEqual(mi.public(), {"set": False, "state": "none"})

    def test_niveaux_de_chaleur(self):
        base = mi.parse_avalon(AVALON)
        for t, lvl in ((83, 0), (89, 0), (90, 1), (99, 1), (100, 2)):
            self.assertEqual(mi._level(dict(base, tmax=t)), lvl, t)

    def test_enregistrement_refuse_les_mauvaises_adresses(self):
        for a in ("8.8.8.8", "127.0.0.1", "169.254.169.254", "mineur.local", "192.168.1.5:80"):
            self.assertEqual(mi.set_addr(a), (False, mi.ADDR_ERROR), a)
        self.assertFalse(os.path.exists(os.path.join(self.dir, "miner.json")))
        self.assertEqual(mi.set_addr("192.168.1.50"), (True, ""))
        self.assertEqual(mi.get_addr(), "192.168.1.50")
        with open(os.path.join(self.dir, "miner.json")) as f:
            self.assertEqual(json.load(f), {"addr": "192.168.1.50"})

    def test_dossier_non_inscriptible(self):
        os.environ["STATE_DIR"] = "/proc/nope/etat"
        ok, err = mi.set_addr("192.168.1.50")
        self.assertFalse(ok)
        self.assertIn("Impossible d'enregistrer", err)


class Post(Base):
    def post(self, body, ctype="application/json", site=""):
        raw = body if isinstance(body, bytes) else json.dumps(body).encode()
        h = {"Content-Type": ctype, "Content-Length": str(len(raw)), "Sec-Fetch-Site": site}
        return mi.handle_post(h, io.BytesIO(raw))

    def test_post(self):
        self.assertEqual(self.post({"addr": "192.168.1.50"}, site="cross-site")[0], 403)
        self.assertEqual(self.post({"addr": "192.168.1.50"}, ctype="text/plain")[0], 415)
        self.assertEqual(self.post(b"pas du json")[0], 400)
        self.assertEqual(self.post({"addr": 5})[0], 400)
        self.assertEqual(self.post({"autre": "x"})[0], 400)
        self.assertEqual(self.post({"addr": "8.8.8.8"})[0], 400)
        self.assertEqual(self.post({"addr": "x" * 600})[0], 400)
        self.assertIsNone(mi.get_addr())                             # aucun refus n'a ecrit quoi que ce soit
        code, out = self.post({"addr": "192.168.1.50"})
        self.assertEqual((code, out["ok"], out["set"]), (200, True, True))
        self.assertNotIn("192.168.1.50", json.dumps(out))
        self.assertEqual(mi.get_addr(), "192.168.1.50")


if __name__ == "__main__":
    unittest.main(verbosity=1)
