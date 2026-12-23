#!/usr/bin/env python3
"""Lecture (seule) des infos d'un mineur du reseau maison, pour la carte « Mon mineur » des pages Radthal.

Les adresses des mineurs (jusqu'a 8, chacune avec un nom facultatif) sont tapees dans la page ; elles sont gardees dans
STATE_DIR/miner.json (jamais dans le projet).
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
import secrets
import socket
import threading
import time
from concurrent.futures import ThreadPoolExecutor

TCP_PORT = 4028          # API cgminer
HTTP_PORT = 80           # API AxeOS
EVERY = 5                # secondes entre deux lectures
TIMEOUT = 2.5            # secondes par tentative
MAX_BYTES = 65536        # une reponse plus grosse est coupee
FAILS_BEFORE_BLANK = 3   # nombre d'echecs de suite avant d'effacer les valeurs (le Wi-Fi des petits mineurs coupe parfois)
MAX_MINERS = 8           # nombre de mineurs relies au maximum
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


def _name(v):
    """Nom facultatif donne par la personne (« Salon »...) : texte simple, 24 signes au plus."""
    return re.sub(r"[\x00-\x1f\x7f<>]", "", v).strip()[:24] if isinstance(v, str) else ""


def get_miners():
    """Mineurs enregistres : [{"id", "addr", "name"}]. Un ancien reglage a une seule adresse est repris tel quel."""
    try:
        with open(_cfg_path(), encoding="utf-8") as f:
            d = json.load(f)
    except Exception:
        return []
    if isinstance(d, dict) and isinstance(d.get("miners"), list):
        items = d["miners"]
    elif isinstance(d, dict) and d.get("addr"):
        items = [{"id": "m0", "addr": d["addr"]}]
    else:
        items = []
    out, seen, ids = [], set(), set()
    for it in items[:MAX_MINERS]:
        if not isinstance(it, dict):
            continue
        a, i = valid_addr(it.get("addr")), it.get("id")
        if not a or a in seen or not isinstance(i, str) or not re.fullmatch(r"[0-9a-z]{2,16}", i) or i in ids:
            continue
        seen.add(a)
        ids.add(i)
        out.append({"id": i, "addr": a, "name": _name(it.get("name"))})
    return out


def _save(miners):
    try:
        os.makedirs(os.path.dirname(_cfg_path()), exist_ok=True)
        tmp = _cfg_path() + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"miners": miners}, f)
        os.replace(tmp, _cfg_path())
    except OSError:
        return False, "Impossible d'enregistrer ici (le dossier de réglages n'est pas accessible en écriture)."
    _wake.set()
    return True, ""


def add_miner(addr_text, name=""):
    """Ajoute un mineur. Renvoie (ok, message d'erreur)."""
    addr = valid_addr(addr_text)
    if not addr:
        return False, ADDR_ERROR
    miners = get_miners()
    if any(m["addr"] == addr for m in miners):
        return False, "Ce mineur est déjà dans la liste."
    if len(miners) >= MAX_MINERS:
        return False, "Tu as déjà %d mineurs : retires-en un avant d'en ajouter un autre." % MAX_MINERS
    ids = {m["id"] for m in miners}
    new = secrets.token_hex(4)
    while new in ids:
        new = secrets.token_hex(4)
    return _save(miners + [{"id": new, "addr": addr, "name": _name(name)}])


def remove_miner(mid):
    miners = get_miners()
    if not any(m["id"] == mid for m in miners):
        return False, "Mineur introuvable."
    return _save([m for m in miners if m["id"] != mid])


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
_POOL = ThreadPoolExecutor(max_workers=MAX_MINERS)
_M = {}                                                  # adresse -> {"info", "t", "fails", "driver"}
_S = {"thread": None, "used": 0}


def poll_once():
    """Une lecture de tous les mineurs (en parallele, un mineur lent ne retarde pas les autres)."""
    addrs = [m["addr"] for m in get_miners()]
    with _lock:
        for a in list(_M):
            if a not in addrs:
                del _M[a]
        first = {a: _M.get(a, {}).get("driver") for a in addrs}

    def one(a):
        try:
            return read_miner(a, first[a])
        except Exception:
            return None, None

    results = list(_POOL.map(one, addrs)) if addrs else []
    with _lock:
        for a, (info, drv) in zip(addrs, results):
            st = _M.setdefault(a, {"info": None, "t": 0, "fails": 0, "driver": None})
            if info:
                st.update(info=info, t=time.time(), fails=0, driver=drv)
            else:
                st["fails"] += 1
                if st["fails"] >= FAILS_BEFORE_BLANK:
                    st["info"] = None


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
    """Ce que la page recoit : jamais les adresses, jamais l'identifiant d'un mineur."""
    _touch()
    with _lock:
        snap = {a: dict(v) for a, v in _M.items()}
    r = lambda v: None if v is None else int(round(v))
    out = []
    for m in get_miners():
        st = snap.get(m["addr"])
        d = {"id": m["id"], "name": m["name"]}
        if st and st["info"]:
            info = st["info"]
            d.update(state="ok", brand=info["brand"], model=info["model"],
                     temp={"max": r(info["tmax"]), "avg": r(info["tavg"]), "level": _level(info)} if info["tmax"] is not None else None,
                     mode=info["plaque"] or {"k": "MODE", "v": "--", "n": None},
                     fans=[r(x) for x in info["fans"][:2]], fan_pct=r(info["fan_pct"]),
                     age=max(0, int(time.time() - st["t"])))
        elif st and st["fails"] >= FAILS_BEFORE_BLANK:
            d["state"] = "fail"
        else:
            d["state"] = "wait"
        out.append(d)
    return {"miners": out, "max": MAX_MINERS}


def handle_post(headers, rfile):
    """Reponse a POST /api/miner : {"add": "192.168.1.50", "name": "Salon"} ou {"remove": "<id>"}. Renvoie (code HTTP, objet JSON)."""
    if headers.get("Sec-Fetch-Site", "") == "cross-site":
        return 403, {"ok": False, "error": "Requête refusée."}
    if headers.get("Content-Type", "").split(";")[0].strip().lower() != "application/json":
        return 415, {"ok": False, "error": "Requête refusée."}
    try:
        n = int(headers.get("Content-Length") or 0)
        if not 0 < n <= 512:
            raise ValueError
        data = json.loads(rfile.read(n).decode("utf-8"))
        if not isinstance(data, dict) or ("add" in data) == ("remove" in data):
            raise ValueError
        if "add" in data and not isinstance(data["add"], str):
            raise ValueError
        if "remove" in data and not isinstance(data["remove"], str):
            raise ValueError
    except Exception:
        return 400, {"ok": False, "error": "Requête illisible."}
    if "add" in data:
        ok, err = add_miner(data["add"], data.get("name", ""))
    else:
        ok, err = remove_miner(data["remove"])
    if not ok:
        return 400, {"ok": False, "error": err}
    return 200, dict(public(), ok=True)
