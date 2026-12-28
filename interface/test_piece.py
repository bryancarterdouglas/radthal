#!/usr/bin/env python3
"""Tests de la piece dans les pages (ui_piece.py) : images dans la page, video seulement sur la page Noeud.
Lancer :  python3 interface/test_piece.py"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ui_piece  # noqa: E402
import web_guard  # noqa: E402

PAGE = ('<!doctype html><html><head><link rel="icon" href="__FAVICON__"><style>x{}</style></head><body><div class="brand">\n'
        '  __PIECE__\n</div><script>var a="<image href=\\"__LOGO__\\"/>";</script></body></html>')


class Piece(unittest.TestCase):
    def test_files_are_there(self):
        self.assertTrue(ui_piece.FAVICON.startswith("data:image/png;base64,"))
        self.assertTrue(ui_piece.LOGO.startswith("data:image/webp;base64,"))
        self.assertEqual(ui_piece.video()[4:8], b"ftyp")                       # un vrai fichier mp4
        self.assertLess(len(ui_piece.video()), 2 * 1024 * 1024)

    def test_still_page(self):
        out = ui_piece.apply(PAGE, False)
        for mark in ("__FAVICON__", "__LOGO__", "__PIECE__"):
            self.assertNotIn(mark, out)
        self.assertNotIn("<canvas", out)
        self.assertNotIn("piece.mp4", out)

    def test_spinning_page(self):
        out = ui_piece.apply(PAGE, True)
        self.assertIn('class="piece tourne" id="piece"', out)
        self.assertIn("fetch('piece.mp4')", out)
        self.assertTrue(out.endswith("</script></body></html>"))

    def test_nothing_comes_from_outside(self):
        for bad in ("http://", "https://", "eval(", "innerHTML", "document.write"):
            self.assertNotIn(bad, ui_piece.CSS + ui_piece.PLAYER, bad)
        self.assertIn("media-src blob:", web_guard.CSP)

    def test_docker_image_and_package_carry_the_files(self):
        root = os.path.dirname(HERE)
        for path in ("interface/Dockerfile", "packaging/ubuntu/build-deb.sh"):
            with open(os.path.join(root, path), encoding="utf-8") as f:
                text = f.read()
            for name in ("piece64.png", "piece144.webp", "piece.mp4"):
                self.assertIn(name, text, (path, name))


if __name__ == "__main__":
    unittest.main()
