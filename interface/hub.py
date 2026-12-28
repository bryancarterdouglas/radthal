#!/usr/bin/env python3
"""Menu commun des pages Radthal : toutes les pages derriere un seul port.

Utile quand on ne peut ouvrir qu'un port, par exemple dans Umbrel (une application = un port, protege par le
mot de passe d'Umbrel). Les pages elles-memes n'ecoutent alors qu'en local (127.0.0.1) : seul ce menu est joignable.

  /               -> la premiere page
  /p/<vue>/...    -> la page <vue>, avec une barre de menu ajoutee en haut

Reglages (variables d'environnement) : HUB_PORT (port du menu), VIEWS (pages, dans l'ordre du menu).
Les pages parlent a leur serveur avec des adresses relatives ("api/state"), donc elles marchent sous /p/<vue>/ sans changement.
"""
import http.client
import os
import re
import sys
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import web_guard

LABELS = {"node": "Nœud", "dashboard": "Tableau de bord", "mempool": "Mempool", "ckpool": "Minage",
          "wallet": "Portefeuille", "stamp": "Horodatage"}
SHORT = {"dashboard": "Tableau"}                                  # intitule court de la barre du bas (telephone)
DESC = {"mempool": "Les transactions en attente", "stamp": "Prouver la date d'un document", "node": "L'état de ton nœud",
        "dashboard": "La chaîne en direct", "ckpool": "Ton mineur et ton pool", "wallet": "Recevoir et envoyer des RDT"}
MAIN = ("node", "dashboard", "ckpool", "wallet")                  # les 4 grands onglets du telephone ; le reste va dans « Plus »
_I = {"node": '<rect x="3" y="4" width="18" height="6" rx="2"/><rect x="3" y="14" width="18" height="6" rx="2"/><path d="M7 7h.01M7 17h.01"/>',
      "dashboard": '<rect x="3" y="3" width="7" height="9" rx="1.5"/><rect x="14" y="3" width="7" height="5" rx="1.5"/><rect x="14" y="12" width="7" height="9" rx="1.5"/><rect x="3" y="16" width="7" height="5" rx="1.5"/>',
      "ckpool": '<rect x="6" y="6" width="12" height="12" rx="2"/><path d="M9 2v4M15 2v4M9 18v4M15 18v4M2 9h4M2 15h4M18 9h4M18 15h4"/>',
      "wallet": '<path d="M4 7a2 2 0 0 1 2-2h11v4"/><rect x="3" y="7" width="18" height="13" rx="3"/><path d="M16 13.5h2.5"/>',
      "mempool": '<path d="M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01"/>',
      "stamp": '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5M9 14l2 2 4-4"/>',
      "more": '<path d="M5 12h.01M12 12h.01M19 12h.01"/>'}
MAX_BODY = 5 * 1024 * 1024          # une requete (message, certificat...) reste toujours petite
KEEP = ("Content-Type", "Content-Disposition", "Cache-Control")      # en-tetes de la page recopies tels quels

CSS = ("#rdt-hub{position:sticky;top:0;z-index:40;background:#0d1320;border-bottom:1px solid #2e3a50;"
       "font:600 14px/1 Inter,ui-sans-serif,system-ui,-apple-system,'Segoe UI',Roboto,sans-serif}"
       "#rdt-hub .wide{max-width:1040px;margin:0 auto;padding:6px 12px;display:flex;gap:4px;overflow-x:auto;white-space:nowrap}"
       "#rdt-hub .wide a{color:#a3afc3;text-decoration:none;padding:0 16px;min-height:44px;display:inline-flex;align-items:center;border-radius:999px;border:1px solid transparent}"
       "#rdt-hub .wide a:hover{color:#f2f4f8}"
       "#rdt-hub .wide a.on{color:#f2f4f8;background:#161e2e;border-color:#2e3a50;box-shadow:inset 0 -2px 0 #ff7a2f}"
       "#rdt-hub a:focus-visible,#rdt-hub summary:focus-visible{outline:2px solid #ffb25a;outline-offset:-2px}"
       "#rdt-hub .tabs{display:none}"
       "@media(max-width:720px){"
       "#rdt-hub{position:fixed;top:auto;bottom:0;left:0;right:0;border-bottom:0;border-top:1px solid #2e3a50;padding-bottom:env(safe-area-inset-bottom)}"
       "#rdt-hub .wide{display:none}"
       "#rdt-hub .tabs{display:flex;max-width:560px;margin:0 auto}"
       "#rdt-hub .tabs>a,#rdt-hub .tabs summary{flex:1 1 0;min-width:0;min-height:58px;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:4px;"
       "color:#a3afc3;font:600 12px/1 Inter,ui-sans-serif,system-ui,-apple-system,'Segoe UI',Roboto,sans-serif;text-decoration:none;list-style:none;cursor:pointer;"
       "border-top:3px solid transparent;padding:0 2px}"
       "#rdt-hub .tabs summary::-webkit-details-marker{display:none}"
       "#rdt-hub .tabs .on{color:#f2f4f8;border-top-color:#ff7a2f}#rdt-hub .tabs .on svg{color:#ff7a2f}"
       "#rdt-hub .more{position:relative;flex:1 1 0;display:flex}#rdt-hub .more>summary{flex:1 1 0}"
       "#rdt-hub .more .menu{position:absolute;right:6px;bottom:calc(100% + 8px);min-width:260px;background:#161e2e;border:1px solid #2e3a50;border-radius:14px;"
       "padding:6px;box-shadow:0 12px 40px rgba(0,0,0,.6);display:grid;gap:2px}"
       "#rdt-hub .more .menu a{display:flex;flex-direction:column;gap:4px;padding:10px 12px;min-height:44px;border-radius:10px;color:#f2f4f8;text-decoration:none;font-size:15px}"
       "#rdt-hub .more .menu a small{font:400 12px/1.3 Inter,ui-sans-serif,system-ui,sans-serif;color:#a3afc3}"
       "#rdt-hub .more .menu a.on{background:#2a1a12}"
       "body{padding-bottom:calc(72px + env(safe-area-inset-bottom))}}")


