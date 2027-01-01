#!/usr/bin/env python3
"""Offline regression tests for icons.py (no network, no browser)."""
import pathlib, sys, tempfile, unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "skills/zhitu/scripts"))
import icons

NS = 'xmlns="http://www.w3.org/2000/svg"'


class IconSafety(unittest.TestCase):
    def test_child_sizes_survive(self):
        out, _ = icons.format_svg_html("x", f'<svg {NS} width="24" height="24"><rect width="10" height="9"/></svg>', "currentColor")
        self.assertIn('width="10"', out)
        self.assertNotIn('width="24"', out)

    def test_active_content_removed(self):
        bad = (f'<svg {NS} onload="a()"><script>a()</script><foreignObject/>'
               '<image href="http://e.test/a"/><rect style="fill:url(http://e.test/a)"/></svg>')
        out = icons.sanitize_svg(bad)
        for token in ("onload", "script", "foreignObject", "e.test"):
            self.assertNotIn(token, out)

    def test_local_gradient_kept(self):
        self.assertIn("url(#g)", icons.sanitize_svg(f'<svg {NS}><path fill="url(#g)"/></svg>'))

    def test_override_does_not_poison_cache(self):
        old_dir, old_fetch = icons.LOCAL_ICONS_DIR, icons.fetch_svg
        with tempfile.TemporaryDirectory() as td:
            icons.LOCAL_ICONS_DIR = pathlib.Path(td)
            icons.fetch_svg = lambda url: f'<svg {NS}><path d="M0 0h1"/></svg>'.encode()
            try:
                default = icons.fetch_brand_html("redis")
                icons.fetch_brand_html("redis", use_cache=False)
                for p in pathlib.Path(td).iterdir():
                    p.unlink()
                icons.fetch_brand_html("redis", color_override="#00FF00")
                self.assertEqual(icons.fetch_brand_html("redis"), default)
            finally:
                icons.LOCAL_ICONS_DIR, icons.fetch_svg = old_dir, old_fetch


if __name__ == "__main__":
    unittest.main()
