<p align="center">
  <img src="docs/logo-radthal.png" width="220" alt="Radthal logo: a blue R in a blue circle, surrounded by grey pearls and six red dots">
</p>

<h1 align="center">Radthal</h1>

🇫🇷 [Version française](README.md) (the reference text: if the two ever differ, the French one wins) · 🌐 [Project website](https://bryancarterdouglas.github.io/radthal/)

Radthal is an experimental cryptocurrency: a **fork of Bitcoin Core v31.1** with Bitcoin's rules (SHA-256, difficulty retarget every
2016 blocks, 10-minute block target, halving every 210,000 blocks) and its own chain, with one open difference: a
[2% share for the creator](#the-developer-share-2) from block 25,000 on. This repository lets **anyone run a full node** and help the
network.

> A tinkerer's project, with no guarantee of any kind. Radthal has no connection with Bitcoin or the Bitcoin Core developers.
> See the [warnings](#warnings).

## Why Radthal?

On Bitcoin, a home miner has practically no chance of finding a block solo: the network is millions of times more powerful. Radthal
reuses the same rules on a new, tiny chain where **a single home miner still matters** and where everything can be observed up
close: a full node on a Linux computer or a Raspberry Pi, a mining server, a wallet, alerts. It is a playground for experimenting and learning, **not an
investment**.

To understand the idea in pictures, see the [presentation video](https://youtu.be/20HJ0tP18fI) (in French, computer-generated voice).

What to know before getting interested:

- **The advantage is temporary.** If many miners arrive, the difficulty goes up and everyone's share goes down.
- **The network is small, hence fragile.** The checkpoint protects the history (see below), but it relies on trusting the project's
  creator: this is not as decentralized as Bitcoin.
- **2% of every block reward goes to the project's creator from block 25,000 on** (a rule announced in advance, see
  [The developer share](#the-developer-share-2)).
- **No value, no market, no promise.** Radthal is not an investment and must never be presented as one.

## Network parameters

| | |
|---|---|
| Code base | Bitcoin Core **v31.1** + `radthal.patch` |
| Mining algorithm | SHA-256 (Bitcoin ASICs work) |
| Magic bytes | `52 44 54 31` ("RDT1") |
| Network (P2P) port | **9333** |
| Addresses | bech32 `rdt1…` · base58: prefix 60 (addresses), 85 (scripts) |
| Genesis block | 2026-10-03 00:00 UTC · message "Radthal 03/Oct/2026 premier bloc" · nonce 2161066804 · reward 50 |
| Genesis hash | `00000000abe4c97c4b0efb25e556acfe8d76ffb08d2bbbe5bc5694f90459c198` |
| Genesis merkle root | `2ee4c2f3be7d69f29ad3245f440a3af80cb3a290b6c2390b84ae82b680ab0c1e` |
| Consensus differences | BIP34 active from block 17; SegWit and Taproot active from the start; no preconfigured "minimum work" or trusted block; **2% developer share from block 25,000** |
| Developer share | from block **25,000**: 2% of each block's reward goes to the creator's address, written in the code (see [The developer share](#the-developer-share-2)) |
| Checkpoint | block **27,500**, hash `00000000000006ebe8f5f729783cee9749c1f06cb284725509e8494a9e944749` (see [Protection against rewriting](#protection-against-rewriting-checkpoint)) |

The `radthal.patch` file is authoritative: it contains every change relative to Bitcoin Core v31.1.

## The developer share (2%)

**From block 25,000 on**, every block pays **2% of its reward** to the project creator's address: 1 RDT out of a block's 50 RDT
(the share then follows the halvings). The remaining 98% goes to the miner. The amount of RDT created per block does not change: the
share is taken out of the reward, nothing is added.

| | |
|---|---|
| Starts | block **25,000** (earlier blocks are unchanged) |
| Address | the creator's, written in the code (function `GetDevFeeScript` in `radthal.patch`) |
| Amount | at least 2% of the block reward (excluding transaction fees) |

- **It is public and verifiable.** The rule is in `radthal.patch` (functions `GetDevFeeAmount` and `GetDevFeeScript`): from block
  25,000 on, a block whose first transaction (the "coinbase") does not pay this share is rejected by up-to-date nodes (error
  `bad-cb-devfee`). Every affected block therefore contains an output to the creator's address, visible in the block explorer.
- **Block 25,000 has passed: the rule is active. Update your node if you have not yet** (`git pull && sudo docker compose up -d --build`, or the recipe in [MINER.en.md](MINER.en.md)).
  A node that is not up to date also accepts blocks without this share, which up-to-date nodes reject: it would end up on a
  different chain from the rest of the network.
- **If you mine with this repository's `ckpool`**, it pays the share by itself (it takes 2% of the total, fees included): just
  rebuild its image (see [MINER.en.md](MINER.en.md)). An old `ckpool` would produce blocks that get rejected from block 25,000 on.
- **If you use other mining software**, the coinbase must contain an output to the address above of at least the required amount.
  From block 25,000 on, `getblocktemplate` gives the script and the amount in the `devfee` field, and `coinbasevalue` includes this
  share.
- **Disagree with this rule?** Radthal is free software: you can keep the old version, but you will then follow your own chain,
  separate from this one.

## Ubuntu: one-click install

On an Ubuntu computer, the simplest way is the **`.deb`** package (an ordinary PC is enough, no Raspberry Pi needed): it installs the **Radthal** application (a menu icon, its own window, no browser)
and a service that runs the node in the background, including at boot.

1. Download the `radthal_….deb` file from the [releases page](https://github.com/bryancarterdouglas/radthal/releases/latest).
2. In a terminal: `cd ~/Downloads && sudo apt install ./radthal_*_all.deb`
3. Open **Radthal** from the applications menu.

**Updates**: when it opens, the application asks GitHub whether a newer version exists. If so, a banner offers **Installer**
(install, your password is asked) or **Plus tard** (later). This needs version 0.1.17 or newer; to get there, install it one last
time with the two steps above.

This application runs the node, the **ckpool** mining server and the pages (Node, Dashboard, Mempool, ckpool, Wallet, Timestamping). To mine, point a SHA-256 miner (Avalon, Antminer, Bitaxe...) at port **3333** of the computer, with your `rdt1...` address (Wallet page) as the user name: the **ckpool** page shows the settings. This port is meant for your local network only: never forward it from your router. If port 3333 is already taken (a `ckpool` started by hand, for example), mining switches itself off and the ckpool page says so: stop the other one, then restart Radthal.

Docker is required: if it is missing, the application offers to install it. The first start downloads the ready-made node (a few
minutes, nothing to compile). Tested on a recent Ubuntu release; other distributions are untested. Your data (chain, wallet) lives in the
Docker volume `radthal_radthal-data`, the same one the installation below uses: if you already ran the node with `git clone`, stop it
first (`cd radthal && sudo docker compose down`, **without** `-v`). Details in [`packaging/ubuntu`](packaging/ubuntu/README.md).

This is the application on Ubuntu (real screenshots of a PC with a brand-new node: zero balance, wallet address and QR code blurred).

| Node | Dashboard | Mempool |
|:---:|:---:|:---:|
| <a href="docs/ubuntu-noeud.jpg"><img src="docs/ubuntu-noeud.jpg" width="260" alt="Radthal on Ubuntu: node page (sync, connections, ports)"></a> | <a href="docs/ubuntu-tableau-de-bord.jpg"><img src="docs/ubuntu-tableau-de-bord.jpg" width="260" alt="Radthal on Ubuntu: dashboard (latest blocks, fork monitoring, difficulty)"></a> | <a href="docs/ubuntu-mempool.jpg"><img src="docs/ubuntu-mempool.jpg" width="260" alt="Radthal on Ubuntu: mempool page (pending transactions)"></a> |
| **ckpool** | **Wallet** | **Timestamping** |
| <a href="docs/ubuntu-ckpool.jpg"><img src="docs/ubuntu-ckpool.jpg" width="260" alt="Radthal on Ubuntu: ckpool page (my miner, hashrate, accepted shares)"></a> | <a href="docs/ubuntu-portefeuille.jpg"><img src="docs/ubuntu-portefeuille.jpg" width="260" alt="Radthal on Ubuntu: wallet (receiving address and QR code blurred)"></a> | <a href="docs/ubuntu-horodatage.jpg"><img src="docs/ubuntu-horodatage.jpg" width="260" alt="Radthal on Ubuntu: timestamping a document"></a> |

(Click an image to enlarge it.)

## Umbrel: one-click install

On an Umbrel (a Raspberry Pi, for example), add the app store `https://github.com/bryancarterdouglas/umbrel-radthal` (App Store, the three dots, *Community App Stores*), then install **Radthal**. The app runs the node, the ckpool mining server and all the pages, with nothing to compile. What was tested, mining and reusing an existing wallet are explained in the [Umbrel-radthal](https://github.com/bryancarterdouglas/umbrel-radthal) repository.

<p align="center"><a href="docs/umbrel-accueil.jpg"><img src="docs/umbrel-accueil.jpg" width="520" alt="Umbrel home screen with the Radthal app"></a><br><sub>The <b>Radthal</b> app on the Umbrel home screen.</sub></p>

Not on Ubuntu or Umbrel, or you prefer to see everything? Carry on with the installation below.

## What you need

- A computer or Raspberry Pi running Linux with **Docker** (and the `docker compose` plugin) and **Git** installed. On Ubuntu or Debian,
  Git is not always there: `sudo apt install git` (without it, `git clone` answers "command not found").
- 4 GB of RAM recommended for compiling (otherwise set `BUILD_JOBS=1` in `.env`) and a few GB of free space.
- An internet connection. The chain is still very small: syncing takes a few minutes.

## Installation

First time on Linux? The [beginner video tutorial](https://youtu.be/NB6UsRZOKIE) (in French: Linux, Umbrel, Docker, GitHub) shows all
the steps below, one by one.

```bash
sudo apt install git        # Ubuntu / Debian, only if git is not installed yet
git clone https://github.com/bryancarterdouglas/radthal.git
cd radthal
cp env.example .env
```

The `.env` file already contains the line `SEED_NODE=radthal-seed.duckdns.org:9333`: this is the creator's node, the only known node for
now (see "Known nodes" below). **You do not need to change anything**: leave it as it is. Replace it only if another running
Radthal node appears in "Known nodes" (address in the form name:port).

```bash
sudo docker compose up -d --build
```

The `docker` commands in this guide start with `sudo`, which Ubuntu needs. If your account is already in the `docker` group, you can
drop it (to stop needing it, see [Troubleshooting](#troubleshooting): "permission denied").

The first time, Docker **compiles** Bitcoin Core: expect a few tens of minutes on a PC, over an hour on a Raspberry Pi. After that,
startup is immediate.

No computer at hand? An Android phone can also run a node that verifies the chain (it cannot be reached from outside): see
**[NOEUD-TELEPHONE.md](NOEUD-TELEPHONE.md)** (in French), a procedure tested on a single phone model.

## Check that it works

```bash
sudo docker compose exec radthal radthal-cli getconnectioncount     # should print 1 or more
sudo docker compose exec radthal radthal-cli getblockchaininfo       # "blocks" should climb, then follow the chain
sudo docker compose exec radthal radthal-cli getblockhash 0          # should print the genesis hash above
```

If `getblockhash 0` prints anything other than the hash in the table, you are not on the right chain: do not go on.

Live logs: `sudo docker compose logs -f radthal` (Ctrl+C to quit, the node keeps running).

**The web pages** start together with the node. Open in your browser: <http://localhost:3777> (the node), `:3778` (dashboard),
`:3779` (mempool), `:3781` (wallet), `:3782` (timestamping). They are only visible from this PC. Details in
[The interface](#the-interface-optional).

## Create a wallet

```bash
sudo docker compose exec radthal radthal-cli createwallet "mywallet"
sudo docker compose exec radthal radthal-cli -rpcwallet=mywallet getnewaddress
```

The address you get starts with `rdt1`. **Back up your wallet** (`backupwallet`) and keep the copy somewhere other than the same
machine: if the disk dies, the coins are lost.

```bash
sudo docker compose exec radthal radthal-cli -rpcwallet=mywallet backupwallet /data/backup.dat
sudo cp "$(sudo docker volume inspect radthal_radthal-data --format '{{ .Mountpoint }}')/backup.dat" ./backup.dat
sudo chown $USER: backup.dat
```

The `backup.dat` file appears in the `radthal` folder (about 24,576 bytes). This copy goes through the disk rather than
`docker compose cp`, which answers "permission denied" when Docker was installed with snap (common on Ubuntu).

**Check that the backup is good** by restoring it under another name (nothing is overwritten):

```bash
sudo docker compose exec radthal radthal-cli restorewallet "restore-test" /data/backup.dat
sudo docker compose exec radthal radthal-cli -rpcwallet=restore-test getaddressesbylabel ""
sudo docker compose exec radthal radthal-cli unloadwallet "restore-test"
```

The second command must show the same `rdt1…` address as your original wallet. The `.dat` file is an SQLite database that contains your
private keys: do not open it in an editor and do not send it to anyone.

## Receiving a payment: how many confirmations?

Every new block on top of a transaction is a "confirmation". The more there are, the harder it is to rewrite the transaction.
Cautious rules of thumb (assuming 10-minute blocks):

| Situation | Suggested confirmations |
|---|---|
| Test between friends, token amount | 10 (about 1 h 40) |
| An amount that matters | 100 (about 17 h) |
| A large amount, or paying for goods | 300 or more, or wait until the network has grown |

These numbers are not magic: as long as the network's total power is low, even 100 confirmations can be rewritten by someone with much
more power. They may come down as the network grows. Blocks you mine yourself can only be spent after 100 confirmations (Bitcoin rule).

To see where a payment stands:

```bash
sudo docker compose exec radthal radthal-cli -rpcwallet=mywallet listtransactions "*" 5     # "confirmations" field
sudo docker compose exec radthal radthal-cli -rpcwallet=mywallet gettransaction TRANSACTION_ID
```

## Monitoring and alerts

The `watch` service in `docker-compose.yml` starts with the node. It checks every 30 seconds (competing branches every 10 minutes if
`TIPS_CHECK_MINUTES` is above 0 in `.env`) and reports in the logs (`sudo docker compose logs -f watch`):

- **no new block** for `STALL_MINUTES` (120 by default): the miner is off, ckpool crashed…
- **rewritten chain**: the latest blocks were replaced (alert from 2 blocks, "urgent" from 6);
- a **competing branch** of 2 blocks or more, or an **invalid block** rejected by the node;
- **isolated node** (0 connections for 15 minutes) or **unreachable node**.

**On a brand-new node**, the watch waits 3 minutes before reporting "no new block": the node starts at the genesis block and must first catch up
with the chain. (With an older version of the script, a false "no new block for 881 h" alert could show up right away; it closed by itself, and its
`maxtipage` advice is already applied by `docker-compose.yml`: you could ignore it. The script's messages are in French.)

To get alerts on your phone, install the free **ntfy** app, subscribe to a topic with a hard-to-guess name (for example
`radthal-3fa9c21b7d40`; it is public: anyone who knows the name can read it), then put
`NTFY_URL=https://ntfy.sh/radthal-3fa9c21b7d40` in `.env` and run `sudo docker compose up -d` again. Test:

```bash
sudo docker compose exec watch python /app/radthal_watch.py --test-notify
```

The search for competing branches asks the node for the list of **all** its dead branches. On a new node it is tiny and
`TIPS_CHECK_MINUTES=10` is perfect. On a node that mined its first blocks at difficulty 1 (thousands of blocks per second) it can
hold hundreds of thousands of lines, and each request makes the node's memory grow by about 300 MB without ever giving it back: in
that case set `TIPS_CHECK_MINUTES=0`. The script also turns itself off beyond 2,000 branches. The "rewritten chain" alert does not
depend on it.

The script (`watch/radthal_watch.py`, no dependencies) and its tests (`python3 -m unittest watch/test_radthal_watch.py`) are in this
repository. Monitoring **warns**, it prevents nothing: facing a real attack, what is needed is more honest mining power.

## Protection against rewriting (checkpoint)

Bitcoin Core removed its checkpoints; `radthal.patch` puts one back, in its simplest form: block **27,500** must have exactly the
hash in the table above, and once this block is known, no branch can attach below it. A competing chain, even a much more powerful
one, that does not go through this block can therefore no longer rewrite the earlier history. It can still rewrite what comes after:
the checkpoint protects the past, not the latest blocks.

Good to know:

- **It only protects nodes that have this version.** An older node would still follow an attacker's chain: update
  (`git pull && sudo docker compose up -d --build`).
- **It is a trust rule**: the project's creator chooses which block is authoritative. This is a deliberate choice for a small chain.
- Headers your node already knows are never re-checked, so an update does not touch your existing chain.
- To move it forward later: change `RADTHAL_CHECKPOINT_HEIGHT` and `RADTHAL_CHECKPOINT_HASH` in `radthal.patch` (file
  `src/validation.cpp`) and recompile. Choose a block buried under at least 100 blocks, never one of the very latest.

Check that your node is on the right chain at this point (must print the hash in the table):

```bash
sudo docker compose exec radthal radthal-cli getblockhash 27500
```

## What about quantum computers?

A powerful enough quantum computer could one day recover an address's private key from its public key. It does not exist today, and
specialists disagree on the timeline: a few years or several decades. Mining (SHA-256) is not affected in the same way: the risk is
to the **signatures**.

Where Radthal stands, honestly:

- **Radthal uses the same signatures as Bitcoin** (it is a fork of Bitcoin Core). It therefore has the same risk as Bitcoin, no more
  and no less: it is not protected any further.
- **The public key stays hidden as long as an address has not been spent from.** Wallet addresses (bech32, Bitcoin Core's default
  setting, which Radthal does not change) and the 2% share address only show a hash: the public key appears on the chain only when
  coins are spent. So never reuse an address after spending from it; the wallet sends the change to a fresh address.
- **No home-made cryptography.** Inventing our own protection would be more dangerous than the risk. Radthal plans to follow what
  Bitcoin Core validates (the BIP-360 proposal and its follow-ups, still under discussion with no activation date), and to adopt it
  **after review**.
- **On that day, every node will have to be updated**, as with any consensus rule. The 2% rule is written for one specific address
  type: it will have to be adapted at the same time.
- Progress at Bitcoin is checked every month.

## Helping the network: open port 9333

By default your node connects to the others, but nobody can connect to it. To strengthen the network, forward **TCP port 9333** on
your router to your machine. Open **only** this port: never the RPC (8332 by default), which gives access to the wallet. Opening
the port makes your IP address visible to other nodes.

**How nodes find each other.** A Bitcoin node opens about ten connections to other nodes chosen from a list of addresses. That list
comes from DNS servers and addresses written into the program, then from the neighbours themselves, which swap the addresses they
know. Only nodes with an open port are on it: the others (most of them, behind a router) only connect out to them.

**Where Radthal stands.** Radthal has no DNS server and no built-in list (`-dnsseed=0`, `-fixedseeds=0`), and for now only one node
has its port open: the creator's, the "starter node" (`radthal-seed.duckdns.org:9333`). The list therefore holds a single address
and every node connects to that one: the network is a **star**. Blocks travel fine (the starter node relays them to everyone), but
two nodes do not see each other directly, and if the starter node goes offline the others can no longer find each other. This is
not a limit of the program: the rules are Bitcoin's (at most 125 connections, about ten of which the node opens itself).

**How to help.** If you open port 9333, your node can become a second entry point: new nodes learn its address from the starter
node and connect to it directly. This has not been proven on Radthal yet; it will be checked with the first open node that shows up.
If you run one, open an "issue" (see "Known nodes"): it will be added to the list as a backup starter node.

## Mining

Radthal uses SHA-256, like Bitcoin: a Bitcoin ASIC miner works. The more honest miners there are, the harder the chain is to
rewrite. The step-by-step guide (node + `ckpool` mining server) is in **[MINER.en.md](MINER.en.md)**.

## The interface (optional)

To follow and use your node without the command line, Radthal has small web pages. With the Docker install in this guide they start
together with the node: nothing more to install (Python, no libraries). On Umbrel, it is the **Radthal** app of the
[Umbrel-radthal](https://github.com/bryancarterdouglas/umbrel-radthal) repository, in one click.

| Page | Address (on this PC) |
|---|---|
| Node | <http://localhost:3777> |
| Dashboard | <http://localhost:3778> |
| Mempool | <http://localhost:3779> |
| Wallet | <http://localhost:3781> |
| Timestamping | <http://localhost:3782> |

By default these addresses only work **from the node's own computer**. To open them from another device on your network, set
`UI_BIND=0.0.0.0` in `.env` (see `env.example`): as long as your wallet has no password, anyone on your network could then send your
RDT. The **ckpool** page is not started by default: it is for people who mine with ckpool (add `ckpool` to `UI_VIEWS` in `.env`, or use
the Umbrel app).

The pages only accept IP addresses and local-network names (`.local`, `.lan`...), so a malicious website cannot use your browser to talk to
your node. If you open them with a real domain name, add it to `ALLOWED_HOSTS` (see `env.example`).

**Four pages to look at**: **node**, **dashboard**, **mempool** and **ckpool**. They refresh every 3 seconds and are **read-only**:
they never touch the node or the wallet (the one exception: the list of your miners, which you add yourself, is remembered). The dashboard and ckpool screenshots show demo miners (sample numbers, no real account); the node one comes from a running node (local network address replaced).
Each miner has its own “graphics card” (temperature, mode, fans): the animated fans are an illustration, the numbers come from the node, ckpool and your miner.

| Dashboard | ckpool (mining) | Node |
|:---:|:---:|:---:|
| <a href="docs/interface-tableau-de-bord.jpg"><img src="docs/interface-tableau-de-bord.jpg" width="260" alt="Radthal dashboard: latest blocks, fork monitoring, difficulty, network power, my miner"></a> | <a href="docs/interface-ckpool.jpg"><img src="docs/interface-ckpool.jpg" width="260" alt="ckpool page: my miner, hashrate, accepted shares, devices, how to connect a miner"></a> | <a href="docs/interface-noeud.jpg"><img src="docs/interface-noeud.jpg" width="260" alt="Node page: sync, connections, peers, ports"></a> |

| A miner's card (computer) | One card per miner (phone: swipe) |
|:---:|:---:|
| <a href="docs/interface-carte-mineur.jpg"><img src="docs/interface-carte-mineur.jpg" width="430" alt="Card of the miner Salon: temperature, mode, fans, and the list of connected miners"></a> | <a href="docs/interface-cartes-telephone.jpg"><img src="docs/interface-cartes-telephone.jpg" width="330" alt="On a phone: one card per miner (Salon, Garage, Bureau)"></a> |

(Click an image to enlarge it.)

**Two pages that act**: once the wallet is protected, they ask for the wallet password at every action (the keys stay in the node,
the pages never see them):

- **Radthal Wallet**: balance, receiving address with QR code, sending RDT (preview then confirmation), history, backup, wallet
  password protection (do this before sending anything) and **messages in the chain**.
- **Radthal Horodatage** (timestamping): prove that a document existed, in this exact form, at the date of a block.

Timestamps and messages are written in the chain through a data output (`OP_RETURN`), which the node software accepts by default.
The author tried them end to end on his own node (send, confirmation in a block, verification).

| Radthal Wallet: messages | Radthal Horodatage |
|:---:|:---:|
| <a href="docs/interface-portefeuille-messages.jpg"><img src="docs/interface-portefeuille-messages.jpg" width="300" alt="Radthal Wallet: write a message of at most 280 characters and read the messages found in the chain"></a> | <a href="docs/interface-horodatage.jpg"><img src="docs/interface-horodatage.jpg" width="300" alt="Radthal Horodatage: timestamp a document, verify a document, list of timestamps with their certificates"></a> |

(Screenshots of the author's node, on a phone, cropped: the wallet balance, address and QR code are not shown.)

*Timestamping.* The page computes the document's fingerprint (SHA-256) **in your browser**; the document never leaves your device and
only the fingerprint (36 bytes) is written in the chain, for about 0.0000017 RDT in fees. Once the block is found, you download a
certificate (a small `.json` file): with the exact document, it lets someone else verify the timestamp on their own node. What it
proves: an identical document existed no later than the block's date. What it does not prove: who wrote it, nor the exact time (a
block's time is set by its miner). The chain is small and the author's miner keeps it moving: for a real dispute, back the proof up
with a recognized service. Changing a single letter of the document changes the fingerprint.

*Messages.* You can write a short message (at most 280 characters) in the chain. **A message is public and permanent**: everyone
with a Radthal node can read it, nobody can erase or edit it. Never put anything personal in it. The page also shows the messages of
the last 3,000 blocks, written by anyone: they are neither verified nor moderated, and only the text is shown (never a clickable
link, image or code). Photos and videos do not fit: only a small amount of text can be written.

*First launch of the wallet.* If the node has no wallet yet, the Wallet page offers to **create it in one click** (default name
`monportefeuille`, changeable with `WALLET_NAME` in `.env`). Then protect it with a password and make a backup (see
[Create a wallet](#create-a-wallet)).

The pages are plain HTTP: never expose them to the Internet. The pages' code is in the [`interface/`](interface/) folder; the Umbrel
app (and the older separate apps, made for the author's Raspberry Pi) is in the **[Umbrel-radthal](https://github.com/bryancarterdouglas/umbrel-radthal)**
repository.

## Known nodes

| Address | Note |
|---|---|
| `radthal-seed.duckdns.org:9333` | the creator's node |

Running a publicly reachable node? Open an "issue" so it can be added to the list.

## Update / stop

```bash
sudo docker compose stop            # clean stop (the node saves its state)
sudo docker compose up -d           # restart
git pull && sudo docker compose up -d --build     # update from the repository
```

**Update if you have not yet**: since block 25,000 (passed), the [developer share](#the-developer-share-2) is a network rule, and a node
that is not up to date splits off from the others.

Your data (chain and wallet) is in the Docker volume `radthal_radthal-data` and survives updates.

## Troubleshooting

- **0 connections**: the `SEED_NODE` address is wrong or the node is offline. Check `sudo docker compose logs radthal`.
  If you run two nodes at home, on the same router, the second one may fail to reach the first through its public address: put the
  first one's local address in `SEED_NODE` (of the form `192.168.x.x:9333`).
- **The build stops silently or with "Killed"**: out of memory. Set `BUILD_JOBS=1` in `.env`.
- **`docker compose` not found**: install the Compose plugin, or use `docker-compose` (with a hyphen).
- **The `init` service stops with `exit 255`**: Docker installed with snap refuses the `no-new-privileges` protection. The Ubuntu
  application handles this by itself (from version 0.1.19). If you installed with this guide, remove it:
  `sed -i '/security_opt:/,+1d' docker-compose.yml`, then restart with `sudo docker compose up -d`.
- **`permission denied while trying to connect to the docker API at unix:///var/run/docker.sock`**: your user is not allowed to use
  Docker. Lasting fix: `sudo usermod -aG docker $USER`, then `newgrp docker` (or log out and back in), and run the command again.
  Quick fix: keep `sudo` in front of every `docker` command, as in this guide.
- **A web page does not open (`localhost:3777`…)**: check that the `interface` service is running (`sudo docker compose ps`) and read
  its messages: `sudo docker compose logs interface`. After an update, restart with `sudo docker compose up -d --build`. If the page
  says the node does not answer, the node has just started or is stopped: wait a minute, then `sudo docker compose ps`.
- **`git: command not found`** (followed by "cd: radthal: No such file or directory" and "cp: cannot stat 'env.example'"): Git is not
  installed, so the `radthal` folder was never downloaded. Run `sudo apt install git`, then redo the first three lines.
- **The node says "initial sync" although it is up to date, and no more blocks are mined**: the last block is more than 24 hours old
  (power cut, miner off…), and Bitcoin Core then refuses to hand out work to miners. The `docker-compose.yml` of this README already
  applies the `-maxtipage=315360000` and `-minimumchainwork` settings. If you started your node by hand (see [MINER.en.md](MINER.en.md)), add
  `maxtipage=315360000` and `minimumchainwork` (value in [MINER.en.md](MINER.en.md)) to its `bitcoin.conf` and restart it.

## Warnings

- Radthal is an experimental project, with no guaranteed value. Never promise anyone gains.
- A young chain with little mining power is fragile: a more powerful miner can rewrite the latest blocks.
- You alone are responsible for your keys and your backups.
- A message written in the chain is public and permanent. A Radthal timestamp does not replace a recognized service in a dispute.
- No relationship with Bitcoin or its developers. The code comes from [Bitcoin Core](https://github.com/bitcoin/bitcoin) (MIT
  license).

---

License: MIT (see `LICENSE`).
