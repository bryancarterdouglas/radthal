#!/usr/bin/env python3
"""Le message « nouvelle version » : seulement dans les anciennes applications PC.
Lancer :  python3 interface/test_app_notice.py"""
import importlib
import os
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ui_node  # noqa: E402

PC = "/data (ensuite : bouton « Copier mes sauvegardes » dans l'application Radthal)"
UMBREL = "~/umbrel/app-data/radthal-one/data (sur ton Umbrel)"


def sections(view, **env):
    old = dict(os.environ)
    for k in ("BACKUP_SHOW", "APP_VERSION"):
        os.environ.pop(k, None)
    os.environ.update(env, VIEW=view)
    try:
        m = importlib.reload(ui_node)
        m.rpc = lambda *a, **k: None                     # noeud injoignable : le message doit rester
        return [s.get("id") for s in m.build_state()["sections"]]
    finally:
        os.environ.clear()
        os.environ.update(old)


class NoticeTest(unittest.TestCase):
    def test_old_pc_app_sees_it_on_the_first_pages(self):
        for view in ("node", "dashboard"):
            self.assertEqual(sections(view, BACKUP_SHOW=PC)[0], "app-maj")

    def test_recent_pc_app_does_not(self):
        self.assertNotIn("app-maj", sections("node", BACKUP_SHOW=PC, APP_VERSION="0.1.18"))

    def test_umbrel_and_plain_docker_do_not(self):
        self.assertNotIn("app-maj", sections("node", BACKUP_SHOW=UMBREL))
        self.assertNotIn("app-maj", sections("node"))

    def test_other_pages_do_not(self):
        self.assertNotIn("app-maj", sections("mempool", BACKUP_SHOW=PC))

    def test_download_line_picks_the_package_of_the_latest_release(self):
        fake = ('{"url":"https://api.github.com/x","assets":[{"browser_download_url":'
                '"https://github.com/o/r/releases/download/v9/radthal_9_all.deb"}],"body":"https://x/autre_all.deb"}')
        grep = ui_node.APP_DOWNLOAD.split(" | ", 1)[1][:-2]          # la partie apres le premier « | », sans )"
        out = subprocess.run(["sh", "-c", "printf %s \"$1\" | " + grep, "sh", fake], capture_output=True, text=True)
        self.assertEqual(out.stdout, "https://github.com/o/r/releases/download/v9/radthal_9_all.deb\n")


if __name__ == "__main__":
    unittest.main(verbosity=1)
