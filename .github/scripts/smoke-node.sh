#!/bin/bash
# Test de demarrage du noeud (lance par GitHub avant de publier l'image) : on demarre vraiment l'image et on verifie
#   - qu'elle repond ;  - que c'est bien le reseau Radthal (nom "main" et bloc genesis de Radthal, pas celui de Bitcoin) ;
#   - que c'est bien Bitcoin Core 31.1 ;  - qu'elle n'affiche pas l'avertissement d'espace disque de Bitcoin (856 Go).
# Si une verification echoue, l'image n'est pas publiee.
# Usage : smoke-node.sh <image>        (SMOKE_WAIT = secondes d'attente maximum, SMOKE_STEP = pause entre deux essais)
set -u
IMG="${1:?usage : smoke-node.sh <image>}"
GENESIS="00000000abe4c97c4b0efb25e556acfe8d76ffb08d2bbbe5bc5694f90459c198"
WAIT="${SMOKE_WAIT:-120}"
STEP="${SMOKE_STEP:-2}"
cid=""

stop() { [ -z "$cid" ] || docker rm -f "$cid" > /dev/null 2>&1; }
fail() {
    echo "ECHEC : $*" >&2
    [ -z "$cid" ] || docker logs "$cid" 2>&1 | tail -40 >&2
    stop
    exit 1
}

cid="$(docker run -d "$IMG" bitcoind -datadir=/data -printtoconsole -listen=0 -dnsseed=0 -rpcuser=ci -rpcpassword=ci)" \
    || { cid=""; fail "l'image ne se lance pas"; }
cli() { docker exec "$cid" bitcoin-cli -datadir=/data -rpcuser=ci -rpcpassword=ci "$@"; }

info=""
start=$SECONDS
while :; do
    info="$(cli getblockchaininfo 2> /dev/null)" && break
    [ "$(docker inspect -f '{{.State.Running}}' "$cid" 2> /dev/null)" = "true" ] || fail "le noeud s'est arrete"
    [ $((SECONDS - start)) -lt "$WAIT" ] || fail "le noeud ne repond pas apres ${WAIT} s"
    sleep "$STEP"
done

[ "$(jq -r .chain <<< "$info")" = "main" ] || fail "reseau inattendu : $(jq -r .chain <<< "$info")"
got="$(cli getblockhash 0)"
[ "$got" = "$GENESIS" ] || fail "bloc genesis inattendu : $got (attendu : $GENESIS)"
ver="$(cli getnetworkinfo | jq -r .subversion)"
case "$ver" in *"Satoshi:31.1.0"*) ;; *) fail "version inattendue : $ver" ;; esac
case "$(docker logs "$cid" 2>&1)" in
    *"may not accommodate"* | *"Approximately"*) fail "l'avertissement d'espace disque de Bitcoin est revenu" ;;
esac

stop
echo "OK : le noeud demarre, reseau main, genesis ${GENESIS:0:16}..., version $ver"
