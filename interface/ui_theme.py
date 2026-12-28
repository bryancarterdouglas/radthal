#!/usr/bin/env python3
"""Style et petits comportements communs aux pages Radthal (noeud, tableau de bord, mempool, ckpool, portefeuille, horodatage).

Les pages gardent leur propre style ; ce module ajoute par-dessus, au meme endroit pour toutes :
  - des textes jamais plus petits que 12 px et des zones a toucher d'au moins 44 px ;
  - les tableaux deviennent des cartes empilees sur telephone (plus de colonne coupee) ;
  - un bouton « ? » qui explique en francais simple les mots du metier (hashrate, difficulte, mempool...) ;
  - des rubriques repliables (« Plus de chiffres ») pour ne montrer d'abord que l'essentiel ;
  - des erreurs en phrases claires.
Rien ici ne vient de la chaine ni du reseau : tous les textes sont ecrits dans ce fichier, et le script est insere
dans la page telle quelle (la page n'appelle aucun autre site : voir la politique CSP de web_guard.py).

  apply(html)                 ajoute le style et le script a la page (a appeler une seule fois sur le HTML complet)
  arrange(view, sections)     range les sections d'une vue : l'essentiel d'abord, le reste replie
  friendly_error(e)           phrase a afficher quand la page a un souci
"""

CSS = r"""
/* ===== Style commun (ui_theme.py) ===== */
:root{--mu:#a3afc3;--tap:44px;--rep:#2dd4bf}
footer{color:#8a96ab;font-size:13px;padding-bottom:6px}
/* rien en dessous de 12 px */
.card .lab,th,.blk small,.blk em,.xbadge,.xpt,.xhead h3,.xio h4,.xdata small,.xl,.crow .l,.hashes,.hashes small,.mswipe,
.mcap small,button.xlink,.send label,.badge,button.cp,button.xpx,button.xpb2,button.xmine,.xppg,.xmore,.xsz,.xnote,.cwarn,.minfo .mhint,.card .s,.pill,.status{font-size:12px}
.sec>h2{font-size:13px}
@media(max-width:640px){th{font-size:12px;letter-spacing:.04em}td{font-size:13px}}
button.xlink.mono,.mono{font-size:max(12px,.92em)}
/* zones a toucher : 44 px au moins */
button,summary,input:not([type=checkbox]):not([type=radio]):not([type=range]),select,.minfo .mrow2{min-height:var(--tap)}
button.cp,button.xpx,button.xpb2,.minfo button,.srch button{padding-inline:16px}
summary{display:flex;align-items:center;cursor:pointer}
input[type=checkbox],input[type=radio]{width:24px;height:24px;margin:10px}
label.chk{display:flex;align-items:center;gap:6px;min-height:var(--tap);cursor:pointer}
.mnav{width:44px;height:44px;font-size:22px;color:var(--tx)}
.mnav.prev{left:-6px}.mnav.next{right:-6px}
.mdots{gap:0}
.mdots button,.mdots button.on{width:44px;height:44px;border-radius:0;background:transparent;display:grid;place-items:center}
.mdots button::after{content:"";width:10px;height:10px;border-radius:50%;background:#4a5a7a}
.mdots button.on::after{background:var(--rep)}
/* boutons a l'ecran : meme forme partout */
button:focus-visible,a:focus-visible,summary:focus-visible,[role=button]:focus-visible{outline:2px solid var(--acc2);outline-offset:2px}

/* ---- bouton « ? » et sa bulle d'explication */
.why{position:absolute;top:0;right:0;width:44px;height:44px;padding:0;border:0;background:none;color:var(--mu);cursor:pointer;display:grid;place-items:center}
.why::before{content:"?";width:22px;height:22px;border-radius:50%;border:1.5px solid currentColor;display:grid;place-items:center;font:700 13px/1 Inter,system-ui,sans-serif}
.why:hover,.why[aria-expanded=true]{color:var(--acc2)}
.card[data-hw] .lab{padding-right:30px}
.whyp{margin-top:10px;padding:10px 12px;border:1px dashed var(--edge);border-radius:10px;background:#0e1626;color:var(--tx);
 font:400 13px/1.5 Inter,system-ui,sans-serif;letter-spacing:0;text-transform:none}
.whyp[hidden]{display:none}
h2 .why{position:static;display:inline-grid;vertical-align:middle;margin:-12px 0 -12px 2px}

/* ---- rubriques repliables */
.sec[data-fold]>h2{display:flex;align-items:center;justify-content:space-between;gap:10px;min-height:var(--tap);padding:0 14px;cursor:pointer;
 background:var(--card);border:1px solid var(--edge);border-radius:12px;margin-bottom:10px;user-select:none}
.sec[data-fold]>h2::after{content:"";width:9px;height:9px;border-right:2px solid var(--mu);border-bottom:2px solid var(--mu);transform:rotate(45deg);margin-top:-4px;transition:transform .2s}
.sec[data-fold=closed]>h2{margin-bottom:0}
.sec[data-fold=closed]>h2::after{transform:rotate(-45deg);margin-top:0}
.sec[data-fold=closed]>:not(h2){display:none}

/* ---- tableaux : cartes empilees sur telephone */
@media(max-width:640px){
 .tw:not(.kv){background:none;border:0;overflow:visible}
 .tw:not(.kv) table,.tw:not(.kv) tbody{display:block}
 .tw:not(.kv) tr{display:grid;grid-template-columns:1fr 1fr;gap:8px 14px;padding:12px 14px;margin-bottom:8px;background:var(--card);border:1px solid var(--edge);border-radius:14px}
 .tw:not(.kv) tr.hd{display:none}
 .tw:not(.kv) td{display:block;padding:0;border:0;white-space:normal;font-size:14px;min-width:0;overflow-wrap:anywhere}
 .tw:not(.kv) td[data-l]::before{content:attr(data-l);display:block;font-size:12px;font-weight:700;letter-spacing:.04em;text-transform:uppercase;color:var(--mu);margin-bottom:1px}
 .tw:not(.kv) td[data-t]{grid-column:1/-1;order:-1;font-size:16px;font-weight:700}
 .tw:not(.kv) td[data-t]::before{display:none}
}
"""

