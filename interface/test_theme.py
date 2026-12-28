#!/usr/bin/env python3
"""Tests du style commun des pages (ui_theme.py) et du menu du bas (hub.py), sans noeud ni Docker.
Lancer :  python3 interface/test_theme.py"""
import copy
import importlib
import os
import re
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hub  # noqa: E402
import ui_theme  # noqa: E402

MARK = "/* ===== Style commun (ui_theme.py)"
PAGE = "<!doctype html><html><head><style>x{}</style></head><body><div id=\"root\"></div><script>var a=1;</script></body></html>"
VIEWS = ("node", "dashboard", "mempool", "ckpool", "wallet", "stamp")


def cards(sid, ids):
    return {"id": sid, "type": "cards", "title": "T", "items": [{"id": i, "label": i, "value": "1"} for i in ids]}


class ApplyTest(unittest.TestCase):
    def test_apply_inserts_style_and_script_once(self):
        out = ui_theme.apply(PAGE)
        self.assertEqual(out.count(MARK), 1)
        self.assertLess(out.index(MARK), out.index("</style></head>"))
        self.assertTrue(out.endswith("</script></body></html>"))
        self.assertEqual(out.count("<script>"), 2)

    def test_apply_is_idempotent(self):
        once = ui_theme.apply(PAGE)
        self.assertEqual(ui_theme.apply(once), once)

    def test_nothing_comes_from_outside(self):
        # la politique CSP (web_guard.py) n'autorise que du style et du script dans la page : rien d'externe ici
        for bad in ("http://", "https://", "url(", "@import", "eval(", "innerHTML", "document.write", "fetch("):
            self.assertNotIn(bad, ui_theme.CSS + ui_theme.JS, bad)

    def test_minimum_sizes_are_declared(self):
        self.assertIn("--tap:44px", ui_theme.CSS)
        self.assertIn("min-height:var(--tap)", ui_theme.CSS)
        self.assertRegex(ui_theme.CSS, r"font-size:12px")

    def test_help_texts_are_plain_french_and_not_empty(self):
        # chaque bulle « ? » doit exister dans le script ; on verifie quelques mots du metier expliques
        for word in ("hashrate", "mempool", "difficulté"):
            self.assertIn(word.lower(), ui_theme.JS.lower(), word)


class ArrangeTest(unittest.TestCase):
    def ids(self, secs):
        return [s["id"] for s in secs]

    def items(self, secs):
        return sorted(i["id"] for s in secs if s.get("type") == "cards" for i in s["items"])

    def test_dashboard_splits_stats_and_folds_checkpoint(self):
        secs = [{"id": "chain", "type": "chain"}, {"id": "fork", "type": "note"},
                cards("stats", ["height", "diff", "nethash", "left", "peers", "mempool", "found", "bal", "imm"]),
                {"id": "miner", "type": "miner"}, {"id": "checkpoint", "type": "note"}]
        before = copy.deepcopy(secs)
        out = ui_theme.arrange("dashboard", secs)
        self.assertEqual(secs, before, "ne modifie pas la liste d'origine")
        self.assertIn("stats2", self.ids(out))
        self.assertEqual(out[self.ids(out).index("stats2")].get("fold"), "closed")
        self.assertEqual(self.ids(out).index("stats2"), self.ids(out).index("miner") + 1)
        self.assertEqual(next(s for s in out if s["id"] == "checkpoint").get("fold"), "closed")
        self.assertEqual(self.items(out), self.items(before), "aucune tuile perdue")
        main = next(s for s in out if s["id"] == "stats")
        self.assertEqual([i["id"] for i in main["items"]], ["height", "nethash", "found", "bal"])

    def test_node_folds_ports_and_peers(self):
        secs = [{"id": "chain", "type": "chain"}, cards("stats", ["state", "height", "sync", "diff", "peers", "disk"]),
                {"id": "peers", "type": "table"}, {"id": "ports", "type": "kv"}]
        out = ui_theme.arrange("node", secs)
        by = {s["id"]: s for s in out}
        self.assertEqual(by["ports"].get("fold"), "closed")
        self.assertEqual(by["peers"].get("fold"), "closed")
        self.assertEqual(self.items(out), self.items(secs))

    def test_wallet_folds_messages_only(self):
        secs = [{"id": "receive", "type": "receive"}, {"id": "msgs", "type": "msgs"}, {"id": "backup", "type": "backup"}]
        by = {s["id"]: s for s in ui_theme.arrange("wallet", secs)}
        self.assertEqual(by["msgs"].get("fold"), "closed")
        self.assertIsNone(by["backup"].get("fold"), "la sauvegarde reste visible")
        self.assertIsNone(by["receive"].get("fold"))

    def test_small_or_unknown_input_is_left_alone(self):
        secs = [cards("stats", ["height", "diff"])]
        self.assertEqual(ui_theme.arrange("ckpool", secs), secs)         # rien a replier : pas de section vide
        self.assertEqual(ui_theme.arrange("stamp", secs), secs)
        self.assertEqual(ui_theme.arrange("node", []), [])
        self.assertEqual(ui_theme.arrange("dashboard", [{"id": "x"}]), [{"id": "x"}])

    def test_arrange_never_raises(self):
        self.assertEqual(ui_theme.arrange("dashboard", [{"id": "stats", "type": "cards", "items": None}]),
                         [{"id": "stats", "type": "cards", "items": None}])


