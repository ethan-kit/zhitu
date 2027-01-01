#!/usr/bin/env python3
"""
zhitu page builder (build.py) — MIT License.

Combine a body fragment and an edges JSON file with assets/template.html:

  python3 scripts/build.py --body body.html --edges edges.json --title "标题" -o diagram.html
"""
from __future__ import annotations

import argparse
import html
from html.parser import HTMLParser
import json
import pathlib
import re
import sys

TEMPLATE = pathlib.Path(__file__).resolve().parent.parent / "assets" / "template.html"


class _ScriptFinder(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.found: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag == "script":
            self.found.append("<script>")
        self.found += [f"{name}=" for name, _ in attrs if name.startswith("on")]


def load_template() -> str:
    """template.html with the runtime scripts inlined (other placeholders left in place)."""
    js_dir = TEMPLATE.parent / "js"
    js = "\n".join((js_dir / n).read_text(encoding="utf-8").rstrip("\n") for n in ("geometry.js", "router.js", "audit.js"))
    return TEMPLATE.read_text(encoding="utf-8").replace("__RUNTIME_JS__", js)


def build(body: str, edges: list, title: str, style: str = "apple", width: int = 1440, height: int = 760) -> str:
    finder = _ScriptFinder()
    finder.feed(body)
    if finder.found:
        raise ValueError(f"Body must not contain scripts or event handlers: {', '.join(finder.found)}")
    if not isinstance(edges, list):
        raise ValueError("Edges must be a JSON array.")
    for i, edge in enumerate(edges):
        if not isinstance(edge, dict) or not edge.get("from") or not edge.get("to"):
            raise ValueError(f"Edge #{i} must be an object with 'from' and 'to'.")

    values = {
        "STYLE": style,
        "MODE": "light",
        "TITLE": html.escape(title),
        "WIDTH": str(width),
        "HEIGHT": str(height),
        "BODY": body,
        # \u003c is valid JSON and cannot close the surrounding <script> tag.
        "EDGES_JSON": json.dumps(edges, ensure_ascii=False).replace("<", "\\u003c"),
    }
    # Single pass, so placeholder-like text inside the content is left alone.
    return re.sub(
        r"__(STYLE|MODE|TITLE|WIDTH|HEIGHT|BODY|EDGES_JSON)__",
        lambda m: values[m.group(1)],
        load_template(),
    )


def main() -> int:
    ap = argparse.ArgumentParser(description="Build a zhitu diagram page from a body fragment and edges JSON")
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--body", type=pathlib.Path, help="HTML fragment placed inside .canvas")
    src.add_argument("--spec", type=pathlib.Path, help="Structured JSON description (see examples/)")
    ap.add_argument("--edges", type=pathlib.Path, help="JSON array of edges (omit for Gantt charts)")
    ap.add_argument("--title", help="Required with --body")
    ap.add_argument("--style", choices=("apple", "google"), default="apple")
    ap.add_argument("--width", type=int)
    ap.add_argument("--height", type=int, default=760)
    ap.add_argument("--out", "-o", required=True, type=pathlib.Path)
    args = ap.parse_args()
    try:
        if args.spec:
            from spec import render_spec

            data = json.loads(args.spec.read_text(encoding="utf-8"))
            body, edges, width = render_spec(data)
            title = args.title or data["title"]
        else:
            if not args.title:
                raise ValueError("--title is required with --body")
            edges = json.loads(args.edges.read_text(encoding="utf-8")) if args.edges else []
            body, title, width = args.body.read_text(encoding="utf-8"), args.title, 1440
        page = build(body, edges, title, args.style, args.width or width, args.height)
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(page, encoding="utf-8")
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    print(f"OK [html] -> {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
