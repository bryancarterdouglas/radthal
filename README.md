<p align="center">
  <img src="docs/logo-radthal.png" width="220" alt="Logo Radthal : un R bleu dans un cercle bleu, entouré de perles grises et de six points rouges">
</p>

<h1 align="center">Radthal</h1>

🇬🇧 [English version](README.en.md) · 🌐 [Site de présentation](https://bryancarterdouglas.github.io/radthal/)

Radthal est une crypto-monnaie expérimentale : un **fork de Bitcoin Core v31.1** avec les règles de Bitcoin
(SHA-256, ajustement de la difficulté tous les 2016 blocs, blocs de 10 minutes visés, halving tous les 210 000 blocs)
et sa propre chaîne, avec une différence de fond : une [part de 2 % pour le créateur](#la-part-du-développeur-2-) à partir du
bloc 25 000. Ce dépôt permet à **n'importe qui de faire tourner un nœud complet** et d'aider le réseau.

> Projet de bricoleur, sans aucune garantie. Radthal n'a aucun lien avec Bitcoin ni avec les développeurs de Bitcoin Core.
> Voir les [avertissements](#avertissements).

## Pourquoi Radthal ?

Sur Bitcoin, un mineur de salon n'a pratiquement aucune chance de trouver un bloc en solo : le réseau est des millions de fois plus
puissant que lui. Radthal reprend les mêmes règles sur une chaîne neuve et minuscule, où **un seul mineur domestique compte encore** et où
l'on peut tout observer de près : un nœud complet sur un ordinateur Linux ou un Raspberry Pi, un serveur de minage, un portefeuille, des alertes. C'est un
terrain d'expérience et d'apprentissage, pas un placement.

Pour comprendre le principe en images : la [vidéo de présentation](https://youtu.be/20HJ0tP18fI) (voix générée par ordinateur).

Ce qu'il faut savoir avant de t'y intéresser :

- **L'avantage est temporaire.** Si beaucoup de mineurs arrivent, la difficulté monte et la part de chacun baisse.
- **Le réseau est petit, donc fragile.** Le point de contrôle protège l'historique (voir plus bas), mais il repose sur la confiance
  dans le créateur du projet : ce n'est pas aussi décentralisé que Bitcoin.
- **Une part de 2 % de chaque récompense va au créateur du projet à partir du bloc 25 000** (règle annoncée à l'avance, voir
  [La part du développeur](#la-part-du-développeur-2-)).
- **Aucune valeur, aucun marché, aucune promesse.** Radthal n'est pas un investissement et ne doit jamais être présenté comme tel.

## Paramètres du réseau

| | |
|---|---|
| Base de code | Bitcoin Core **v31.1** + `radthal.patch` |
| Algorithme de minage | SHA-256 (les ASIC Bitcoin fonctionnent) |
| Magic bytes | `52 44 54 31` (« RDT1 ») |
| Port réseau (P2P) | **9333** |
| Adresses | bech32 `rdt1…` · base58 : préfixe 60 (adresses), 85 (scripts) |
| Bloc genesis | 2026-10-03 00:00 UTC · message « Radthal 03/Oct/2026 premier bloc » · nonce 2161066804 · récompense 50 |
| Hash du genesis | `00000000abe4c97c4b0efb25e556acfe8d76ffb08d2bbbe5bc5694f90459c198` |
| Merkle root du genesis | `2ee4c2f3be7d69f29ad3245f440a3af80cb3a290b6c2390b84ae82b680ab0c1e` |
| Différences de consensus | BIP34 actif dès le bloc 17 ; SegWit et Taproot actifs dès le départ ; pas de « travail minimum » ni de bloc de confiance préconfigurés ; **part du développeur de 2 % dès le bloc 25 000** |
| Part du développeur | à partir du bloc **25 000** : 2 % de la récompense de chaque bloc vont à l'adresse du créateur, écrite dans le code (voir [La part du développeur](#la-part-du-développeur-2-)) |
| Point de contrôle | bloc **27 500**, hash `00000000000006ebe8f5f729783cee9749c1f06cb284725509e8494a9e944749` (voir [Protection contre la réécriture](#protection-contre-la-réécriture-point-de-contrôle)) |

Le fichier `radthal.patch` fait foi : il contient toutes les modifications par rapport à Bitcoin Core v31.1.

## La part du développeur (2 %)

**À partir du bloc 25 000**, chaque bloc verse **2 % de sa récompense** à l'adresse du créateur du projet : 1 RDT sur les 50 RDT
d'un bloc (la part suit ensuite les halvings). Les 98 % restants vont au mineur. La quantité de RDT créée par bloc ne change pas :
la part est prélevée sur la récompense, rien n'est ajouté.

| | |
|---|---|
| Début | bloc **25 000** (les blocs d'avant ne changent pas) |
| Adresse | celle du créateur, écrite dans le code (fonction `GetDevFeeScript` de `radthal.patch`) |
| Montant | au moins 2 % de la récompense du bloc (hors frais de transaction) |

- **C'est public et vérifiable.** La règle est dans `radthal.patch` (fonctions `GetDevFeeAmount` et `GetDevFeeScript`) : à partir du
  bloc 25 000, un bloc dont la première transaction (la « coinbase ») ne verse pas cette part est refusé par les nœuds à jour
  (erreur `bad-cb-devfee`). Chaque bloc concerné contient donc une sortie vers l'adresse du créateur, visible dans l'explorateur de blocs.
- **Le bloc 25 000 est passé : la règle est active. Mets ton nœud à jour si ce n'est pas déjà fait** (`git pull && sudo docker compose up -d --build`, ou la recette de [MINER.md](MINER.md)).
  Un nœud qui n'est pas à jour accepte aussi des blocs sans cette part, que les nœuds à jour refusent : il se retrouverait sur une
  autre chaîne que le reste du réseau.
- **Si tu mines avec le `ckpool` de ce dépôt**, il verse la part tout seul (il prélève 2 % du total, frais compris) : il suffit de
  reconstruire son image (voir [MINER.md](MINER.md)). Un ancien `ckpool` produirait des blocs refusés à partir du bloc 25 000.
- **Si tu utilises un autre logiciel de minage**, la coinbase doit contenir une sortie vers l'adresse ci-dessus d'au moins le montant
  demandé. À partir du bloc 25 000, `getblocktemplate` donne le script et le montant dans le champ `devfee`, et `coinbasevalue`
  inclut cette part.
- **Pas d'accord avec cette règle ?** Radthal est un logiciel libre : tu peux garder l'ancienne version, mais tu suivras alors ta
  propre chaîne, séparée de celle-ci.

## Ubuntu : installation en un clic

Sur un ordinateur Ubuntu, le plus simple est le paquet **`.deb`** (un simple PC suffit, pas besoin de Raspberry Pi) : il installe l'application **Radthal** (une icône dans le menu, sa propre fenêtre,
sans navigateur) et un service qui fait tourner le nœud en arrière-plan, y compris au démarrage de l'ordinateur.

1. Télécharge le fichier `radthal_….deb` sur la [page des versions](https://github.com/bryancarterdouglas/radthal/releases/latest).
2. Dans un terminal : `cd ~/Téléchargements && sudo apt install ./radthal_*_all.deb`
3. Ouvre **Radthal** dans le menu des applications.

**Mises à jour** : à l'ouverture, l'application demande à GitHub s'il existe une version plus récente. Si oui, un bandeau propose
**Installer** (mot de passe demandé) ou **Plus tard**. Il faut la version 0.1.17 ou plus récente ; pour y arriver, installe-la une
dernière fois avec les deux étapes ci-dessus.

Cette application lance le nœud, le serveur de minage **ckpool** et les pages (Nœud, Tableau de bord, Mempool, ckpool, Portefeuille, Horodatage). Pour miner, branche un mineur SHA-256 (Avalon, Antminer, Bitaxe…) sur le port **3333** de l'ordinateur, avec ton adresse `rdt1…` (page Portefeuille) comme nom d'utilisateur : la page **ckpool** donne les réglages. Ce port sert uniquement à ton réseau local : ne le redirige jamais depuis ta box. Si le port 3333 est déjà pris (un autre ckpool lancé à la main, par exemple), le minage se désactive tout seul et la page ckpool l'explique : arrête l'autre, puis relance Radthal.

Docker est nécessaire : s'il manque, l'application propose de l'installer. Le premier démarrage télécharge le nœud tout fait (quelques
minutes, sans rien compiler). Testé sur une version récente d'Ubuntu ; les autres distributions ne sont pas testées. Tes données (chaîne,
portefeuille) sont dans le volume Docker `radthal_radthal-data`, le même que pour l'installation ci-dessous : si tu avais déjà lancé le
nœud avec `git clone`, arrête-le d'abord (`cd radthal && sudo docker compose down`, **sans** `-v`). Détails dans
[`packaging/ubuntu`](packaging/ubuntu/README.md).

Voici l'application sur Ubuntu (captures réelles d'un PC avec un nœud tout neuf : solde à zéro, adresse et QR code du portefeuille floutés).

| Nœud | Tableau de bord | Mempool |
|:---:|:---:|:---:|
| <a href="docs/ubuntu-noeud.jpg"><img src="docs/ubuntu-noeud.jpg" width="260" alt="Radthal sous Ubuntu : page du nœud (synchronisation, connexions, ports)"></a> | <a href="docs/ubuntu-tableau-de-bord.jpg"><img src="docs/ubuntu-tableau-de-bord.jpg" width="260" alt="Radthal sous Ubuntu : tableau de bord (derniers blocs, surveillance des forks, difficulté)"></a> | <a href="docs/ubuntu-mempool.jpg"><img src="docs/ubuntu-mempool.jpg" width="260" alt="Radthal sous Ubuntu : page mempool (transactions en attente)"></a> |
| **ckpool** | **Portefeuille** | **Horodatage** |
| <a href="docs/ubuntu-ckpool.jpg"><img src="docs/ubuntu-ckpool.jpg" width="260" alt="Radthal sous Ubuntu : page ckpool (mon mineur, hashrate, parts acceptées)"></a> | <a href="docs/ubuntu-portefeuille.jpg"><img src="docs/ubuntu-portefeuille.jpg" width="260" alt="Radthal sous Ubuntu : portefeuille (adresse de réception et QR code floutés)"></a> | <a href="docs/ubuntu-horodatage.jpg"><img src="docs/ubuntu-horodatage.jpg" width="260" alt="Radthal sous Ubuntu : horodatage d'un document"></a> |

(Clique sur une image pour l'agrandir.)

## Umbrel : installation en un clic

Sur un Umbrel (un Raspberry Pi par exemple), ajoute la boutique d'applications `https://github.com/bryancarterdouglas/umbrel-radthal` (App Store, les trois points, *Community App Stores*), puis installe **Radthal**. L'application lance le nœud, le serveur de minage ckpool et toutes les pages, sans rien compiler. Ce qui a été testé, le minage et la reprise d'un portefeuille existant sont expliqués dans le dépôt [Umbrel-radthal](https://github.com/bryancarterdouglas/umbrel-radthal).

<p align="center"><a href="docs/umbrel-accueil.jpg"><img src="docs/umbrel-accueil.jpg" width="520" alt="Écran d'accueil d'Umbrel avec l'application Radthal"></a><br><sub>L'application <b>Radthal</b> sur l'écran d'accueil d'Umbrel.</sub></p>

Pas sur Ubuntu ni sur Umbrel, ou tu préfères tout voir ? Continue avec l'installation ci-dessous.

## Ce qu'il te faut

- Un ordinateur ou un Raspberry Pi sous Linux avec **Docker** (et le plugin `docker compose`) et **Git** installés. Sur Ubuntu ou Debian, Git
  n'est pas toujours là : `sudo apt install git` (sans lui, `git clone` répond « commande introuvable »).
- 4 Go de RAM conseillés pour compiler (sinon mets `BUILD_JOBS=1` dans `.env`) et quelques Go libres.
- Une connexion internet. La chaîne est encore toute petite : la synchronisation prend quelques minutes.

## Installation

Première fois sur Linux ? Le [tutoriel vidéo pour débutant](https://youtu.be/NB6UsRZOKIE) (Linux, Umbrel, Docker, GitHub) montre
toutes les étapes ci-dessous, une par une.

```bash
sudo apt install git        # Ubuntu / Debian, seulement si git n'est pas encore installé
git clone https://github.com/bryancarterdouglas/radthal.git
cd radthal
cp env.example .env
```

Le fichier `.env` contient déjà la ligne `SEED_NODE=radthal-seed.duckdns.org:9333` : c'est l'adresse du nœud du créateur, le seul nœud
connu pour l'instant (voir « Nœuds connus » plus bas). **Tu n'as rien à changer** : laisse-la telle quelle. Tu ne la remplaces que si
un autre nœud Radthal en ligne apparaît dans « Nœuds connus » (adresse de la forme nom:port).

```bash
sudo docker compose up -d --build
```

Les commandes `docker` de ce guide commencent par `sudo`, nécessaire sous Ubuntu. Si ton compte est déjà dans le groupe `docker`, tu peux
l'enlever (pour ne plus en avoir besoin, voir [Dépannage](#dépannage) : « permission denied »).

La première fois, Docker **compile** Bitcoin Core : compte de quelques dizaines de minutes sur un PC à plus d'une heure
sur un Raspberry Pi. Ensuite, le démarrage est immédiat.

Pas d'ordinateur sous la main ? Un téléphone Android peut aussi faire tourner un nœud qui vérifie la chaîne (il n'est pas
joignable depuis l'extérieur) : voir **[NOEUD-TELEPHONE.md](NOEUD-TELEPHONE.md)**, procédure testée sur un seul modèle de téléphone.

## Vérifier que ça marche

```bash
sudo docker compose exec radthal radthal-cli getconnectioncount     # doit afficher 1 ou plus
sudo docker compose exec radthal radthal-cli getblockchaininfo       # "blocks" doit grimper puis suivre la chaîne
sudo docker compose exec radthal radthal-cli getblockhash 0          # doit afficher le hash du genesis ci-dessus
```

Si `getblockhash 0` affiche autre chose que le hash du tableau, tu n'es pas sur la bonne chaîne : ne continue pas.

Les logs en direct : `sudo docker compose logs -f radthal` (Ctrl+C pour quitter, le nœud continue de tourner).

**Les pages web** démarrent en même temps que le nœud. Ouvre dans ton navigateur : <http://localhost:3777> (le nœud),
`:3778` (tableau de bord), `:3779` (mempool), `:3781` (portefeuille), `:3782` (horodatage). Elles ne sont visibles que depuis ce PC.
Détails dans [L'interface](#linterface-facultatif).

## Créer un portefeuille

```bash
sudo docker compose exec radthal radthal-cli createwallet "monportefeuille"
sudo docker compose exec radthal radthal-cli -rpcwallet=monportefeuille getnewaddress
```

L'adresse obtenue commence par `rdt1`. **Sauvegarde ton portefeuille** (`backupwallet`) et garde la copie ailleurs que
sur la même machine : si le disque meurt, les coins sont perdus.

```bash
sudo docker compose exec radthal radthal-cli -rpcwallet=monportefeuille backupwallet /data/sauvegarde.dat
sudo cp "$(sudo docker volume inspect radthal_radthal-data --format '{{ .Mountpoint }}')/sauvegarde.dat" ./sauvegarde.dat
sudo chown $USER: sauvegarde.dat
```

Le fichier `sauvegarde.dat` apparaît dans le dossier `radthal` (24 576 octets environ). Cette copie passe par le disque et non par
`docker compose cp`, qui répond « permission denied » quand Docker a été installé avec snap (cas fréquent sous Ubuntu).

**Vérifie que la sauvegarde est bonne** en la restaurant sous un autre nom (rien n'est écrasé) :

```bash
sudo docker compose exec radthal radthal-cli restorewallet "test-restauration" /data/sauvegarde.dat
sudo docker compose exec radthal radthal-cli -rpcwallet=test-restauration getaddressesbylabel ""
sudo docker compose exec radthal radthal-cli unloadwallet "test-restauration"
```

La deuxième commande doit afficher la même adresse `rdt1…` que ton portefeuille d'origine. Le fichier `.dat` est une base de données
SQLite qui contient tes clés privées : ne l'ouvre pas dans un éditeur et ne l'envoie à personne.

## Recevoir un paiement : combien de confirmations ?

Chaque nouveau bloc au-dessus d'une transaction est une « confirmation ». Plus il y en a, plus il est difficile de réécrire la
transaction. Repères prudents (en supposant des blocs de 10 minutes) :

| Situation | Confirmations conseillées |
|---|---|
| Test entre amis, montant symbolique | 10 (environ 1 h 40) |
| Montant qui compte | 100 (environ 17 h) |
| Gros montant, ou échange contre un bien | 300 ou plus, ou attendre que le réseau ait grandi |

Ces chiffres ne sont pas magiques : tant que la puissance totale du réseau est faible, même 100 confirmations peuvent être
réécrites par quelqu'un qui dispose de beaucoup plus de puissance. Ils pourront baisser quand le réseau grandira.
Les blocs que tu mines toi-même ne sont dépensables qu'après 100 confirmations (règle de Bitcoin).

Pour voir où en est un paiement :

```bash
sudo docker compose exec radthal radthal-cli -rpcwallet=monportefeuille listtransactions "*" 5     # champ "confirmations"
sudo docker compose exec radthal radthal-cli -rpcwallet=monportefeuille gettransaction IDENTIFIANT_DE_LA_TRANSACTION
```

## Surveillance et alertes

Le service `watch` du `docker-compose.yml` démarre avec le nœud. Il vérifie toutes les 30 secondes (les branches concurrentes, toutes les 10 minutes si `TIPS_CHECK_MINUTES` est supérieur à 0 dans `.env`) et signale dans les logs
(`sudo docker compose logs -f watch`) :

- **plus de nouveau bloc** depuis `STALL_MINUTES` (120 par défaut) : le mineur est éteint, ckpool est planté…
- **chaîne réécrite** : les derniers blocs ont été remplacés (alerte à partir de 2 blocs, « urgente » à partir de 6) ;
- **branche concurrente** de 2 blocs ou plus, ou **bloc invalide** rejeté par le nœud ;
- **nœud isolé** (0 connexion pendant 15 minutes) ou **nœud injoignable**.

**Sur un nœud neuf**, la surveillance patiente 3 minutes avant de signaler « plus de nouveau bloc » : le nœud démarre au bloc genesis et doit
d'abord rattraper la chaîne. (Avec une ancienne version du script, une fausse alerte « plus de nouveau bloc depuis 881 h » pouvait s'afficher
tout de suite ; elle se refermait toute seule, et son conseil `maxtipage` est déjà appliqué par le `docker-compose.yml` : tu pouvais l'ignorer.)

Pour recevoir les alertes sur ton téléphone, installe l'application gratuite **ntfy**, abonne-toi à un sujet au nom difficile à
deviner (par exemple `radthal-3fa9c21b7d40`, c'est public : toute personne qui connaît le nom peut le lire), puis mets
`NTFY_URL=https://ntfy.sh/radthal-3fa9c21b7d40` dans `.env` et relance `sudo docker compose up -d`. Test :

```bash
sudo docker compose exec watch python /app/radthal_watch.py --test-notify
```

La recherche des branches concurrentes demande au nœud la liste de **toutes** ses branches mortes. Sur un nœud neuf, elle est
minuscule et `TIPS_CHECK_MINUTES=10` est parfait. Sur un nœud qui a miné ses premiers blocs à difficulté 1 (des milliers de blocs
par seconde), elle peut compter des centaines de milliers de lignes, et chaque demande fait grossir la mémoire du nœud d'environ
300 Mo sans jamais la rendre : mets alors `TIPS_CHECK_MINUTES=0`. Le script se désactive aussi tout seul au-delà de 2000 branches.
L'alerte « chaîne réécrite » n'en dépend pas.

Le script (`watch/radthal_watch.py`, sans dépendance) et ses tests (`python3 -m unittest watch/test_radthal_watch.py`) sont dans ce
dépôt. La surveillance **prévient**, elle n'empêche rien : face à une vraie attaque, il faut plus de puissance de minage honnête.

## Protection contre la réécriture (point de contrôle)

Bitcoin Core a retiré ses points de contrôle (checkpoints) ; `radthal.patch` en remet un, sous sa forme la plus simple : le bloc
**27 500** doit avoir exactement le hash du tableau ci-dessus, et une fois ce bloc connu, plus aucune branche ne peut se greffer
sous lui. Une chaîne concurrente, même bien plus puissante, qui ne passe pas par ce bloc ne peut donc plus réécrire l'historique
d'avant. Elle peut encore réécrire ce qui vient après : le point de contrôle protège le passé, pas les derniers blocs.

À savoir :

- **Il ne protège que les nœuds qui ont cette version.** Un nœud plus ancien suivrait toujours la chaîne d'un attaquant : mets à jour
  (`git pull && sudo docker compose up -d --build`).
- **C'est une règle de confiance** : le créateur du projet choisit quel bloc fait foi. C'est assumé pour une petite chaîne.
- Les en-têtes que ton nœud connaît déjà ne sont jamais revérifiés, une mise à jour ne touche donc pas à ta chaîne existante.
- Pour l'avancer plus tard : changer `RADTHAL_CHECKPOINT_HEIGHT` et `RADTHAL_CHECKPOINT_HASH` dans `radthal.patch` (fichier
  `src/validation.cpp`) et recompiler. Choisis un bloc enterré sous au moins 100 blocs, jamais un des tout derniers.

Vérifier que ton nœud est sur la bonne chaîne à cet endroit (doit afficher le hash du tableau) :

```bash
sudo docker compose exec radthal radthal-cli getblockhash 27500
```

## Et les ordinateurs quantiques ?

Un ordinateur quantique assez puissant pourrait un jour retrouver la clé privée d'une adresse à partir de sa clé publique. Il
n'existe pas aujourd'hui, et les spécialistes ne sont pas d'accord sur la date : quelques années ou plusieurs décennies. Le minage
(SHA-256) n'est pas visé de la même façon : le risque porte sur les **signatures**.

Où en est Radthal, honnêtement :

- **Radthal a les mêmes signatures que Bitcoin** (c'est un fork de Bitcoin Core). Il a donc le même risque que Bitcoin, ni plus ni
  moins : il n'est pas protégé en plus.
- **La clé publique reste cachée tant qu'une adresse n'a rien dépensé.** Les adresses du portefeuille (type bech32, le réglage par
  défaut de Bitcoin Core, que Radthal ne change pas) et celle de la part de 2 % ne montrent qu'une empreinte : la clé publique
  n'apparaît sur la chaîne qu'au moment d'une dépense. Ne réutilise donc pas une adresse après l'avoir dépensée ; le portefeuille met
  la monnaie rendue sur une adresse neuve.
- **Pas de cryptographie maison.** Inventer sa propre protection serait plus dangereux que le risque. Radthal prévoit de suivre ce
  que Bitcoin Core validera (la proposition BIP-360 et ses suites, encore en discussion et sans date d'activation), puis de le
  reprendre **après relecture**.
- **Ce jour-là, il faudra mettre à jour tous les nœuds**, comme pour toute règle de consensus. La règle des 2 % est écrite pour un
  type d'adresse précis : elle devra être adaptée en même temps.
- L'avancement chez Bitcoin est suivi chaque mois.

## Aider le réseau : ouvrir le port 9333

Par défaut ton nœud se connecte aux autres, mais personne ne peut se connecter à lui. Pour renforcer le réseau, redirige
le port **TCP 9333** de ta box vers ta machine. N'ouvre **que** ce port : jamais le RPC (8332 par défaut), qui donne accès au
portefeuille. Ouvrir le port rend ton adresse IP visible aux autres nœuds.

**Comment les nœuds se trouvent.** Un nœud Bitcoin ouvre une dizaine de connexions vers d'autres nœuds, choisis dans une liste
d'adresses. Cette liste vient de serveurs DNS et d'adresses écrites dans le programme, puis des voisins eux-mêmes, qui s'échangent
les adresses qu'ils connaissent. Seuls les nœuds dont le port est ouvert y figurent : les autres (la majorité, derrière une box)
ne font que se connecter vers eux.

**Où en est Radthal.** Radthal n'a ni serveur DNS ni liste intégrée (`-dnsseed=0`, `-fixedseeds=0`), et pour l'instant un seul nœud
a son port ouvert : celui du créateur, le « nœud de départ » (`radthal-seed.duckdns.org:9333`). La liste ne contient donc qu'une
adresse et tous les nœuds se connectent à celui-là : le réseau forme une **étoile**. Les blocs circulent bien (le nœud de départ les
relaie à tout le monde), mais deux nœuds ne se voient pas directement, et si le nœud de départ s'éteint, les autres ne se trouvent
plus. Ce n'est pas une limite du programme : les règles sont celles de Bitcoin (125 connexions au plus, dont une dizaine que le
nœud ouvre lui-même).

**Comment aider.** Si tu ouvres le port 9333, ton nœud peut devenir un deuxième point d'entrée : les nouveaux nœuds apprennent
son adresse par le nœud de départ et s'y connectent directement. Ce fonctionnement n'est pas encore éprouvé sur Radthal ; on le
vérifiera avec le premier nœud ouvert qui se présentera. Si tu en fais tourner un, ouvre une « issue » (voir « Nœuds connus ») :
on l'ajoute à la liste, ce qui sert de nœud de départ de secours.

## Miner

Radthal utilise SHA-256, comme Bitcoin : un mineur ASIC pour Bitcoin convient. Plus il y a de mineurs honnêtes, plus la chaîne est
difficile à réécrire. Le guide pas à pas (nœud + serveur de minage `ckpool`) est dans **[MINER.md](MINER.md)**.

## L'interface (facultatif)

Pour suivre et utiliser son nœud sans ligne de commande, Radthal a de petites pages web. Avec l'installation Docker de ce guide, elles
démarrent en même temps que le nœud : il n'y a rien de plus à installer (Python, aucune bibliothèque). Sur Umbrel, c'est l'application **Radthal**
du dépôt [Umbrel-radthal](https://github.com/bryancarterdouglas/umbrel-radthal), en un clic.

| Page | Adresse (sur ce PC) |
|---|---|
| Nœud | <http://localhost:3777> |
| Tableau de bord | <http://localhost:3778> |
| Mempool | <http://localhost:3779> |
| Portefeuille | <http://localhost:3781> |
| Horodatage | <http://localhost:3782> |

Par défaut, ces adresses ne marchent que **depuis l'ordinateur du nœud**. Pour les ouvrir depuis un autre appareil de ton réseau, mets
`UI_BIND=0.0.0.0` dans `.env` (voir `env.example`) : tant que ton portefeuille n'est pas protégé par un mot de passe, toute personne de
ton réseau pourrait alors y envoyer tes RDT. La page **ckpool** n'est pas lancée par défaut : elle sert à ceux qui minent avec ckpool
(ajoute `ckpool` à `UI_VIEWS` dans `.env`, ou utilise l'application Umbrel).

Les pages n'acceptent que les adresses IP et les noms du réseau local (`.local`, `.lan`…) : un site pirate ne peut donc pas se servir de ton
navigateur pour parler à ton nœud. Si tu les ouvres avec un vrai nom de domaine, ajoute-le dans `ALLOWED_HOSTS` (voir `env.example`).

**Quatre pages pour regarder** : **nœud**, **tableau de bord**, **mempool** et **ckpool**. Elles se mettent à jour toutes les
3 secondes et ne servent qu'à **regarder** : elles ne touchent ni au nœud ni au portefeuille (seule exception : la liste de tes mineurs, que tu ajoutes toi-même, est mémorisée). Les captures du tableau de bord et de ckpool montrent des mineurs de démonstration (chiffres d'exemple, aucun vrai compte) ; celle du nœud vient d'un nœud en marche (adresse du réseau local remplacée).
Chaque mineur a sa propre « carte graphique » (température, mode, ventilateurs) : les ventilateurs animés sont une illustration, les chiffres viennent du nœud, de ckpool et de ton mineur.

| Tableau de bord | ckpool (le minage) | Nœud |
|:---:|:---:|:---:|
| <a href="docs/interface-tableau-de-bord.jpg"><img src="docs/interface-tableau-de-bord.jpg" width="260" alt="Tableau de bord Radthal : derniers blocs, surveillance des forks, difficulté, puissance du réseau, mon mineur"></a> | <a href="docs/interface-ckpool.jpg"><img src="docs/interface-ckpool.jpg" width="260" alt="Page ckpool : mon mineur, hashrate, parts acceptées, appareils, connexion d'un mineur"></a> | <a href="docs/interface-noeud.jpg"><img src="docs/interface-noeud.jpg" width="260" alt="Page du nœud : synchronisation, connexions, pairs, ports"></a> |

| La carte d'un mineur (ordinateur) | Une carte par mineur (téléphone : on glisse) |
|:---:|:---:|
| <a href="docs/interface-carte-mineur.jpg"><img src="docs/interface-carte-mineur.jpg" width="430" alt="Carte du mineur Salon : température, mode, ventilateurs, et liste des mineurs reliés"></a> | <a href="docs/interface-cartes-telephone.jpg"><img src="docs/interface-cartes-telephone.jpg" width="330" alt="Sur téléphone : une carte par mineur (Salon, Garage, Bureau)"></a> |

(Clique sur une image pour l'agrandir.)

**Deux pages qui agissent** : elles demandent le mot de passe du portefeuille à chaque action une fois qu'il est protégé (les clés
restent dans le nœud, les pages ne les voient jamais) :

- **Radthal Wallet** : solde, adresse de réception avec QR code, envoi de RDT (aperçu puis confirmation), historique, sauvegarde,
  protection du portefeuille par un mot de passe (à faire avant d'envoyer quoi que ce soit) et **messages dans la chaîne**.
- **Radthal Horodatage** : prouver qu'un document existait, sous cette forme exacte, à la date d'un bloc.

L'horodatage et les messages écrivent dans la chaîne par une sortie de données (`OP_RETURN`), que le programme du nœud accepte par défaut.
L'auteur les a essayés de bout en bout sur son propre nœud (envoi, confirmation dans un bloc, vérification).

| Radthal Wallet : messages | Radthal Horodatage |
|:---:|:---:|
| <a href="docs/interface-portefeuille-messages.jpg"><img src="docs/interface-portefeuille-messages.jpg" width="300" alt="Radthal Wallet : écrire un message de 280 caractères au plus et lire les messages trouvés dans la chaîne"></a> | <a href="docs/interface-horodatage.jpg"><img src="docs/interface-horodatage.jpg" width="300" alt="Radthal Horodatage : horodater un document, vérifier un document, liste des horodatages avec leur certificat"></a> |

(Captures du nœud de l'auteur, sur téléphone, découpées : le solde, l'adresse et le QR code du portefeuille ne sont pas montrés.)

*L'horodatage.* La page calcule l'empreinte du document (SHA-256) **dans ton navigateur** ; le document ne quitte jamais ton
appareil et seule l'empreinte (36 octets) est écrite dans la chaîne, pour environ 0,0000017 RDT de frais. Une fois le bloc trouvé, tu
télécharges un certificat (petit fichier `.json`) : avec le document exact, il permet à quelqu'un d'autre de vérifier l'horodatage
sur son propre nœud. Ce que ça prouve : un document identique existait au plus tard à la date du bloc. Ce que ça ne prouve pas :
qui l'a écrit, ni l'heure exacte (l'heure d'un bloc est fixée par son mineur). La chaîne est petite et le mineur de l'auteur la fait
avancer : pour un vrai litige, double la preuve avec un service reconnu. Changer une seule lettre du document change l'empreinte.

*Les messages.* On peut écrire un court message (280 caractères au plus) dans la chaîne. **Un message est public et définitif** :
tous ceux qui ont un nœud Radthal peuvent le lire, personne ne peut l'effacer ni le modifier. N'y mets jamais rien de personnel. La
page affiche aussi les messages des 3 000 derniers blocs, écrits par n'importe qui : ils ne sont ni vérifiés ni modérés, et seul le
texte est affiché (jamais de lien cliquable, d'image ni de code). Les photos et les vidéos ne passent pas : seule une petite
quantité de texte peut être écrite.

*Premier lancement du portefeuille.* Si le nœud n'a pas encore de portefeuille, la page Portefeuille te propose de le **créer d'un clic**
(nom par défaut `monportefeuille`, changeable avec `WALLET_NAME` dans `.env`). Pense ensuite à le protéger par un mot de passe, puis à faire
une sauvegarde (voir [Créer un portefeuille](#créer-un-portefeuille)).

Les pages sont en HTTP : ne les expose jamais sur Internet. Le code des pages est dans le dossier [`interface/`](interface/) ; l'application
Umbrel (et les anciennes applications séparées, faites pour le Raspberry Pi de l'auteur) est dans le dépôt
**[Umbrel-radthal](https://github.com/bryancarterdouglas/umbrel-radthal)**.

## Nœuds connus

| Adresse | Remarque |
|---|---|
| `radthal-seed.duckdns.org:9333` | nœud du créateur |

Tu fais tourner un nœud ouvert au public ? Ouvre une « issue » pour qu'on l'ajoute à la liste.

## Mettre à jour / arrêter

```bash
sudo docker compose stop            # arrêt propre (le nœud sauvegarde son état)
sudo docker compose up -d           # redémarrage
git pull && sudo docker compose up -d --build     # mise à jour du dépôt
```

**Mets à jour si ce n'est pas déjà fait** : depuis le bloc 25 000 (passé), la [part du développeur](#la-part-du-développeur-2-) est une règle du réseau, et un nœud qui n'est pas à jour se sépare des autres.

Tes données (chaîne et portefeuille) sont dans le volume Docker `radthal_radthal-data` et survivent aux mises à jour.

## Dépannage

- **0 connexion** : l'adresse `SEED_NODE` est fausse ou le nœud est hors ligne. Vérifie dans `sudo docker compose logs radthal`.
  Si tu fais tourner deux nœuds chez toi, sur la même box, le second peut ne pas réussir à joindre le premier par son adresse publique :
  mets alors dans `SEED_NODE` l'adresse locale du premier (du type `192.168.x.x:9333`).
- **La compilation s'arrête sans message ou avec « Killed »** : manque de mémoire. Mets `BUILD_JOBS=1` dans `.env`.
- **`docker compose` introuvable** : installe le plugin Compose, ou utilise `docker-compose` (avec un tiret).
- **Le service `init` s'arrête avec `exit 255`** : Docker installé avec snap refuse la protection `no-new-privileges`. L'application
  Ubuntu s'en charge toute seule (à partir de la version 0.1.19). Si tu as installé avec ce guide, retire-la :
  `sed -i '/security_opt:/,+1d' docker-compose.yml`, puis relance avec `sudo docker compose up -d`.
- **`permission denied while trying to connect to the docker API at unix:///var/run/docker.sock`** : ton utilisateur n'a pas le droit
  d'utiliser Docker. Solution durable : `sudo usermod -aG docker $USER`, puis `newgrp docker` (ou ferme et rouvre ta session), et relance.
  Solution rapide : garde `sudo` devant chaque commande `docker`, comme dans ce guide.
- **Une page web ne s'ouvre pas (`localhost:3777`…)** : vérifie que le service `interface` tourne (`sudo docker compose ps`) et regarde
  ses messages : `sudo docker compose logs interface`. Après une mise à jour, relance avec `sudo docker compose up -d --build`. Si la
  page affiche « Le nœud ne répond pas », le nœud vient de démarrer ou est arrêté : attends une minute, puis `sudo docker compose ps`.
- **`git : commande introuvable`** (puis « cd : radthal : aucun fichier ou dossier » et « cp : impossible d'évaluer env.example ») : Git
  n'est pas installé, donc le dossier `radthal` n'a pas été téléchargé. Tape `sudo apt install git`, puis refais les trois premières lignes.
- **Le nœud dit « initial sync » alors qu'il est à jour, et plus aucun bloc n'est miné** : le dernier bloc a plus de 24 heures
  (coupure de courant, mineur éteint…), et Bitcoin Core refuse alors de fournir du travail aux mineurs. Le `docker-compose.yml` de ce
  README applique déjà les réglages `-maxtipage=315360000` et `-minimumchainwork`. Si tu as lancé ton nœud à la main (voir [MINER.md](MINER.md)), ajoute
  `maxtipage=315360000` et `minimumchainwork` (valeur dans [MINER.md](MINER.md)) à son `bitcoin.conf` et redémarre-le.

## Avertissements

- Radthal est un projet expérimental, sans valeur garantie. Ne promets jamais de gains à quelqu'un.
- Une chaîne jeune avec peu de puissance de minage est fragile : un mineur plus puissant peut réécrire les derniers blocs.
- Tu es seul responsable de tes clés et de tes sauvegardes.
- Un message écrit dans la chaîne est public et définitif. Un horodatage Radthal ne remplace pas un service reconnu en cas de litige.
- Aucune relation avec Bitcoin ou ses développeurs. Le code vient de [Bitcoin Core](https://github.com/bitcoin/bitcoin) (licence MIT).

---

## English summary

Radthal is an experimental fork of **Bitcoin Core v31.1** with Bitcoin's rules (SHA-256, 2016-block difficulty retarget,
10-minute target, 210,000-block halving) on its own chain, with one open difference: from block 25,000 on, 2% of every block reward
goes to the creator's address, written in the code (`GetDevFeeScript` in `radthal.patch`; a consensus rule, announced in advance; see the French
section "La part du développeur"; block 25,000 has passed, so update your node if you have not yet). This repository builds a full node with Docker:
`cp env.example .env`, set `SEED_NODE` to a running node, then `sudo docker compose up -d --build`.
On Bitcoin, a home miner has practically no chance of finding a block solo; on this tiny new chain a single home miner still matters
(for as long as few people mine), which makes it a hands-on learning playground, not an investment.
A one-click Umbrel app (node, ckpool mining server and web pages): node, dashboard, mempool and ckpool views, plus a wallet
with short public on-chain messages (OP_RETURN, 280 characters) and a document timestamping page (SHA-256 fingerprint computed in the
browser, only the hash goes on-chain).
P2P port **9333**; never expose the RPC port. Genesis hash:
`00000000abe4c97c4b0efb25e556acfe8d76ffb08d2bbbe5bc5694f90459c198`. Experimental software, no warranty, no affiliation with Bitcoin.
Videos (in French, computer-generated voice): [overview](https://youtu.be/20HJ0tP18fI) and [step-by-step install tutorial](https://youtu.be/NB6UsRZOKIE).

Licence : MIT (voir `LICENSE`).