class ErrorTest(unittest.TestCase):
    def test_friendly_error_says_what_to_do_and_keeps_detail(self):
        m = ui_theme.friendly_error(ValueError("boom 42"))
        self.assertIn("Ton nœud et tes RDT ne sont pas touchés", m)
        self.assertIn("redémarre", m)
        self.assertIn("boom 42", m)
        self.assertNotIn("Erreur interne", m)


class PagesTest(unittest.TestCase):
    def test_every_page_gets_the_theme_once(self):
        for mod, view in (("ui_node", "node"), ("ui_dashboard", "dashboard"), ("ui_wallet", "wallet"), ("ui_horodatage", "stamp")):
            os.environ["VIEW"] = view
            m = importlib.import_module(mod)
            html = m.page().decode("utf-8")
            self.assertEqual(html.count(MARK), 1, mod)
            self.assertEqual(html.count("</html>"), 1, mod)
            src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), mod + ".py"), encoding="utf-8").read()
            self.assertTrue("ui_theme.friendly_error" in src, mod + " : erreur en phrase claire")
            self.assertFalse("Erreur interne : %s" in src, mod + " : plus de message technique brut")


class HubMenuTest(unittest.TestCase):
    def nav(self, views, cur):
        return hub.nav_html(list(views), cur).decode("utf-8")

    def test_six_pages_give_four_tabs_and_a_more_menu_on_phone(self):
        h = self.nav(VIEWS, "mempool")
        tabs = h.split('<div class="tabs">')[1]
        self.assertEqual(tabs.count("<details"), 1)
        before_more = tabs.split("<details")[0]
        self.assertEqual(before_more.count("<a "), 4)
        more = tabs.split("<details")[1]
        self.assertIn('href="/p/mempool/"', more)
        self.assertIn('href="/p/stamp/"', more)
        self.assertIn("Prouver la date d'un document", more)

    def test_all_six_pages_are_reachable_on_wide_screens(self):
        wide = self.nav(VIEWS, "node").split('<div class="wide">')[1].split('<div class="tabs">')[0]
        for v in VIEWS:
            self.assertIn('href="/p/%s/"' % v, wide)

    def test_current_page_is_marked_in_both_bars(self):
        h = self.nav(VIEWS, "wallet")
        self.assertEqual(h.count('class="on" aria-current="page"'), 2)   # une fois en haut, une fois en bas
        self.assertIn('<a href="/p/wallet/" class="on" aria-current="page">', h)

    def test_more_button_is_marked_when_current_page_is_inside_it(self):
        self.assertIn('<summary class="on">', self.nav(VIEWS, "stamp"))
        self.assertNotIn('<summary class="on">', self.nav(VIEWS, "node"))

    def test_few_pages_have_no_more_menu(self):
        h = self.nav(("node", "wallet"), "node")
        self.assertNotIn("<details", h)
        self.assertEqual(h.count("Plus<"), 0)

    def test_bar_is_a_single_labelled_nav_and_has_no_script(self):
        h = self.nav(VIEWS, "node")
        self.assertEqual(h.count('id="rdt-hub"'), 1)
        self.assertIn('aria-label="Pages Radthal"', h)
        self.assertNotIn("<script", h)
        self.assertNotRegex(h, r"https?://")
        self.assertRegex(hub.CSS, r"min-height:44px")

    def test_every_label_has_a_short_form_or_a_name(self):
        for v in VIEWS:
            self.assertIn(v, hub.LABELS)
            self.assertIn(v, hub._I)
        self.assertTrue(re.search(r"padding-bottom:calc\(72px", hub.CSS), "la barre du bas ne cache rien")


if __name__ == "__main__":
    unittest.main(verbosity=1)
