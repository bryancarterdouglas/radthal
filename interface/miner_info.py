#!/usr/bin/env python3
"""Lecture (seule) des infos d'un mineur du reseau maison, pour la carte « Mon mineur » des pages Radthal.

L'adresse du mineur est tapee une fois dans la page ; elle est gardee dans STATE_DIR/miner.json (jamais dans le projet).
La marque est reconnue toute seule :
  - Avalon (Canaan)         API « cgminer », port 4028, commande estats   : mode, temperature, ventilateur
  - Antminer (Bitmain)      API « cgminer », port 4028, commande stats    : frequence, temperature, ventilateurs
  - Bitaxe et cousins       API AxeOS (HTTP), port 80, /api/system/info   : frequence, temperature, ventilateur
Securite : on ne lit que des adresses du reseau maison (10.x, 172.16-31.x, 192.168.x), sur les deux ports ci-dessus,
avec des commandes fixes de lecture. Rien n'est jamais modifie sur le mineur. On ne renvoie a la page ni l'adresse ni
l'identifiant du mineur, seulement les quelques valeurs de la carte.
"""
import http.client
import ipaddress
import json
import os
import re
import socket
import threading
import time

TCP_PORT = 4028          # API cgminer
HTTP_PORT = 80           # API AxeOS
EVERY = 5                # secondes entre deux lectures
TIMEOUT = 2.5            # secondes par tentative
MAX_BYTES = 65536        # une reponse plus grosse est coupee
FAILS_BEFORE_BLANK = 3   # nombre d'echecs de suite avant d'effacer les valeurs (le Wi-Fi des petits mineurs coupe parfois)
IDLE_STOP = 60           # on arrete de lire quand personne ne regarde la page depuis 60 s
LAN = [ipaddress.ip_network(n) for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")]
MODES = {0: "BAS", 1: "MOYEN", 2: "HAUT"}          # Avalon : WORKMODE 0, 1, 2 = Low, Mid, High

ADDR_ERROR = ("Adresse refusée. Tape l'adresse de ton mineur sur ton réseau maison, "
              "par exemple 192.168.1.50 (elle commence par 192.168, 10 ou 172).")


# ---------------------------------------------------------------- adresse

def valid_addr(text):
    """Renvoie l'adresse nettoyee si c'est une adresse IPv4 du reseau maison, sinon None."""
    if not isinstance(text, str):
        return None
    t = text.strip()
    if not re.fullmatch(r"\d{1,3}(\.\d{1,3}){3}", t):
        return None
    try:
        ip = ipaddress.IPv4Address(t)
    except ValueError:
        return None
    if str(ip) != t:                                   # refuse « 192.168.001.005 » : lu autrement selon les systemes
        return None
    return t if any(ip in n for n in LAN) else None


def _cfg_path():
    return os.path.join(os.environ.get("STATE_DIR", "/state"), "miner.json")


def get_addr():
    try:
        with open(_cfg_path(), encoding="utf-8") as f:
            return valid_addr(json.load(f).get("addr"))
    except Exception:
        return None


def set_addr(text):
    """Enregistre (ou efface, si le texte est vide) l'adresse du mineur. Renvoie (ok, message d'erreur)."""
    text = (text or "").strip() if isinstance(text, str) else None
    if text is None:
        return False, ADDR_ERROR
    addr = None
    if text:
        addr = valid_addr(text)
        if not addr:
            return False, ADDR_ERROR
    try:
        os.makedirs(os.path.dirname(_cfg_path()), exist_ok=True)
        tmp = _cfg_path() + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"addr": addr}, f)
        os.replace(tmp, _cfg_path())
    except OSError:
        return False, "Impossible d'enregistrer ici (le dossier de réglages n'est pas accessible en écriture)."
    with _lock:
        _S.update(addr=None, info=None, t=0, fails=0)
    _wake.set()
    return True, ""


