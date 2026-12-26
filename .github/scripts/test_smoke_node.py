#!/usr/bin/env python3
"""Teste smoke-node.sh (le test de demarrage du noeud lance par GitHub) avec un FAUX docker : on verifie que le test
reussit sur un noeud correct et qu'il echoue quand quelque chose cloche (mauvais reseau, mauvais genesis, avertissement de disque...)."""
import os, stat, subprocess, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SMOKE = os.path.join(HERE, "smoke-node.sh")
GENESIS = "00000000abe4c97c4b0efb25e556acfe8d76ffb08d2bbbe5bc5694f90459c198"

FAKE_DOCKER = r'''#!/bin/bash
echo "docker $*" >> "$FAKE_LOG"
case "$1" in
  run) [ "${FAKE_RUN_FAIL:-0}" = 1 ] && exit 1; echo "cid123" ;;
  inspect) [ "${FAKE_STOPPED:-0}" = 1 ] && echo false || echo true ;;
  logs) echo "${FAKE_LOGS:-Done loading}" ;;
  rm) exit 0 ;;
  exec)
    case "$*" in
      *getblockchaininfo*) [ "${FAKE_NOT_READY:-0}" = 1 ] && exit 1; echo "{\"chain\":\"${FAKE_CHAIN:-main}\",\"blocks\":0}" ;;
      *getblockhash*) echo "${FAKE_GENESIS:-@GENESIS@}" ;;
      *getnetworkinfo*) echo "{\"subversion\":\"${FAKE_VERSION:-/Satoshi:31.1.0/}\"}" ;;
    esac ;;
esac
'''.replace("@GENESIS@", GENESIS)


class SmokeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.log = os.path.join(self.tmp, "log")
        open(self.log, "w").close()
        path = os.path.join(self.tmp, "docker")
        with open(path, "w") as f:
            f.write(FAKE_DOCKER)
        os.chmod(path, os.stat(path).st_mode | stat.S_IXUSR)

    def run_smoke(self, **fake):
        env = dict(os.environ, PATH=self.tmp + ":" + os.environ["PATH"], FAKE_LOG=self.log, SMOKE_WAIT="2", SMOKE_STEP="0")
        env.update({"FAKE_" + k: str(v) for k, v in fake.items()})
        r = subprocess.run(["bash", SMOKE, "ghcr.io/test/radthal@sha256:abc"], env=env, capture_output=True, text=True, timeout=30)
        with open(self.log) as f:
            return r, f.read()

    def test_good_node_passes_and_is_removed(self):
        r, log = self.run_smoke()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("docker rm -f cid123", log)
        self.assertIn("-datadir=/data", log)

    def test_wrong_chain_fails(self):
        r, _ = self.run_smoke(CHAIN="test")
        self.assertNotEqual(r.returncode, 0)

    def test_wrong_genesis_fails(self):
        r, _ = self.run_smoke(GENESIS="000000000019d6689c085ae165831e934ff763ae46a2a6c172b3f1b60a8ce26f")      # le genesis de Bitcoin
        self.assertNotEqual(r.returncode, 0)

    def test_wrong_version_fails(self):
        r, _ = self.run_smoke(VERSION="/Satoshi:30.0.0/")
        self.assertNotEqual(r.returncode, 0)

    def test_bitcoin_disk_warning_fails(self):
        r, _ = self.run_smoke(LOGS="Warning: Disk space for /data may not accommodate the block files. Approximately 870 GB of data will be stored")
        self.assertNotEqual(r.returncode, 0)

    def test_node_that_never_answers_fails_and_is_removed(self):
        r, log = self.run_smoke(NOT_READY=1)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("docker rm -f cid123", log)

    def test_node_that_stops_fails_quickly(self):
        r, _ = self.run_smoke(NOT_READY=1, STOPPED=1)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("arrete", r.stderr)

    def test_image_that_does_not_start_fails(self):
        r, _ = self.run_smoke(RUN_FAIL=1)
        self.assertNotEqual(r.returncode, 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
