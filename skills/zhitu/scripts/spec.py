#!/usr/bin/env python3
"""
zhitu structured input — MIT License. Turns a JSON spec into (body, edges, width).

Types: "architecture" {left?, layers[]}, "flow" {columns, cells[]}, "gantt" {weeks, phases[], milestones?}.
See examples/*.json. All text is HTML-escaped.
"""
from __future__ import annotations

from html import escape

import icons

COLORS = {"blue", "green", "purple", "amber", "red", "neutral"}
LEGEND = {"accent": "accent", "default": "", "error": "error"}


def _color(value, default="neutral"):
    value = value or default
    if value not in COLORS:
        raise ValueError(f"Unknown color {value!r}; use one of {sorted(COLORS)}")
    return value


def _icon(name):
    if not name:
        return ""
    return icons.inline_semantic_svg(name) if name in icons.SEMANTIC_ICONS else icons.fetch_brand_html(name)


def _node(n):
    kind = n.get("kind", "card")
    nid = escape(n["id"])
    if kind == "start":
        return f'<div class="start-dot" id="{nid}"></div>'
    if kind == "decision":
        return (f'<div class="diamond-wrap" id="{nid}"><svg class="diamond-svg" viewBox="0 0 260 76" preserveAspectRatio="none">'
                '<polygon points="130,2 258,38 130,74 2,38" fill="var(--decision-bg)" stroke="var(--decision-border)" stroke-width="1.4"/>'
                f'</svg><div class="diamond-text">{escape(n["title"])}</div></div>')
    if kind != "card":
        raise ValueError(f"Unknown node kind {kind!r}")
    hl = n.get("highlight")
    if hl is not None and hl not in ("red", "green"):
        raise ValueError(f"Unknown highlight {hl!r}; use 'red' or 'green'")
    extra = f" highlight-{hl}" if hl else ""
    pill = f'<div class="pills"><span class="pill">{escape(n["pill"])}</span></div>' if n.get("pill") else ""
    return (f'<div class="card{extra}" id="{nid}"><div class="badge {_color(n.get("color"))}">{_icon(n.get("icon"))}</div>'
            f'<div class="card-body"><div class="card-title">{escape(n["title"])}</div>'
            f'<div class="card-sub">{escape(n.get("sub", ""))}</div></div>{pill}</div>')


def _group(g, inner_class, style=""):
    nodes = "".join(_node(n) for n in g["nodes"])
    return (f'<div class="group tonal-{_color(g.get("color"))}"><div class="group-hdr">'
            f'<div class="group-title">{escape(g["title"])}</div></div>'
            f'<div class="{inner_class}" style="{style}">{nodes}</div></div>')


def _architecture(spec):
    layers = "".join(
        _group(g, f'grid-{len(g["nodes"])}' if len(g["nodes"]) in (2, 4) else "card-stack") for g in spec["layers"])
    stack = f'<div class="col-stack">{layers}</div>'
    if not spec.get("left"):
        return stack
    left = _group(spec["left"], "card-stack", "height:calc(100% - 36px); justify-content:space-around;")
    return f'<div class="arch-layout">{left}{stack}</div>'


def _flow(spec):
    columns = int(spec["columns"])
    cells = "".join(_node(c) if c else "<div></div>" for c in spec["cells"])
    return (f'<div style="display:grid; grid-template-columns:repeat({columns}, minmax(0,1fr)); '
            f'gap:68px 72px; align-items:center; justify-items:stretch;">{cells}</div>')


def _gantt(spec):
    weeks = int(spec["weeks"])
    out = ['<div class="gantt-head">阶段 / 任务</div>']
    out += [f'<div class="gantt-head">W{i}</div>' for i in range(1, weeks + 1)]

    def row(label, color, cells, i):
        return (f'<div class="gantt-row {"odd" if i % 2 else "even"}"><div class="gantt-task">'
                f'<span class="dot {color}"></span>{escape(label)}</div>{cells}</div>')

    empty = '<div class="gantt-cell"></div>'
    count = 0
    for phase in spec["phases"]:
        color = _color(phase.get("color"), "blue")
        out.append(f'<div class="gantt-phase {color}"><span>{escape(phase["name"])}</span>'
                   f'<span>{escape(phase.get("range", ""))}</span></div>')
        for task in phase["tasks"]:
            start, span = int(task["start"]), int(task.get("span", 1))
            if start < 1 or span < 1 or start + span - 1 > weeks:
                raise ValueError(f"Task {task['name']!r} falls outside weeks 1..{weeks}")
            cell = (f'<div class="gantt-cell" style="grid-column: span {span};">'
                    f'<div class="gantt-bar {color}">{escape(task["label"])}</div></div>')
            out.append(row(task["name"], color, empty * (start - 1) + cell + empty * (weeks - start - span + 1), count))
            count += 1
    marks = {int(m["week"]): m["label"] for m in spec.get("milestones", [])}
    if marks:
        if not all(1 <= w <= weeks for w in marks):
            raise ValueError("Milestone week out of range")
        cells = "".join(
            f'<div class="gantt-cell"><div class="ms-cell"><span class="ms-diamond"></span><span class="ms-label">'
            f'{escape(marks[w])}</span></div></div>' if w in marks else empty for w in range(1, weeks + 1))
        out.append(row("关键里程碑", "amber", cells, count))
    return (f'<div class="gantt"><div class="gantt-grid" style="--gantt-cols: {weeks}; --gantt-task-w: 260px;">'
            f'{"".join(out)}</div></div>')


def render_spec(spec: dict) -> tuple[str, list, int]:
    makers = {"architecture": (_architecture, 1440), "flow": (_flow, 1360), "gantt": (_gantt, 1440)}
    try:
        make, width = makers[spec["type"]]
        title = escape(spec["title"])
        subtitle = escape(spec.get("subtitle", ""))
        legend = "".join(
            f'<div class="legend-item"><span class="swatch {LEGEND[k]}"></span>{escape(v)}</div>'
            for k, v in spec.get("legend", {}).items())
        legend = f'<div class="legend">{legend}</div>' if legend else ""
        body = (f'<div class="header"><div><div class="title">{title}</div><div class="subtitle">{subtitle}</div></div>'
                f'{legend}</div>{make(spec)}<div class="footer"><span>{title}</span></div>')
        return body, spec.get("edges", []), width
    except KeyError as exc:
        raise ValueError(f"Spec is missing or has an unknown key: {exc}") from exc