# ---------------------------------------------------------------- lecture du reseau

def _ask(addr, cmd):
    """Envoie une commande fixe a l'API cgminer et renvoie la reponse brute (limitee en taille et en temps)."""
    end = time.time() + TIMEOUT
    buf = b""
    with socket.create_connection((addr, TCP_PORT), timeout=TIMEOUT) as s:
        s.sendall(cmd)
        while len(buf) < MAX_BYTES:
            left = end - time.time()
            if left <= 0:
                break
            s.settimeout(left)
            try:
                chunk = s.recv(8192)
            except socket.timeout:
                break
            if not chunk:
                break
            buf += chunk
    return buf[:MAX_BYTES]


def _json(raw):
    try:
        return json.loads(raw.decode("utf-8", "ignore").replace("\x00", "").strip())
    except Exception:
        return None


def _num(v):
    """Premier nombre d'un texte ou d'un nombre (« 17% » -> 17.0), sinon None."""
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, str):
        m = re.match(r"\s*(-?\d+(?:\.\d+)?)", v)
        return float(m.group(1)) if m else None
    return None


def _temp(v):
    """Une temperature de puce plausible (en °C), sinon None : 0 ou une valeur folle veut dire « pas de mesure »."""
    n = _num(v)
    return n if n is not None and 0 < n < 150 else None


def _fan_rpm(v):
    n = _num(v)
    return n if n is not None and 0 <= n < 30000 else None


def _pct(v):
    n = _num(v)
    return n if n is not None and 0 <= n <= 100 else None


def _clean_name(s):
    s = re.sub(r"[^A-Za-z0-9 .+_-]", "", s or "").strip()
    return s[:24] or None


# ---- Avalon (Canaan) : un long texte « Champ[valeur] Champ[valeur] ... » dans « MM ID0 »

def parse_avalon(j):
    if not isinstance(j, dict) or not isinstance(j.get("STATS"), list):
        return None
    line = None
    for it in j["STATS"]:
        if isinstance(it, dict):
            for k, v in it.items():
                if isinstance(k, str) and k.startswith("MM ID") and isinstance(v, str):
                    line = v
                    break
        if line:
            break
    if not line:
        return None
    f = dict(re.findall(r"([A-Za-z][A-Za-z0-9_]*)\[([^\]]*)\]", line))
    tmax, tavg, tar = _temp(f.get("TMax")), _temp(f.get("TAvg")), _temp(f.get("TarT"))
    fans = [r for r in (_fan_rpm(f.get("Fan%d" % i)) for i in range(1, 5) if ("Fan%d" % i) in f) if r is not None]
    mode = _num(f.get("WORKMODE"))
    if tmax is None and not fans and mode is None:
        return None
    plaque = {"k": "MODE", "v": MODES.get(int(mode), "MODE %d" % int(mode)), "n": int(mode) + 1 if int(mode) in MODES else None} if mode is not None else None
    m = re.match(r"([A-Za-z0-9]+)", f.get("Ver", ""))
    raw = m.group(1) if m else ""
    n3 = re.fullmatch(r"[Nn]ano(\d)([sS]?)", raw)
    model = ("Nano %s%s" % (n3.group(1), n3.group(2).upper())) if n3 else _clean_name(raw)
    warm = (tar + 10) if tar else 90                    # seuils indicatifs : orange au-dessus de la cible + 10, rouge + 20
    return {"brand": "Avalon", "model": model, "tmax": tmax, "tavg": tavg, "warm": warm, "hot": warm + 10,
            "plaque": plaque, "fans": fans, "fan_pct": _pct(f.get("FanR"))}


# ---- Antminer (Bitmain) : commande « stats », des champs fan1.., temp.., frequency

