# Miner Radthal en solo (ckpool)

🇬🇧 [English version](MINER.en.md)

Radthal se mine en SHA-256 : un mineur ASIC pour Bitcoin (Avalon, Antminer, Bitaxe…) convient. Il ne se branche pas
directement sur le nœud : il passe par **ckpool**, un petit serveur de minage qui tourne à côté du nœud. En mode « solo »,
quand ton mineur trouve un bloc, **98 % de la récompense vont à ton adresse** `rdt1…` et **2 % à l'adresse du créateur**
du projet (règle du réseau à partir du bloc 25 000, voir « La part du développeur » dans le [README](README.md)). `ckpool` s'occupe
tout seul de ce partage.

Plus il y a de mineurs honnêtes, plus la chaîne est difficile à réécrire : miner aide vraiment le réseau.

> **Avec l'application Ubuntu (paquet `.deb`) ou l'application Umbrel, ckpool est déjà inclus** : rien de ce qui suit n'est à faire, il suffit de brancher le mineur sur le port 3333 (la page ckpool donne les réglages). Ce guide sert à ceux qui montent tout à la main.

> Cette recette est celle du créateur du projet (Linux, Docker, nœud et ckpool sur la même machine, en « réseau hôte »).
> Elle remplace l'installation `docker compose` du README : ne lance pas les deux sur la même machine, ils utilisent
> le même port 9333.

## Avant de commencer

- Les commandes sont à taper sur la machine Linux qui fera tourner le nœud, dans le dossier de ce dépôt.
- Il te faut l'adresse d'un nœud Radthal en ligne (voir « Nœuds connus » du README). Sans connexion à un autre nœud,
  Bitcoin Core refuse de fournir du travail aux mineurs.
- Ne rends jamais accessibles depuis internet le port **3333** (mineurs) ni **8332** (RPC). Seul **9333** peut l'être.

## 1. Le nœud

```bash
docker build -t radthal .
mkdir -p ~/radthal-data
```