def _svg(key):
    return ('<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.8" '
            'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">%s</svg>' % _I[key])


def _link(v, current, inner):
    return '<a href="/p/%s/"%s>%s</a>' % (v, ' class="on" aria-current="page"' if v == current else "", inner)


def nav_html(views, current):
    """Menu des pages : une barre en haut sur grand ecran ; sur telephone, une barre en bas (4 onglets + « Plus »)."""
    wide = "".join(_link(v, current, LABELS.get(v, v)) for v in views)
    main = [v for v in MAIN if v in views]
    rest = [v for v in views if v not in main]
    if len(views) <= 5:
        main, rest = [v for v in views], []
    else:
        while len(main) < 4 and rest:
            main.append(rest.pop(0))
    tabs = "".join(_link(v, current, _svg(v if v in _I else "more") + SHORT.get(v, LABELS.get(v, v))) for v in main)
    if rest:
        items = "".join(_link(v, current, "%s<small>%s</small>" % (LABELS.get(v, v), DESC.get(v, ""))) for v in rest)
        tabs += ('<details class="more"><summary%s>%sPlus</summary><div class="menu">%s</div></details>'
                 % (' class="on"' if current in rest else "", _svg("more"), items))
    return ('<style>%s</style><nav id="rdt-hub" aria-label="Pages Radthal"><div class="wide">%s</div><div class="tabs">%s</div></nav>'
            % (CSS, wide, tabs)).encode("utf-8")


def make_handler(views, ports, host="127.0.0.1"):
    """views : liste des pages, dans l'ordre du menu ; ports : page -> port local de son serveur."""

    class H(web_guard.Guard, BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, code, body, ctype="text/plain; charset=utf-8", extra=None):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            for k, v in (extra or {}).items():
                if k.lower() not in ("cache-control", "content-type", "content-length"):      # deja envoyes plus haut
                    self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def _redirect(self, where):
            self.send_response(302)
            self.send_header("Location", where)
            self.send_header("Content-Length", "0")
            self.end_headers()

        def _route(self):
            sp = urllib.parse.urlsplit(self.path)
            if sp.path in ("/", "/index.html"):
                return self._redirect("/p/%s/" % views[0])
            m = re.fullmatch(r"/p/([a-z]+)(/.*)?", sp.path)
            if not m or m.group(1) not in ports:
                return self._send(404, b"not found")
            view, rest = m.group(1), m.group(2)
            if rest is None:                                   # /p/node -> /p/node/ : les adresses relatives en dependent
                return self._redirect("/p/%s/%s" % (view, "?" + sp.query if sp.query else ""))
            body = None
            if self.command == "POST":
                try:
                    n = int(self.headers.get("Content-Length") or 0)
                except ValueError:
                    n = -1
                if n < 0 or n > MAX_BODY:
                    return self._send(413, b"too large")
                body = self.rfile.read(n)
            fwd = {k: self.headers[k] for k in ("Content-Type", "Accept", "Sec-Fetch-Site", "Origin") if self.headers.get(k)}
            try:
                c = http.client.HTTPConnection(host, ports[view], timeout=90)
                try:
                    c.request(self.command, rest + ("?" + sp.query if sp.query else ""), body, fwd)
                    r = c.getresponse()
                    data, status = r.read(), r.status
                    out = {k: r.getheader(k) for k in KEEP if r.getheader(k)}
                finally:
                    c.close()
            except Exception:
                page = ('<!doctype html><meta charset="utf-8"><meta http-equiv="refresh" content="3">'
                        '<body style="font:16px system-ui;background:#090d15;color:#f2f4f8;padding:2em">'
                        "Cette page démarre. Elle se recharge toute seule dans quelques secondes…")
                return self._send(502, page.encode("utf-8"), "text/html; charset=utf-8")
            ctype = out.get("Content-Type", "")
            if status == 200 and ctype.startswith("text/html"):
                data = data.replace(b"<body>", b"<body>" + nav_html(views, view), 1)
            self._send(status, data, ctype or "application/octet-stream", out)

        do_GET = do_POST = _route

    return H


def make_server(addr, views, ports, host="127.0.0.1"):
    srv = ThreadingHTTPServer(addr, make_handler(views, ports, host))
    srv.daemon_threads = True
    return srv


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from launcher import PAGES                                  # vue -> (script, port local)
    wanted = [v.strip() for v in os.environ.get("VIEWS", "node").split(",") if v.strip()]
    wanted = [v for v in wanted if v in PAGES and v != "hub"]
    if not wanted:
        sys.exit("VIEWS vide ou inconnu")
    make_server(("0.0.0.0", int(os.environ.get("HUB_PORT", "3790"))), wanted, {v: PAGES[v][1] for v in wanted}).serve_forever()