def parse_antminer(j):
    if not isinstance(j, dict) or not isinstance(j.get("STATS"), list):
        return None
    d = {}
    for it in j["STATS"]:
        if isinstance(it, dict):
            d.update(it)
    if any(isinstance(k, str) and k.startswith("MM ID") for k in d):
        return None                                      # c'est un Avalon, lu par l'autre fonction
    n_fans = _num(d.get("fan_num"))
    fans = []
    for i in range(1, 9):
        r = _fan_rpm(d.get("fan%d" % i)) if ("fan%d" % i) in d else None
        if r is not None:
            fans.append(r)
    if n_fans is not None and n_fans >= 1:
        fans = fans[:int(n_fans)]
    temps = []
    for k, v in d.items():                               # temperatures des puces : « 58-58-66-66 », sinon temp2_1.., sinon temp1..
        if isinstance(k, str) and re.fullmatch(r"temp_chip\d+", k) and isinstance(v, str):
            temps += [t for t in (_temp(x) for x in v.split("-")) if t is not None]
    if not temps:
        temps = [t for k, v in d.items() if isinstance(k, str) and re.fullmatch(r"temp2_\d+", k) for t in [_temp(v)] if t is not None]
    if not temps:
        temps = [t for k, v in d.items() if isinstance(k, str) and re.fullmatch(r"temp\d+", k) for t in [_temp(v)] if t is not None]
    freq = _num(d.get("frequency"))
    if not temps and not fans:
        return None
    model = None
    if isinstance(d.get("Type"), str):
        model = _clean_name(re.sub(r"^Antminer\s*", "", d["Type"]))
    plaque = {"k": "FRÉQ.", "v": "%d MHz" % round(freq), "n": None} if freq and 0 < freq < 5000 else None
    return {"brand": "Antminer", "model": model, "tmax": max(temps) if temps else None,
            "tavg": sum(temps) / len(temps) if temps else None, "warm": 85, "hot": 95,
            "plaque": plaque, "fans": fans, "fan_pct": None}


# ---- Bitaxe et cousins (ESP-Miner, AxeOS) : une page JSON

def parse_axe(j):
    if not isinstance(j, dict) or not any(k in j for k in ("ASICModel", "hashRate", "fanrpm", "fanspeed")):
        return None
    t = _temp(j.get("temp"))
    fans = [r for r in (_fan_rpm(j.get("fanrpm")), _fan_rpm(j.get("fan2rpm"))) if r is not None]
    freq = _num(j.get("frequency"))
    if t is None and not fans:
        return None
    model = _clean_name(j["deviceModel"]) if isinstance(j.get("deviceModel"), str) else None
    if not model and isinstance(j.get("ASICModel"), str):
        model = _clean_name(j["ASICModel"])
    plaque = {"k": "FRÉQ.", "v": "%d MHz" % round(freq), "n": None} if freq and 0 < freq < 5000 else None
    return {"brand": "Bitaxe", "model": model, "tmax": t, "tavg": None, "warm": 65, "hot": 72,
            "plaque": plaque, "fans": fans, "fan_pct": _pct(j.get("fanspeed"))}


def _read_cgminer(addr):
    r = parse_avalon(_json(_ask(addr, b'{"command":"estats"}')))
    if r:
        return r
    return parse_antminer(_json(_ask(addr, b'{"command":"stats"}')))


def _read_axe(addr):
    c = http.client.HTTPConnection(addr, HTTP_PORT, timeout=TIMEOUT)
    try:
        c.request("GET", "/api/system/info", headers={"Accept": "application/json", "User-Agent": "radthal"})
        r = c.getresponse()
        if r.status != 200:
            return None
        return parse_axe(_json(r.read(MAX_BYTES)))
    finally:
        c.close()


_DRIVERS = {"cgminer": _read_cgminer, "axe": _read_axe}


