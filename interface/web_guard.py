#!/usr/bin/env python3
"""Garde-fou commun des serveurs web de Radthal (les 4 pages et le menu commun).

Il fait trois choses, pour chaque requete, avant que la page ne s'en occupe :
  1. il refuse les noms de site inconnus (en-tete « Host ») : un site pirate peut faire pointer son nom vers ton ordinateur
     (attaque « DNS rebinding ») et ainsi parler aux pages comme si elles etaient les siennes. Un navigateur envoie toujours le
     nom tape dans la barre d'adresse : ici on n'accepte que « localhost », une adresse IP, un nom sans point (« umbrel »)
     et les noms de reseau local (.local, .lan, .home.arpa, .onion...). Autre nom : variable ALLOWED_HOSTS (voir plus bas) ;
  2. il refuse une origine etrangere (en-tete « Origin ») ;
  3. il ajoute des en-tetes de securite a toutes les reponses (pas de cadre cache sur un autre site, pas de script venu d'ailleurs)
     et coupe une connexion silencieuse apres TIMEOUT secondes.

ALLOWED_HOSTS : noms en plus, separes par des virgules (« nas.exemple.org,*.mon-domaine.fr ») ; « * » arrete la verification.
Utilisation : class H(web_guard.Guard, BaseHTTPRequestHandler).
"""
import ipaddress
import os
import re
import urllib.parse

TIMEOUT = 30                      # secondes sans rien recevoir : la connexion est coupee

# Les pages sont ecrites en un seul fichier (HTML, style et script dedans) et ne chargent rien d'ailleurs.
CSP = ("default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src 'self' data: blob:; media-src blob:; "
       "font-src data:; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'; object-src 'none'")
HEADERS = (
    ("Content-Security-Policy", CSP),
    ("X-Frame-Options", "DENY"),
    ("X-Content-Type-Options", "nosniff"),
    ("Referrer-Policy", "same-origin"),
    ("Permissions-Policy", "camera=(), microphone=(), geolocation=(), payment=(), usb=()"),
)

LOCAL_SUFFIXES = (".local", ".lan", ".home.arpa", ".internal", ".localdomain", ".onion", ".ts.net")
_NAME = re.compile(r"[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)*")


def _extra():
    return [h.strip().lower() for h in os.environ.get("ALLOWED_HOSTS", "").split(",") if h.strip()]


def _hostname(netloc):
    """Le nom (sans le port ni les crochets) d'un « Host » ou d'une origine ; None si c'est illisible."""
    if not isinstance(netloc, str) or not netloc or len(netloc) > 260 or any(c in netloc for c in " \t\r\n@/\\?#"):
        return None
    try:
        sp = urllib.parse.urlsplit("//" + netloc)
        host = sp.hostname
        sp.port                                    # leve ValueError si le port est faux
    except ValueError:
        return None
    return (host or "").rstrip(".").lower() or None


def host_allowed(host_header):
    """Vrai si ce nom de site (en-tete Host) peut parler aux pages."""
    if host_header is None or host_header == "":
        return True                                # un navigateur envoie toujours un nom ; sans nom, ce n'est pas lui
    extra = _extra()
    if "*" in extra:
        return True
    host = _hostname(host_header)
    if not host:
        return False
    try:
        ipaddress.ip_address(host.split("%")[0])
        return True                                # une adresse IP : le navigateur s'y connecte directement
    except ValueError:
        pass
    if not _NAME.fullmatch(host) or len(host) > 253:
        return False
    if "." not in host:
        return True                                # « localhost », « umbrel », « monpc » : pas un nom public
    if any(host.endswith(s) for s in LOCAL_SUFFIXES):
        return True
    for e in extra:
        if e.startswith("*.") and host.endswith(e[1:]) and len(host) > len(e) - 1:
            return True
        if host == e:
            return True
    return False


def origin_allowed(origin):
    """Vrai s'il n'y a pas d'origine, ou si elle vient d'un nom autorise (« null » : les navigateurs l'envoient parfois)."""
    if origin is None or origin == "" or origin == "null":
        return True
    if "://" not in origin:
        return False
    return host_allowed(origin.split("://", 1)[1].split("/", 1)[0])


REFUSAL = ("Adresse refusee.\n\n"
           "Ouvre cette page avec « localhost », avec l'adresse de l'ordinateur sur ton reseau (par exemple 192.168.1.20) "
           "ou avec son nom local (umbrel.local).\n"
           "Pour autoriser un autre nom : mets ALLOWED_HOSTS=ton.nom.exemple dans les reglages, puis relance.\n").encode("utf-8")


class Guard:
    """A mettre devant BaseHTTPRequestHandler : controle chaque requete, ajoute les en-tetes, coupe les connexions muettes."""
    timeout = TIMEOUT

    def end_headers(self):
        for k, v in HEADERS:
            self.send_header(k, v)
        super().end_headers()

    def parse_request(self):
        if not super().parse_request():
            return False
        if not host_allowed(self.headers.get("Host")):
            self._refuse(421)
            return False
        if not origin_allowed(self.headers.get("Origin")):
            self._refuse(403)
            return False
        return True

    def _refuse(self, code):
        self.close_connection = True
        self.send_response(code)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(REFUSAL)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Connection", "close")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(REFUSAL)