Crée le fichier `~/radthal-data/bitcoin.conf` (remplace le mot de passe et l'adresse du nœud) :

```bash
cat > ~/radthal-data/bitcoin.conf <<'CONF'
server=1
rpcuser=radthal
rpcpassword=CHOISIS-UN-LONG-MOT-DE-PASSE
dnsseed=0
fixedseeds=0
addnode=ADRESSE_DU_NOEUD:9333
maxtipage=315360000
minimumchainwork=000000000000000000000000000000000000000000000000278424e424e42244
CONF
sudo chown -R 1000:1000 ~/radthal-data && sudo chmod 600 ~/radthal-data/bitcoin.conf
```

Lance le nœud :

```bash
docker run -d --name radthal --restart unless-stopped --network host -v ~/radthal-data:/data radthal
```

Attends quelques minutes, puis vérifie : `docker exec radthal radthal-cli getconnectioncount` doit afficher 1 ou plus, et
`docker exec radthal radthal-cli getblockchaininfo` doit montrer `blocks` qui rattrape la chaîne.

## 2. Ton adresse de réception

```bash
docker exec radthal radthal-cli createwallet minage
docker exec radthal radthal-cli -rpcwallet=minage getnewaddress
```

Note l'adresse (elle commence par `rdt1`). Sauvegarde le portefeuille (voir le README, « Créer un portefeuille »).

## 3. ckpool

```bash
docker build -t ckpool -f mining/Dockerfile.ckpool mining
cp mining/ckpool.conf.example ~/ckpool.conf
nano ~/ckpool.conf
```

Dans `~/ckpool.conf`, remplace `MOT_DE_PASSE_RPC` par le mot de passe du `bitcoin.conf` et `rdt1_TON_ADRESSE` par ton adresse.
Garde le reste tel quel, en particulier la ligne `"donation": 2` : c'est la part du développeur, **obligatoire à partir du bloc
25 000** (le `ckpool` de ce dépôt la force à 2 % au minimum, mais autant que le fichier le dise). Puis :

```bash
mkdir -p ~/ckpool-logs
docker run -d --name ckpool --restart unless-stopped --network host \
  -v ~/ckpool.conf:/ckpool.conf:ro -v ~/ckpool-logs:/ckpool/logs ckpool
docker logs ckpool --tail 20
```

## 4. Le mineur

Dans l'interface web de ton mineur, renseigne un serveur (pool) :

| Champ | Valeur |
|---|---|
| URL | `stratum+tcp://ADRESSE_IP_DE_TA_MACHINE:3333` |
| Utilisateur | ton adresse `rdt1…` (tu peux ajouter `.nom` derrière, ex. `rdt1….avalon1`) |
| Mot de passe | `x` |

Quand le mineur trouve un bloc, `docker logs ckpool` affiche `BLOCK ACCEPTED`.

**Voir la température, le mode et les ventilateurs (facultatif).** Dans la section « Mon mineur » de l'interface, tape l'adresse
de ton mineur sur ton réseau maison (par exemple `192.168.1.50`), avec si tu veux un nom (« Salon », « Garage »…). Tu peux en
ajouter jusqu'à 8 : chaque mineur a sa propre carte, et tu fais glisser la carte vers la gauche ou la droite (doigt, souris, flèches
ou petits points) pour passer de l'un à l'autre, sans encombrer la page. La carte affiche sa température, son mode (bas, moyen,
haut) et la vitesse de ses ventilateurs. La marque est reconnue toute seule : **Avalon** (testé sur une Nano 3S),
**Antminer** et **Bitaxe** (écrits d'après la documentation publique de leur API, pas encore testés sur un vrai mineur ; ils
affichent la fréquence à la place du mode). La page ne fait que lire : elle ne change jamais un réglage du mineur, n'accepte que
des adresses de ton réseau maison (`192.168.x.x`, `10.x.x.x`, `172.16.x.x` à `172.31.x.x`) et ne garde les adresses que sur ta machine
(elles ne s'affichent jamais dans la page). Un mineur injoignable s'éteint sur sa carte au bout de quelques secondes ; le bouton
« Retirer » l'enlève de la liste.

## À savoir

- **La ligne `maxtipage=315360000` est indispensable pour un mineur.** Bitcoin Core se croit « en synchronisation initiale » dès
  que son dernier bloc a plus de 24 heures, et dans ce cas il refuse de fournir du travail à ckpool (message
  `Bitcoin Core is in initial sync and waiting for blocks...` puis `No bitcoinds active!`). Sur Bitcoin ça n'arrive jamais ; sur
  une petite chaîne, une coupure de courant ou un mineur éteint plus d'un jour suffit, et personne ne peut plus miner le bloc
  suivant. Cette ligne désactive ce blocage. Si ton nœud tourne déjà sans elle : ajoute-la au `bitcoin.conf`, puis
  `docker restart -t 120 radthal` (et `docker restart ckpool` si les mineurs ne reviennent pas tout seuls).
  La ligne `minimumchainwork=000000000000000000000000000000000000000000000000278424e424e42244` va avec elle : sans elle, un nœud neuf ne se croirait plus jamais « en synchronisation » pendant
  qu'il télécharge la chaîne. Avec elle, il reste en synchronisation jusqu'à avoir rattrapé ce niveau de travail cumulé (valeur relevée
  le 25 octobre 2026 sur un bloc d'environ 1 000 blocs sous la tête), puis `maxtipage` prend le relais. Ne mets jamais une valeur plus grande
  que celle de ta chaîne : le nœud resterait « en synchronisation » pour toujours.
- **Le bloc 25 000 est passé : si ce n'est pas déjà fait, reconstruis l'image `ckpool` et mets le nœud à jour** (`docker build -t radthal .` et
  `docker build -t ckpool -f mining/Dockerfile.ckpool mining`, puis recrée les deux conteneurs avec les commandes ci-dessus).
  Sans cela, tes blocs sont refusés par les nœuds à jour.
- Après un long arrêt, la difficulté ne change pas tout de suite : elle ne se réajuste qu'au prochain palier de 2016 blocs, et
  baissera alors un peu, puisque la période aura paru lente.
- La difficulté s'ajuste tous les 2016 blocs, comme Bitcoin : un petit mineur peut attendre longtemps avant de trouver un bloc
  tant que la difficulté est élevée. C'est du minage en loterie.
- Les blocs minés ne sont dépensables qu'après 100 confirmations (règle de Bitcoin).
- Si les blocs ne défilent plus alors que le mineur tourne, regarde d'abord `docker logs ckpool --tail 50` et `docker logs radthal --tail 50`.
  Active aussi la surveillance (README, « Surveillance et alertes »).