def read_miner(addr, first=None):
    """Essaie les deux familles d'API (celle qui a marche la derniere fois d'abord).
    Renvoie (valeurs, famille) ou (None, None) si rien de connu ne repond."""
    order = ["cgminer", "axe"]
    if first == "axe":
        order.reverse()
    for name in order:
        try:
            r = _DRIVERS[name](addr)
        except (OSError, http.client.HTTPException):
            continue                                       # rien n'ecoute sur ce port : on essaie l'autre famille
        if r:
            return r, name
    return None, None


# ---------------------------------------------------------------- lecture en arriere-plan

_lock = threading.Lock()
_wake = threading.Event()
_S = {"addr": None, "info": None, "t": 0, "fails": 0, "driver": None, "thread": None, "used": 0}


def poll_once():
    """Une lecture : met a jour l'etat. Appelee par le fil d'arriere-plan (et par les tests)."""
    addr = get_addr()
    if not addr:
        with _lock:
            _S.update(addr=None, info=None, t=0, fails=0)
        return
    with _lock:
        first = _S["driver"] if _S["addr"] == addr else None
    try:
        info, drv = read_miner(addr, first)
    except Exception:
        info, drv = None, None
    with _lock:
        if _S["addr"] != addr:
            _S.update(addr=addr, info=None, t=0, fails=0, driver=None)
        if info:
            _S.update(info=info, t=time.time(), fails=0, driver=drv)
        else:
            _S["fails"] += 1
            if _S["fails"] >= FAILS_BEFORE_BLANK:
                _S["info"] = None


def _loop():
    while time.time() - _S["used"] < IDLE_STOP:
        poll_once()
        _wake.wait(EVERY)
        _wake.clear()
    with _lock:
        _S["thread"] = None


def _touch():
    with _lock:
        _S["used"] = time.time()
        if _S["thread"] is None:
            t = threading.Thread(target=_loop, daemon=True)
            _S["thread"] = t
            t.start()


def _level(info):
    t = info.get("tmax")
    if t is None:
        return None
    return 2 if t >= info["hot"] else 1 if t >= info["warm"] else 0


def public():
    """Ce que la page recoit : jamais l'adresse, jamais l'identifiant du mineur."""
    _touch()
    addr = get_addr()
    if not addr:
        return {"set": False, "state": "none"}
    with _lock:
        same = _S["addr"] == addr
        info, t, fails = (_S["info"], _S["t"], _S["fails"]) if same else (None, 0, 0)
    if info:
        r = lambda v: None if v is None else int(round(v))
        return {"set": True, "state": "ok", "brand": info["brand"], "model": info["model"],
                "temp": {"max": r(info["tmax"]), "avg": r(info["tavg"]), "level": _level(info)} if info["tmax"] is not None else None,
                "mode": info["plaque"] or {"k": "MODE", "v": "--", "n": None},
                "fans": [r(x) for x in info["fans"][:2]], "fan_pct": r(info["fan_pct"]),
                "age": max(0, int(time.time() - t))}
    if same and fails >= FAILS_BEFORE_BLANK:
        return {"set": True, "state": "fail"}
    return {"set": True, "state": "wait"}


def handle_post(headers, rfile):
    """Reponse a POST /api/miner {"addr": "192.168.1.50"} (ou "" pour retirer). Renvoie (code HTTP, objet JSON)."""
    if headers.get("Sec-Fetch-Site", "") == "cross-site":
        return 403, {"ok": False, "error": "Requête refusée."}
    if headers.get("Content-Type", "").split(";")[0].strip().lower() != "application/json":
        return 415, {"ok": False, "error": "Requête refusée."}
    try:
        n = int(headers.get("Content-Length") or 0)
        if not 0 < n <= 512:
            raise ValueError
        data = json.loads(rfile.read(n).decode("utf-8"))
        if not isinstance(data, dict) or not isinstance(data.get("addr"), str):
            raise ValueError
    except Exception:
        return 400, {"ok": False, "error": "Requête illisible."}
    ok, err = set_addr(data["addr"])
    if not ok:
        return 400, {"ok": False, "error": err}
    return 200, dict(public(), ok=True)
