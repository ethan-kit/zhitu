#!/usr/bin/env python3
"""Offline tests for build.py (no network, no browser)."""
import json, pathlib, re, subprocess, sys, tempfile, unittest

SCRIPTS = pathlib.Path(__file__).resolve().parents[1] / "skills/zhitu/scripts"
sys.path.insert(0, str(SCRIPTS))
import build

BODY = '<div class="card" id="a">__TITLE__</div><div class="card" id="b">B</div><div class="footer">f</div>'
EDGES = [{"from": "a", "to": "b", "label": "</script>"}]


class Build(unittest.TestCase):
    def test_fills_once_and_escapes(self):
        page = build.build(BODY, EDGES, "A < B")
        self.assertIn("<title>A &lt; B</title>", page)
        self.assertIn('id="a">__TITLE__</div>', page)
        raw = re.search(r'id="zhitu-edges">(.*?)</script>', page, re.S).group(1)
        self.assertEqual(json.loads(raw), EDGES)

    def test_rejects_bad_input(self):
        for body, edges in (("<script></script>", []), ('<img onerror="x">', []), (BODY, [{"from": "a"}]), (BODY, {})):
            with self.assertRaises(ValueError):
                build.build(body, edges, "t")

    def test_cli_output_passes_static_audit(self):
        with tempfile.TemporaryDirectory() as td:
            d = pathlib.Path(td)
            (d / "body.html").write_text(BODY.replace("__TITLE__", "A"), encoding="utf-8")
            (d / "edges.json").write_text('[{"from":"a","to":"b"}]', encoding="utf-8")
            subprocess.run([sys.executable, str(SCRIPTS / "build.py"), "--body", str(d / "body.html"),
                            "--edges", str(d / "edges.json"), "--title", "t", "-o", str(d / "x.html")], check=True)
            subprocess.run([sys.executable, str(SCRIPTS / "audit.py"), str(d / "x.html")], check=True)


if __name__ == "__main__":
    unittest.main()
