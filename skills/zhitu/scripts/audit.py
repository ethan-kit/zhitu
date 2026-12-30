#!/usr/bin/env python3
"""
zhitu static quality audit gate (audit.py) — MIT License.

Deterministic static checks on zhitu HTML diagrams. Paired with render.py's
mandatory Chrome runtime pixel-level geometry audit (E-MISSING-RUNTIME-AUDIT,
E-BROKEN-IMG, E-CANVAS-CLIP, E-NODE-OVERLAP, E-STACKED-EDGES,
E-NON-ORTHOGONAL-EDGE, E-EDGE-THROUGH-CARD, E-LABEL-ON-BORDER, E-LABEL-ON-CARD,
E-LABEL-OVERLAP, E-EDGE-THROUGH-LABEL, E-EDGE-THROUGH-TEXT, E-TEXT-OVERFLOW,
W-EDGE-CROSS).
"""
from __future__ import annotations

import argparse
import base64
import json
import pathlib
import re
import sys
from dataclasses import dataclass
from html.parser import HTMLParser

META_LEAK_PATTERNS = [
    r"google\s*主题",
    r"apple\s*主题",
    r"斑马纹",
    r"按规则降级",
    r"离线图标库缺失",
    r"页脚如实声明",
    r"图例不适用",
    r"\bzhitu\b",
    r"html/svg\s*渲染引擎",
]

VALID_EDGE_TYPES = {"default", "accent", "error"}


@dataclass
class Issue:
    severity: str  # "ERROR" | "WARN"
    code: str
    message: str