JS = r"""
(function(){"use strict";
function $(t,c,x){var e=document.createElement(t);if(c)e.className=c;if(x!=null)e.textContent=x;return e;}
/* explications en francais simple, par intitule de tuile ou de rubrique */
var CARDS=[
[/^état$/i,"Dit si ton nœud tourne et répond."],
[/^blocs$/i,"Un bloc est une page du registre commun de Radthal. Ce chiffre est le nombre de pages écrites depuis le début. Un nouveau bloc arrive en moyenne toutes les 10 minutes."],
[/^synchronisation/i,"Ton nœud vérifie lui-même tout l'historique. 100 % veut dire qu'il est à jour avec le réseau."],
[/^difficulté/i,"Plus ce chiffre est grand, plus il faut de puissance de calcul pour trouver un bloc. Il se règle tout seul tous les 2 016 blocs pour garder un bloc toutes les 10 minutes environ."],
[/^connexions$/i,"Les autres nœuds avec qui le tien échange. « Entrantes » : ils t'ont appelé. « Sortantes » : c'est toi qui les as appelés."],
[/^taille sur disque/i,"La place que la chaîne Radthal prend sur ton disque."],
[/^version$/i,"Le logiciel de nœud utilisé. Radthal est construit sur Bitcoin Core 31.1."],
[/^en marche depuis/i,"Depuis combien de temps ton nœud tourne sans s'arrêter."],
[/^puissance du réseau/i,"Le calcul total de tous les mineurs, en milliards d'essais par seconde. 1 TH/s = 1 000 milliards d'essais par seconde."],
[/^blocs avant l.ajustement/i,"Nombre de blocs restants avant que la difficulté soit recalculée."],
[/^pairs connectés$/i,"Les autres ordinateurs du réseau Radthal reliés au tien."],
[/^transactions en attente/i,"Des paiements envoyés mais pas encore écrits dans un bloc. Ils patientent dans la « salle d'attente » du réseau (le mempool)."],
[/^blocs trouvés/i,"Les blocs trouvés par ton mineur. Touche la tuile pour les voir."],
[/^solde disponible/i,"Les RDT que tu peux dépenser maintenant."],
[/^solde en maturation/i,"Une récompense de minage toute récente devient utilisable seulement après 100 blocs."],
[/^taille$/i,"La place que prennent les transactions en attente."],
[/^frais totaux/i,"Ce que les transactions en attente paieront aux mineurs si elles entrent dans un bloc."],
[/^frais minimum/i,"Le plus petit prix par octet que ton nœud accepte de relayer."],
[/^hashrate/i,"Ta vitesse de minage : le nombre d'essais par seconde. 1 TH/s = 1 000 milliards d'essais par seconde. 1 min, 5 min, 1 h : ce sont des moyennes sur cette durée."],
[/^mineurs connectés/i,"Les machines reliées à ton pool (ckpool)."],
[/^parts acceptées/i,"Une part est un essai valide envoyé par ton mineur au pool."],
[/^parts rejetées/i,"Les essais refusés par le pool. Ce pourcentage doit rester proche de 0 %."],
[/^meilleure part/i,"Ton meilleur essai. Si elle dépasse la difficulté du réseau, tu gagnes un bloc."],
[/^un bloc en moyenne/i,"Estimation de l'attente entre deux blocs trouvés par toi, d'après ta puissance. C'est une moyenne, pas une promesse."],
[/^documents horodatés/i,"Les documents dont la date est déjà gravée dans la chaîne."],
[/^en attente d'un bloc/i,"Horodatages envoyés qui attendent d'entrer dans un bloc."],
[/^frais par horodatage/i,"Le petit prix payé pour graver l'empreinte d'un document dans la chaîne."]
];
var SECTS=[
[/^les derniers blocs/i,"Chaque case est un bloc. Le plus récent est à droite. « tx » veut dire transactions : combien de paiements il contient."],
[/^pairs connectés$/i,"Les autres nœuds reliés au tien. Leurs vraies adresses ne sont pas montrées : chacun a un surnom d'animal."],
[/^ports$/i,"Un port est une porte d'entrée. P2P : pour les autres nœuds. RPC : pour ton nœud lui-même, à garder chez toi. Stratum : pour tes mineurs."],
[/^surveillance des forks/i,"Un fork, c'est quand la chaîne se sépare en deux versions. Ici on vérifie qu'aucune chaîne concurrente ne se forme."],
[/^point de contrôle/i,"Un bloc « verrouillé » dans le logiciel : plus personne ne peut réécrire l'histoire avant lui."],
[/^répartition des frais/i,"Les frais sont un petit pourboire payé aux mineurs. « sat/vB » = frais par octet : plus c'est haut, plus la transaction passe vite."],
[/^transactions \(/i,"« Txid » : le numéro d'identité de la transaction. « Taille vB » : sa place dans le bloc. « Attente » : depuis combien de temps elle patiente."],
[/^tes appareils/i,"Les mineurs reliés à ton pool. « en ligne » : ils ont envoyé un essai il y a peu."],
[/^connecter un mineur/i,"Dans l'interface de ton mineur, remplis ces 3 réglages : l'adresse du pool, ton adresse Radthal comme utilisateur, et un mot de passe quelconque."],
[/^dernières opérations/i,"« Minage » : récompense de bloc. « Reçu » et « Envoyé » : paiements. « conf. » : confirmations. Plus il y en a, plus c'est sûr."],
[/^messages dans la chaîne/i,"Tu peux graver un court message dans la chaîne. Il est public, lisible par tous, et ne peut plus être effacé."],
[/^horodater un document/i,"On grave l'empreinte du fichier (jamais le fichier lui-même) dans la chaîne : cela prouve qu'il existait à cette date."],
[/^mes horodatages/i,"La liste des documents que tu as horodatés avec ce nœud."]
];
function find(list,txt){for(var i=0;i<list.length;i++)if(list[i][0].test(txt))return list[i][1];return null;}
function toggler(btn,panel){btn.onclick=function(ev){ev.stopPropagation();ev.preventDefault();var open=panel.hidden;panel.hidden=!open;btn.setAttribute("aria-expanded",open?"true":"false");};}
function help(){
 var i,els=document.querySelectorAll(".card");
 for(i=0;i<els.length;i++){var c=els[i];if(c.hasAttribute("data-hw"))continue;var lab=c.querySelector(".lab");if(!lab)continue;
  var tx=find(CARDS,lab.textContent.trim());c.setAttribute("data-hw","1");if(!tx)continue;
  var b=$("button","why");b.type="button";b.setAttribute("aria-expanded","false");b.setAttribute("aria-label","C'est quoi ? "+lab.textContent.trim());
  var p=$("div","whyp",tx);p.hidden=true;toggler(b,p);c.append(b,p);}
 els=document.querySelectorAll(".sec>h2");
 for(i=0;i<els.length;i++){var h=els[i];if(h.hasAttribute("data-hw")||h.parentNode.hasAttribute("data-fold"))continue;
  var t2=find(SECTS,h.textContent.trim());h.setAttribute("data-hw","1");if(!t2)continue;
  var b2=$("button","why");b2.type="button";b2.setAttribute("aria-expanded","false");b2.setAttribute("aria-label","C'est quoi ? "+h.textContent.trim());
  var p2=$("div","whyp",t2);p2.hidden=true;toggler(b2,p2);h.append(b2);h.after(p2);}
}
/* tableaux : un intitule sur chaque cellule, pour les afficher en cartes sur telephone */
function tables(){
 var ts=document.querySelectorAll(".tw:not(.kv) table");
 for(var k=0;k<ts.length;k++){var rows=ts[k].rows,hr=null,i,j;
  for(i=0;i<rows.length;i++)if(rows[i].querySelector("th")){hr=rows[i];hr.classList.add("hd");break;}
  if(!hr)continue;
  var heads=[];for(j=0;j<hr.cells.length;j++)heads.push(hr.cells[j].textContent.trim());
  var ti=(heads.length>2&&/^(état|quand|statut|#|n°|âge)/i.test(heads[0]))?1:0;
  for(i=0;i<rows.length;i++){if(rows[i]===hr)continue;
   for(j=0;j<rows[i].cells.length;j++){var td=rows[i].cells[j];
    if(td.getAttribute("data-l")!==heads[j])td.setAttribute("data-l",heads[j]||"");
    if(j===ti){if(!td.hasAttribute("data-t"))td.setAttribute("data-t","1");}else if(td.hasAttribute("data-t"))td.removeAttribute("data-t");}}}
}
/* rubriques repliables : l'etat envoie fold = "open" ou "closed" pour une section */
function fold(s){
 if(!s||!s.sections)return;var reg2;try{reg2=reg;}catch(e){return;}
 s.sections.forEach(function(d){
  if(!d.fold)return;var rec=reg2[d.id];if(!rec||!rec.el||rec.el.hasAttribute("data-fold"))return;
  var h=rec.el.querySelector(":scope>h2");if(!h)return;
  rec.el.setAttribute("data-fold",d.fold==="open"?"open":"closed");
  h.setAttribute("role","button");h.tabIndex=0;h.setAttribute("aria-expanded",d.fold==="open"?"true":"false");
  var go=function(){var closed=rec.el.getAttribute("data-fold")==="closed";rec.el.setAttribute("data-fold",closed?"open":"closed");h.setAttribute("aria-expanded",closed?"true":"false");};
  h.onclick=go;h.onkeydown=function(e){if(e.key==="Enter"||e.key===" "){e.preventDefault();go();}};
 });
}
var queued=false;
function all(){queued=false;try{help();tables();}catch(e){}}
function later(){if(!queued){queued=true;(window.requestAnimationFrame||setTimeout)(all);}}
function start(){
 if(typeof render==="function"){var r0=render;render=function(s){r0(s);try{fold(s);}catch(e){}later();};}
 var root=document.getElementById("root")||document.body;
 if("MutationObserver" in window)new MutationObserver(later).observe(root,{childList:true,subtree:true});
 later();
}
if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",start);else start();
})();
"""


