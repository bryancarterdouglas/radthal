#!/usr/bin/env python3
"""Verifie que tout ce que la compilation telecharge est fige par une empreinte (commit) : Bitcoin Core, ckpool et les
actions GitHub. Sans cela, une etiquette deplacee ou un depot modifie changerait ce que contiennent nos images sans qu'on le voie."""
import glob, os, re, unittest

REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
HEX40 = re.compile(r"^[0-9a-f]{40}$")


def read(rel):
    with open(os.path.join(REPO, rel), encoding="utf-8") as f:
        return f.read()


class PinTest(unittest.TestCase):
    def test_bitcoin_core_commit_is_pinned_and_checked(self):
        d = read("Dockerfile")
        m = re.search(r"^ARG BITCOIN_COMMIT=(\S+)$", d, re.M)
        self.assertTrue(m and HEX40.match(m.group(1)), "BITCOIN_COMMIT absent ou pas une empreinte de 40 caracteres")
        self.assertRegex(d, r'git rev-parse HEAD\)" != "\$\{BITCOIN_COMMIT\}"')       # et on la compare apres le clone

    def test_ckpool_commit_is_pinned_and_checked(self):
        d = read("mining/Dockerfile.ckpool")
        m = re.search(r"^ARG CKPOOL_COMMIT=(\S+)$", d, re.M)
        self.assertTrue(m and HEX40.match(m.group(1)), "CKPOOL_COMMIT absent ou pas une empreinte de 40 caracteres")
        self.assertIn('git checkout --detach "${CKPOOL_COMMIT}"', d)
        self.assertRegex(d, r'git rev-parse HEAD\)" = "\$\{CKPOOL_COMMIT\}"')
        self.assertNotIn("--depth 1 https://bitbucket", d)                                # plus de "derniere version, quelle qu'elle soit"

    def test_every_github_action_is_pinned_to_a_commit(self):
        for path in glob.glob(os.path.join(REPO, ".github", "workflows", "*.yml")):
            for line in open(path, encoding="utf-8"):
                m = re.match(r"\s*-?\s*uses:\s*(\S+)", line)
                if m and not m.group(1).startswith("./"):
                    self.assertRegex(m.group(1), r"@[0-9a-f]{40}$", "%s : %s" % (os.path.basename(path), line.strip()))


if __name__ == "__main__":
    unittest.main(verbosity=2)