class ZhituHTMLInspector(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.html_attrs: dict[str, str] = {}
        self.ids: dict[str, set[str]] = {}
        self.cards: list[tuple[str, set[str], str]] = []
        self.nodes: list[str] = []
        self.gantt_bars: list[tuple[str, str]] = []
        self.gantt_rows: list[tuple[int, int, int]] = []  # (row_idx, sum_span, expected_cols)
        self._gantt_cols_stack: list[int | None] = []
        self._gantt_div_depth = 0
        self._in_gantt_row_depth: int | None = None
        self._cur_row_span_sum = 0
        self._cur_row_expected: int | None = None
        self.has_legend = False
        self.legend_swatches: set[str] = set()
        self.has_footer = False
        self.remote_imgs: list[str] = []
        self.data_svg_imgs: list[str] = []
        self.text_chunks: list[str] = []
        self.edges_json = ""
        self._in_edges_script = False
        self._in_style_or_script = False
        self._in_gantt_bar = False
        self._cur_gantt_text: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        amap = {k: (v or "") for k, v in attrs}
        classes = set(amap.get("class", "").split())
        eid = amap.get("id", "")
        style_attr = amap.get("style", "")
        if tag == "html":
            self.html_attrs = amap
        if eid:
            self.ids[eid] = classes
        if "card" in classes:
            self.cards.append((eid or "<anon>", classes, style_attr))
            if eid:
                self.nodes.append(eid)
        elif ("diamond-wrap" in classes or "start-dot" in classes) and eid:
            self.nodes.append(eid)
        if "legend" in classes:
            self.has_legend = True
        if "swatch" in classes:
            if "error" in classes:
                self.legend_swatches.add("error")
            elif "accent" in classes:
                self.legend_swatches.add("accent")
            else:
                self.legend_swatches.add("default")
        if "footer" in classes:
            self.has_footer = True
        if tag == "div":
            self._gantt_div_depth += 1
            if "gantt-grid" in classes:
                m_cols = re.search(r"--gantt-cols\s*:\s*(\d+)", style_attr)
                has_custom_tpl = "grid-template-columns" in style_attr.lower()
                self._gantt_cols_stack.append(None if has_custom_tpl else (int(m_cols.group(1)) if m_cols else None))
            elif "gantt-row" in classes and self._gantt_cols_stack and self._gantt_cols_stack[-1] is not None:
                self._in_gantt_row_depth = self._gantt_div_depth
                self._cur_row_span_sum = 0
                self._cur_row_expected = self._gantt_cols_stack[-1]
            elif "gantt-cell" in classes and self._in_gantt_row_depth is not None:
                m_span = re.search(r"grid-column\s*:\s*[^;]*span\s+(\d+)", style_attr, re.IGNORECASE)
                self._cur_row_span_sum += int(m_span.group(1)) if m_span else 1
        if "gantt-bar" in classes:
            self._in_gantt_bar = True
            self._cur_gantt_text = []
        if tag == "img":
            src = amap.get("src", "")
            if src.startswith(("http://", "https://")):
                self.remote_imgs.append(src)
            elif src.startswith("data:image/svg+xml"):
                self.data_svg_imgs.append(src)
        if tag == "script":
            self._in_style_or_script = True
            if eid == "zhitu-edges":
                self._in_edges_script = True
        if tag == "style":
            self._in_style_or_script = True

    def handle_endtag(self, tag: str) -> None:
        if tag == "script":
            self._in_edges_script = False
            self._in_style_or_script = False
        if tag == "style":
            self._in_style_or_script = False
        if self._in_gantt_bar and tag in ("div", "span"):
            self.gantt_bars.append(("gantt-bar", "".join(self._cur_gantt_text).strip()))
            self._in_gantt_bar = False
        if tag == "div":
            if self._in_gantt_row_depth is not None and self._gantt_div_depth == self._in_gantt_row_depth:
                if self._cur_row_expected is not None:
                    self.gantt_rows.append((len(self.gantt_rows) + 1, self._cur_row_span_sum, self._cur_row_expected))
                self._in_gantt_row_depth = None
                self._cur_row_expected = None
            self._gantt_div_depth = max(0, self._gantt_div_depth - 1)

    def handle_data(self, data: str) -> None:
        if self._in_edges_script:
            self.edges_json += data
        elif not self._in_style_or_script:
            txt = data.strip()
            if txt:
                self.text_chunks.append(txt)
            if self._in_gantt_bar:
                self._cur_gantt_text.append(data)


def audit_html(path: pathlib.Path, strict: bool = False) -> list[Issue]:
    issues: list[Issue] = []
    text = path.read_text(encoding="utf-8")
    p = ZhituHTMLInspector()
    p.feed(text)

    # 1. [E-INVALID-STYLE]
    style = p.html_attrs.get("data-style", "")
    if style not in ("apple", "google"):
        issues.append(Issue("ERROR", "E-INVALID-STYLE", f"<html> data-style={style!r} must be 'apple' or 'google'."))

    # 2. [E-REMOTE-ICON] & [E-BAD-SVG-URI]
    for src in p.remote_imgs:
        issues.append(Issue("ERROR", "E-REMOTE-ICON", f"Un-embedded remote image '{src[:60]}'. Use icons.py Base64 or inline SVG."))
    for idx, src in enumerate(p.data_svg_imgs):
        if ";base64," in src:
            payload = src.split(";base64,", 1)[1]
            try:
                decoded = base64.b64decode(payload).decode("utf-8", errors="ignore").lstrip().lower()
            except Exception:
                decoded = ""
            if (not decoded.startswith("<svg") and not decoded.startswith("<?xml")) or "<html" in decoded or "just a moment" in decoded:
                issues.append(Issue("ERROR", "E-BAD-SVG-URI", f"Embedded SVG #{idx} does not decode to a valid SVG (possible HTML challenge page)."))

    # 3. [E-THIN-FONT-WEIGHT] & [E-MIXED-FONT-STACK]
    if re.search(r"font-weight\s*:\s*300\b", text):
        issues.append(Issue("ERROR", "E-THIN-FONT-WEIGHT", "Found font-weight:300 (renders faint in CJK). Use 400/500/600."))
    if "-apple-system" in text:
        issues.append(Issue("ERROR", "E-MIXED-FONT-STACK", "Found '-apple-system' font stack. Use 'PingFang SC, Microsoft YaHei, Helvetica Neue, Arial, sans-serif'."))

    # 4. Edges JSON validation
    edges = []
    if p.edges_json.strip():
        try:
            parsed = json.loads(p.edges_json)
            if not isinstance(parsed, list):
                issues.append(Issue("ERROR", "E-BAD-EDGES-JSON", "#zhitu-edges JSON must be a JSON array of edge objects."))
            else:
                for idx, item in enumerate(parsed):
                    if not isinstance(item, dict):
                        issues.append(Issue("ERROR", "E-BAD-EDGES-JSON", f"#zhitu-edges item #{idx} must be an object, got {type(item).__name__}."))
                    else:
                        edges.append(item)
        except json.JSONDecodeError as exc:
            issues.append(Issue("ERROR", "E-BAD-EDGES-JSON", f"#zhitu-edges JSON is invalid: {exc}"))

    edge_types = set()
    incident = set()
    for idx, e in enumerate(edges):
        frm, to = e.get("from", ""), e.get("to", "")
        etype = e.get("type", "default")
        edge_types.add(etype)
        incident.add(frm)
        incident.add(to)
        if frm and frm == to:
            issues.append(Issue("ERROR", "E-SELF-LOOP", f"Edge #{idx} '{frm}->{to}' is a self-loop on the same node."))
        if frm not in p.ids:
            issues.append(Issue("ERROR", "E-BROKEN-EDGE-REF", f"Edge #{idx} source id '{frm}' does not exist in HTML."))
        elif "group" in p.ids[frm]:
            issues.append(Issue("ERROR", "E-EDGE-TARGETS-CONTAINER", f"Edge #{idx} starts from container '{frm}'. Connect to a concrete card/diamond."))
        if to not in p.ids:
            issues.append(Issue("ERROR", "E-BROKEN-EDGE-REF", f"Edge #{idx} target id '{to}' does not exist in HTML."))
        elif "group" in p.ids[to]:
            issues.append(Issue("ERROR", "E-EDGE-TARGETS-CONTAINER", f"Edge #{idx} points to container '{to}'. Connect to a concrete card/diamond."))
        if etype not in VALID_EDGE_TYPES:
            issues.append(Issue("ERROR", "E-INVALID-EDGE-TYPE", f"Edge #{idx} uses invalid type {etype!r}. Allowed: {sorted(VALID_EDGE_TYPES)}."))

    # 5. [E-MISSING-LEGEND] & [W-LEGEND-MISMATCH]
    if len(edge_types) >= 2 and not p.has_legend:
        issues.append(Issue("ERROR", "E-MISSING-LEGEND", f"Diagram uses {len(edge_types)} edge types but is missing a .legend bar."))
    if p.has_legend and edges:
        for sw in sorted(p.legend_swatches):
            if sw in ("error", "accent") and sw not in edge_types:
                issues.append(Issue("WARN", "W-LEGEND-MISMATCH", f"Legend declares '{sw}' swatch but diagram has no '{sw}' edges."))

    # 6. [E-CANDY-CARDS]
    highlighted = [
        cid for cid, cls, st in p.cards
        if ("highlight-red" in cls or "highlight-green" in cls or "background:" in st.replace(" ", "").lower())
    ]
    if len(highlighted) > 2:
        issues.append(
            Issue(
                "ERROR",
                "E-CANDY-CARDS",
                f"{len(highlighted)} cards use colored backgrounds ({highlighted[:4]}). Keep normal cards neutral (cardBg) and highlight <=2 key cards.",
            )
        )

    # 7. [E-EMPTY-GANTT-BAR] & [E-GANTT-COL-MISMATCH]
    for idx, (_, txt) in enumerate(p.gantt_bars):
        if not txt:
            issues.append(Issue("ERROR", "E-EMPTY-GANTT-BAR", f"Gantt bar #{idx} is empty. Include concise duration/deliverable text."))
    for r_idx, span_sum, expected in p.gantt_rows:
        if span_sum != expected:
            issues.append(
                Issue(
                    "ERROR",
                    "E-GANTT-COL-MISMATCH",
                    f"Gantt row #{r_idx} has {span_sum} column slot(s) across .gantt-cell children, expected {expected} (--gantt-cols: {expected}).",
                )
            )

    # 8. [E-INTERNAL-META-LEAK]
    for chunk in p.text_chunks:
        for pat in META_LEAK_PATTERNS:
            if re.search(pat, chunk, re.IGNORECASE):
                issues.append(Issue("ERROR", "E-INTERNAL-META-LEAK", f"Visible text leaks internal wording /{pat}/: '{chunk[:40]}'"))
                break

    # 9. [W-DISCONNECTED-CARD]
    if len(edges) >= 3 and len(p.nodes) >= 3:
        for nid in p.nodes:
            if nid not in incident:
                issues.append(Issue("WARN", "W-DISCONNECTED-CARD", f"Node '{nid}' has no incoming or outgoing edges."))

    # 10. [W-MISSING-FOOTER]
    if not p.has_footer:
        issues.append(Issue("WARN", "W-MISSING-FOOTER", "Missing .footer attribution line."))

    if strict:
        for i in issues:
            if i.severity == "WARN":
                i.severity = "ERROR"
    return issues


def main() -> int:
    ap = argparse.ArgumentParser(description="zhitu mandatory HTML diagram static audit gate")
    ap.add_argument("files", nargs="+", type=pathlib.Path)
    ap.add_argument("--strict", action="store_true")
    args = ap.parse_args()

    errs_total = 0
    for f in args.files:
        if not f.exists():
            print(f"[ERROR] File not found: {f}")
            errs_total += 1
            continue
        issues = audit_html(f, strict=args.strict)
        errs = [i for i in issues if i.severity == "ERROR"]
        warns = [i for i in issues if i.severity == "WARN"]
        errs_total += len(errs)
        status = "PASS" if not errs else "FAIL"
        print(f"=== STATIC AUDIT {status}: {f.name} ({len(errs)} error(s), {len(warns)} warning(s)) ===")
        for i in issues:
            print(f"  [{i.severity}] [{i.code}] {i.message}")
    return 1 if errs_total > 0 else 0


if __name__ == "__main__":
    sys.exit(main())