def apply(html):
    """Ajoute le style et le script communs a une page complete (une seule fois)."""
    if "/* ===== Style commun (ui_theme.py)" in html:
        return html
    html = html.replace("</style></head>", CSS + "</style></head>", 1)
    return html.replace("</script></body></html>", "</script><script>" + JS + "</script></body></html>", 1)


# ---- ranger les sections : l'essentiel d'abord, le reste replie
_MAIN = {"node": ("state", "height", "sync", "peers"),
         "dashboard": ("height", "nethash", "bal", "found"),
         "ckpool": ("h1", "workers", "found", "eta")}


def _split_cards(secs, sid, keep, title):
    out = []
    for s in secs:
        if s.get("id") == sid and s.get("type") == "cards":
            first = [i for i in s["items"] if i.get("id") in keep]
            rest = [i for i in s["items"] if i.get("id") not in keep]
            if first and rest:
                out.append(dict(s, items=first))
                out.append(dict(s, id=sid + "2", title=title, items=rest, fold="closed"))
                continue
        out.append(s)
    return out


def _fold(secs, sid, state="closed"):
    return [dict(s, fold=state) if s.get("id") == sid else s for s in secs]


def _move_after(secs, sid, after):
    """Place la section `sid` juste apres la section `after` (sans rien changer si l'une manque)."""
    ids = [s.get("id") for s in secs]
    if sid not in ids or after not in ids:
        return secs
    item = secs[ids.index(sid)]
    rest = [s for s in secs if s.get("id") != sid]
    pos = [s.get("id") for s in rest].index(after) + 1
    return rest[:pos] + [item] + rest[pos:]


def arrange(view, secs):
    """Range les sections d'une vue. Ne retire rien : ce qui est secondaire est seulement replie."""
    try:
        ids = [s.get("id") for s in secs]
        if view == "dashboard" and "stats" in ids:
            secs = _split_cards(secs, "stats", _MAIN["dashboard"], "Plus de chiffres")
            secs = _move_after(secs, "stats2", "miner")
            secs = _fold(secs, "checkpoint")
        elif view == "node" and "stats" in ids:
            secs = _split_cards(secs, "stats", _MAIN["node"], "Plus de chiffres")
            secs = _fold(secs, "ports")
            secs = _fold(secs, "peers")
        elif view == "wallet" and "msgs" in ids:
            secs = _fold(secs, "msgs")
        elif view == "ckpool" and "stats" in ids:
            secs = _split_cards(secs, "stats", _MAIN["ckpool"], "Plus de chiffres")
    except Exception:
        return secs
    return secs


def friendly_error(e):
    return ("Un souci est survenu dans cette page. Ton nœud et tes RDT ne sont pas touchés. Réessaie dans quelques secondes ; "
            "si ça continue, redémarre l'application Radthal. (Détail pour le dépannage : %s)" % e)
