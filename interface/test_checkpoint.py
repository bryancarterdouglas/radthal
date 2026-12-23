#!/usr/bin/env python3
"""Verifie que le point de controle affiche par les pages est bien celui du noeud (radthal.patch).
Lancer :  python3 interface/test_checkpoint.py"""
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
PATCH = os.path.join(HERE, "..", "radthal.patch")


def patch_values():
    with open(PATCH, encoding="utf-8") as f:
        s = f.read()
    h = int(re.search(r"RADTHAL_CHECKPOINT_HEIGHT\{(\d+)\}", s).group(1))
    x = re.search(r'RADTHAL_CHECKPOINT_HASH\{"([0-9a-f]{64})"\}', s).group(1)
    return h, x


class CheckpointTest(unittest.TestCase):
    def modules(self):
        import ui_dashboard
        import ui_node
        return [ui_node, ui_dashboard]

    @unittest.skipUnless(os.path.exists(PATCH), "radthal.patch absent (test lance hors du depot)")
    def test_same_as_patch(self):
        h, x = patch_values()
        for m in self.modules():
            self.assertEqual(m.CHECKPOINT_HEIGHT, h, m.__name__)
            self.assertEqual(m.CHECKPOINT_HASH, x, m.__name__)

    def test_section(self):
        for m in self.modules():
            sec = m.checkpoint_section()
            self.assertEqual(sec["type"], "advice")
            self.assertEqual([i["label"] for i in sec["items"]], ["Bloc", "Hash du bloc"])
            self.assertEqual(sec["items"][1]["value"], m.CHECKPOINT_HASH)
            self.assertFalse(hasattr(m, "advice_section"), "l'ancienne section ne doit plus exister")


if __name__ == "__main__":
    unittest.main()
