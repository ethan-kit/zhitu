#!/usr/bin/env python3
"""
zhitu renderer + Chrome runtime pixel gate (render.py)
MIT License · Copyright (c) 2026 Ethan.

Features:
  1. Executes Chrome/Edge headless --dump-dom to measure exact auto-fit canvas
     dimensions (#zhitu-runtime-meta) AND run pixel-level geometry audit
     (#zhitu-runtime-audit: E-BROKEN-IMG, E-CANVAS-CLIP, E-NODE-OVERLAP,
     E-STACKED-EDGES, E-EDGE-THROUGH-CARD, E-LABEL-ON-BORDER, E-LABEL-ON-CARD,
     E-LABEL-OVERLAP, E-EDGE-THROUGH-LABEL, E-EDGE-THROUGH-TEXT, E-TEXT-OVERFLOW,
     W-EDGE-CROSS).
  2. Refuses to export PNG if ANY runtime ERROR (or edge crossing, unless
     --allow-crossings is set) is detected.
  3. Exports crisp 2x Retina Light & Dark PNGs from a single HTML file.
  4. Supports --both to render Apple HIG + Google Cloud/M3 (4 PNGs) from ONE HTML.
  5. Optional on-demand --pdf (vector PDF) and --html (pan/zoom Light/Dark viewer).
"""
from __future__ import annotations

import argparse
import base64
from concurrent.futures import ThreadPoolExecutor
import html as html_mod
import json
import os
import pathlib
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import threading

_BROWSER_SEM: threading.Semaphore | None = None


def run_browser_cmd(cmd: list[str], timeout: int = 30, retries: int = 1) -> subprocess.CompletedProcess:
    """Run Chrome under the global concurrency semaphore with automatic transient retry."""
    last_err: Exception | None = None
    for attempt in range(retries + 1):
        try:
            if _BROWSER_SEM is not None:
                with _BROWSER_SEM:
                    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
            else:
                res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
            if res.returncode == 0 or attempt == retries:
                return res
        except subprocess.TimeoutExpired as exc:
            last_err = exc
            if attempt == retries:
                raise RuntimeError(f"Browser command timed out after {timeout}s (attempts={retries + 1})") from exc
    raise RuntimeError(f"Browser command failed: {last_err}")

BROWSER_CANDIDATES = [
    # macOS
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    # Windows
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    # PATH (Linux / macOS / Windows)
    shutil.which("google-chrome"),
    shutil.which("chromium"),
    shutil.which("chromium-browser"),
    shutil.which("microsoft-edge"),
    shutil.which("chrome"),
    shutil.which("msedge"),
]


def find_browser() -> str:
    for c in BROWSER_CANDIDATES:
        if c and pathlib.Path(c).exists():
            return str(c)
    raise FileNotFoundError(
        "No Chrome/Edge/Chromium browser found. Install Google Chrome or Microsoft Edge."
    )


def sandbox_flags() -> list[str]:
    """Keep Chrome's sandbox on, except for root or an explicit opt-out."""
    is_root = hasattr(os, "geteuid") and os.geteuid() == 0
    return ["--no-sandbox"] if is_root or os.environ.get("ZHITU_NO_SANDBOX") == "1" else []


def infer_canvas_size(html_text: str) -> tuple[int, int]:
    w_m = re.search(r"\.canvas\s*\{[^}]*?\bwidth:\s*(\d+)px", html_text, re.S)
    h_m = re.search(r"\.canvas\s*\{[^}]*?\b(?:min-)?height:\s*(\d+)px", html_text, re.S)
    w = int(w_m.group(1)) if w_m else 1440
    h = int(h_m.group(1)) if h_m else 860
    return w, h


def set_mode(html_text: str, mode: str) -> str:
    if 'data-mode="' in html_text:
        return re.sub(r'data-mode="(?:light|dark)"', f'data-mode="{mode}"', html_text, count=1)
    return html_text.replace("<html", f'<html data-mode="{mode}"', 1)


def set_style(html_text: str, style: str) -> str:
    if 'data-style="' in html_text:
        return re.sub(r'data-style="(?:apple|google)"', f'data-style="{style}"', html_text, count=1)
    return html_text.replace("<html", f'<html data-style="{style}"', 1)


def set_nonce(html_text: str, nonce: str) -> str:
    if 'data-zhitu-nonce="' in html_text:
        return re.sub(r'data-zhitu-nonce="[^"]*"', f'data-zhitu-nonce="{nonce}"', html_text, count=1)
    return html_text.replace("<html", f'<html data-zhitu-nonce="{nonce}"', 1)


def inspect_runtime(
    browser: str,
    html_path: pathlib.Path,
    w: int,
    h: int,
    strict: bool = False,
    allow_crossings: bool = False,
    expected_nonce: str = "",
    profile_dir: pathlib.Path | None = None,
) -> tuple[tuple[int, int], list[dict]]:
    """Run headless Chrome --dump-dom to get exact auto-fit (w, h) + runtime geometry audit issues."""
    cmd = [
        browser,
        "--headless=new",
        "--disable-gpu",
        *sandbox_flags(),
        "--hide-scrollbars",
        f"--window-size={w},{max(h, 1600)}",
        "--virtual-time-budget=2500",
        "--dump-dom",
    ]
    if profile_dir is not None:
        cmd.append(f"--user-data-dir={profile_dir}")
    cmd.append(html_path.resolve().as_uri())
    res = run_browser_cmd(cmd, timeout=30, retries=1)
    if res.returncode != 0:
        raise RuntimeError(f"Runtime audit dump-dom failed: {res.stderr.strip()}")

    real_w, real_h = w, h
    mm = re.search(r'<script[^>]*id="zhitu-runtime-meta"[^>]*>(.*?)</script>', res.stdout, re.S)
    ma = re.search(r'<script[^>]*id="zhitu-runtime-audit"[^>]*>(.*?)</script>', res.stdout, re.S)
    has_audited_attr = 'data-zhitu-audited="1"' in res.stdout[:800]
    if not mm or not ma or not has_audited_attr:
        return (real_w, real_h), [{
            "severity": "ERROR",
            "code": "E-MISSING-RUNTIME-AUDIT",
            "message": (
                "HTML did not execute zhitu template runtime audit "
                "(missing data-zhitu-audited / #zhitu-runtime-meta / #zhitu-runtime-audit). "
                "Build diagrams from assets/template.html."
            ),
        }]

    meta = json.loads(mm.group(1))
    if expected_nonce and meta.get("nonce") != expected_nonce:
        return (real_w, real_h), [{
            "severity": "ERROR",
            "code": "E-MISSING-RUNTIME-AUDIT",
            "message": (
                "Runtime audit nonce mismatch (static/forged audit tags detected). "
                "Build diagrams from assets/template.html."
            ),
        }]
    real_w = int(meta.get("width", w))
    real_h = int(meta.get("height", h))
    issues: list[dict] = json.loads(ma.group(1))

    # Cross-check declared edges count vs renderedEdges to catch forged/stale audit tags
    me = re.search(r'<script[^>]*id="zhitu-edges"[^>]*>(.*?)</script>', html_path.read_text(encoding="utf-8"), re.S)
    if me and me.group(1).strip():
        try:
            decl = json.loads(me.group(1))
            if isinstance(decl, list) and int(meta.get("declaredEdges", -1)) != len(decl):
                issues.append({
                    "severity": "ERROR",
                    "code": "E-MISSING-RUNTIME-AUDIT",
                    "message": (
                        f"Runtime meta declaredEdges ({meta.get('declaredEdges')}) does not match "
                        f"#zhitu-edges length ({len(decl)})."
                    ),
                })
        except Exception:
            pass
    for i in issues:
        if strict and i.get("severity") == "WARN":
            i["severity"] = "ERROR"
        elif not allow_crossings and i.get("code") == "W-EDGE-CROSS":
            i["severity"] = "ERROR"
    return (real_w, real_h), issues


def screenshot_html(
    browser: str,
    html_path: pathlib.Path,
    out_png: pathlib.Path,
    w: int,
    h: int,
    scale: int,
    profile_dir: pathlib.Path | None = None,
) -> None:
    out_png.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        browser,
        "--headless=new",
        "--disable-gpu",
        *sandbox_flags(),
        "--hide-scrollbars",
        f"--force-device-scale-factor={scale}",
        f"--window-size={w},{h}",
        "--virtual-time-budget=2500",
        f"--screenshot={out_png}",
    ]
    if profile_dir is not None:
        cmd.append(f"--user-data-dir={profile_dir}")
    cmd.append(html_path.resolve().as_uri())
    res = run_browser_cmd(cmd, timeout=30, retries=1)
    if res.returncode != 0 or not out_png.exists() or out_png.stat().st_size == 0:
        raise RuntimeError(f"Browser render failed: {res.stderr.strip() or res.stdout.strip()}")
    print(f"OK [png {scale}x {w}x{h}] -> {out_png} ({out_png.stat().st_size} bytes)")


def export_pdf(
    browser: str,
    html_path: pathlib.Path,
    out_pdf: pathlib.Path,
    w: int,
    h: int,
    profile_dir: pathlib.Path | None = None,
) -> None:
    out_pdf.parent.mkdir(parents=True, exist_ok=True)
    # Inject exact @page dimensions so Chrome exports a single unclipped vector page
    raw_html = html_path.read_text(encoding="utf-8")
    page_css = (
        f"<style>@page {{ size: {w}px {h}px; margin: 0; }} "
        f"@media print {{ html, body {{ margin: 0; padding: 0; width: {w}px; height: {h}px; overflow: hidden; }} "
        f".canvas {{ box-shadow: none !important; }} }}</style>"
    )
    pdf_html_text = raw_html.replace("</head>", f"{page_css}\n</head>", 1) if "</head>" in raw_html else page_css + raw_html
    pdf_tmp = html_path.with_name(html_path.stem + "-pdf.html")
    pdf_tmp.write_text(pdf_html_text, encoding="utf-8")
    cmd = [
        browser,
        "--headless=new",
        "--disable-gpu",
        *sandbox_flags(),
        f"--window-size={w},{h}",
        "--virtual-time-budget=2500",
        "--no-pdf-header-footer",
        f"--print-to-pdf={out_pdf}",
    ]
    if profile_dir is not None:
        cmd.append(f"--user-data-dir={profile_dir}")
    cmd.append(pdf_tmp.resolve().as_uri())
    try:
        res = run_browser_cmd(cmd, timeout=30, retries=1)
    finally:
        if pdf_tmp.exists():
            pdf_tmp.unlink()
    if res.returncode != 0 or not out_pdf.exists() or out_pdf.stat().st_size == 0:
        raise RuntimeError(f"PDF export failed: {res.stderr.strip() or res.stdout.strip()}")
    print(f"OK [pdf {w}x{h}] -> {out_pdf} ({out_pdf.stat().st_size} bytes)")


def write_interactive_html(light_png: pathlib.Path, dark_png: pathlib.Path, out_html: pathlib.Path, title: str) -> None:
    safe_title = html_mod.escape(title, quote=True)
    lb64 = base64.b64encode(light_png.read_bytes()).decode("ascii")
    db64 = base64.b64encode(dark_png.read_bytes()).decode("ascii")
    viewer = f"""<!DOCTYPE html>
<html lang="zh-CN" data-mode="light">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{safe_title}</title>
<style>
  html,body{{margin:0;height:100%;overflow:hidden;font-family:"PingFang SC","Microsoft YaHei",sans-serif}}
  html[data-mode="light"] body{{background:#F5F5F7}} html[data-mode="dark"] body{{background:#0B0B0D}}
  #stage{{position:absolute;inset:0;cursor:grab}} #stage:active{{cursor:grabbing}}
  #stage img{{position:absolute;left:50%;top:50%;max-width:none;transform-origin:center;user-select:none;-webkit-user-drag:none}}
  html[data-mode="light"] #img-dark,html[data-mode="dark"] #img-light{{display:none}}
  #bar{{position:fixed;left:16px;bottom:16px;display:flex;gap:8px;z-index:2}}
  #bar button{{border:1px solid rgba(128,128,128,.35);border-radius:999px;padding:6px 14px;font-size:12px;cursor:pointer;backdrop-filter:blur(8px)}}
  html[data-mode="light"] #bar button{{background:rgba(255,255,255,.85);color:#1D1D1F}}
  html[data-mode="dark"] #bar button{{background:rgba(28,28,30,.85);color:#F5F5F7}}
</style>
</head>
<body>
<div id="stage">
  <img id="img-light" src="data:image/png;base64,{lb64}" alt="{safe_title} (light)"/>
  <img id="img-dark" src="data:image/png;base64,{db64}" alt="{safe_title} (dark)"/>
</div>
<div id="bar">
  <button id="toggle">切换深色 / 浅色</button>
  <button id="reset">重置缩放</button>
</div>
<script>
  let sc=1,tx=0,ty=0,drag=false,sx=0,sy=0;
  const imgs=[document.getElementById('img-light'),document.getElementById('img-dark')];
  function apply(){{imgs.forEach(i=>i.style.transform=`translate(calc(-50% + ${{tx}}px), calc(-50% + ${{ty}}px)) scale(${{sc}})`)}}
  function fit(){{const i=imgs[0];if(!i.naturalWidth)return;sc=Math.min((innerWidth-40)/i.naturalWidth,(innerHeight-60)/i.naturalHeight,1);tx=0;ty=0;apply()}}
  imgs[0].onload=fit; window.onresize=fit;
  const st=document.getElementById('stage');
  st.onwheel=e=>{{e.preventDefault();sc=Math.max(0.2,Math.min(4,sc*(e.deltaY<0?1.1:0.9)));apply()}};
  st.onmousedown=e=>{{drag=true;sx=e.clientX-tx;sy=e.clientY-ty}};
  window.onmousemove=e=>{{if(!drag)return;tx=e.clientX-sx;ty=e.clientY-sy;apply()}};
  window.onmouseup=()=>drag=false;
  document.getElementById('toggle').onclick=()=>{{const h=document.documentElement;h.dataset.mode=h.dataset.mode==='light'?'dark':'light'}};
  document.getElementById('reset').onclick=fit;
</script>
</body></html>"""
    out_html.write_text(viewer, encoding="utf-8")
    print(f"OK [html viewer] -> {out_html} ({out_html.stat().st_size} bytes)")


def render_one_style(
    browser: str,
    html_text: str,
    label_name: str,
    out_dir: pathlib.Path,
    base: str,
    args: argparse.Namespace,
) -> int:
    dw, dh = infer_canvas_size(html_text)
    req_w = args.width or dw
    with tempfile.TemporaryDirectory() as td:
        td_path = pathlib.Path(td)
        nonce = secrets.token_hex(8)
        audit_html = td_path / f"{base}-audit.html"
        audit_html.write_text(set_nonce(html_text, nonce), encoding="utf-8")
        (auto_w, auto_h), rt_issues = inspect_runtime(
            browser,
            audit_html,
            req_w,
            args.height or dh,
            strict=args.strict,
            allow_crossings=args.allow_crossings,
            expected_nonce=nonce,
            profile_dir=td_path / "prof-audit",
        )
        w = args.width or auto_w
        h = args.height or auto_h

        if args.json:
            # With --both, one report per style: <name>.apple.json / <name>.google.json
            target = args.json
            if args.both:
                style = "google" if 'data-style="google"' in html_text else "apple"
                target = target.with_name(f"{target.stem}.{style}{target.suffix}")
            target.parent.mkdir(parents=True, exist_ok=True)
            ok = not any(i.get("severity") == "ERROR" for i in rt_issues)
            target.write_text(json.dumps({"ok": ok, "width": w, "height": h, "issues": rt_issues}, ensure_ascii=False, indent=2), encoding="utf-8")

        if not args.skip_runtime_audit:
            errs = [i for i in rt_issues if i.get("severity") == "ERROR"]
            warns = [i for i in rt_issues if i.get("severity") == "WARN"]
            status = "PASS" if not errs else "FAIL"
            print(
                f"=== RUNTIME GEOMETRY AUDIT {status}: {label_name} "
                f"({len(errs)} error(s), {len(warns)} warning(s), auto-size={w}x{h}) ==="
            )
            for i in rt_issues:
                print(f"  [{i['severity']}] [{i['code']}] {i['message']}")
            if errs:
                codes = {i.get("code") for i in errs}
                if "E-EDGE-THROUGH-CARD" in codes or "E-NON-ORTHOGONAL-EDGE" in codes:
                    print(
                        "Hint: For cross-layer edges, use route:'right-loop' or 'bottom-loop' "
                        "(do NOT hand-write diagonal points or probe pixel coords).",
                        file=sys.stderr,
                    )
                if "W-EDGE-CROSS" in codes:
                    print(
                        "Hint: Swap column order of aligned layers, route cross-layer edges via "
                        "'right-loop'/'bottom-loop', drop non-essential dashed lines, or pass "
                        "--allow-crossings if the graph is genuinely non-planar.",
                        file=sys.stderr,
                    )
                print(
                    "Aborting export due to runtime geometry errors. Fix HTML/edges and retry.",
                    file=sys.stderr,
                )
                return 1

        if args.single:
            if not args.out:
                raise SystemExit("--single requires --out")
            screenshot_html(browser, audit_html, args.out, w, h, args.scale, profile_dir=td_path / "prof-single")
            if args.pdf:
                export_pdf(browser, audit_html, args.out.with_suffix(".pdf"), w, h, profile_dir=td_path / "prof-single-pdf")
            return 0

        emitted: dict[str, pathlib.Path] = {}
        tasks: list[tuple[str, pathlib.Path, pathlib.Path, pathlib.Path]] = []
        for idx, mode in enumerate(("light", "dark")):
            tmp_html = td_path / f"{base}-{mode}.html"
            tmp_html.write_text(set_mode(html_text, mode), encoding="utf-8")
            out_png = out_dir / f"{base}-{mode}.png"
            emitted[mode] = out_png
            tasks.append(("png", tmp_html, out_png, td_path / f"prof-png-{idx}"))
            if args.pdf:
                tasks.append(("pdf", tmp_html, out_dir / f"{base}-{mode}.pdf", td_path / f"prof-pdf-{idx}"))

        def run_one(t: tuple[str, pathlib.Path, pathlib.Path, pathlib.Path]) -> None:
            kind, src_h, dst_p, prof = t
            if kind == "png":
                screenshot_html(browser, src_h, dst_p, w, h, args.scale, profile_dir=prof)
            else:
                export_pdf(browser, src_h, dst_p, w, h, profile_dir=prof)

        workers = max(1, min(args.jobs, len(tasks)))
        if workers == 1:
            for t in tasks:
                run_one(t)
        else:
            with ThreadPoolExecutor(max_workers=workers) as ex:
                list(ex.map(run_one, tasks))

        if args.html and "light" in emitted and "dark" in emitted:
            write_interactive_html(emitted["light"], emitted["dark"], out_dir / f"{base}.html", base)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="zhitu Chrome/Edge runtime-audited 2x PNG exporter")
    ap.add_argument("input", type=pathlib.Path, help="Input zhitu HTML file")
    ap.add_argument("--out-dir", type=pathlib.Path, help="Output dir (emits <name>-light.png & <name>-dark.png)")
    ap.add_argument("--name", help="Base filename when using --out-dir (default: input stem)")
    ap.add_argument("--out", "-o", type=pathlib.Path, help="Single output PNG path (with --single)")
    ap.add_argument("--single", action="store_true", help="Render only the HTML as-authored")
    ap.add_argument("--both", action="store_true", help="Render BOTH apple/ and google/ (4 PNGs) from one HTML")
    ap.add_argument("--width", type=int, help="Override viewport width in px")
    ap.add_argument("--height", type=int, help="Override viewport height in px (default: auto-fit)")
    ap.add_argument("--scale", "-s", type=int, default=2, help="Device scale factor (default: 2)")
    ap.add_argument("--jobs", "-j", type=int, default=min(3, os.cpu_count() or 2), help="Concurrent browser renders (default: min(3, CPUs))")
    ap.add_argument("--pdf", action="store_true", help="Also export vector PDF (on-demand)")
    ap.add_argument("--html", action="store_true", help="Also emit interactive pan/zoom Light/Dark HTML viewer (on-demand)")
    ap.add_argument("--strict", action="store_true", help="Treat all runtime WARN as ERROR")
    ap.add_argument("--allow-crossings", action="store_true", help="Allow W-EDGE-CROSS as WARN instead of blocking")
    ap.add_argument("--skip-runtime-audit", action="store_true", help="Skip runtime pixel-level geometry gate")
    ap.add_argument("--json", type=pathlib.Path, help="Write the runtime audit result to a JSON file")
    args = ap.parse_args()

    global _BROWSER_SEM
    _BROWSER_SEM = threading.Semaphore(max(1, args.jobs))

    try:
        browser = find_browser()
        html_text = args.input.read_text(encoding="utf-8")
        out_dir = args.out_dir or args.input.parent
        base = args.name or args.input.stem

        if args.both:
            if args.single:
                ap.error("--both cannot be combined with --single")
            if args.jobs > 1:
                with ThreadPoolExecutor(max_workers=2) as ex:
                    futs = [
                        ex.submit(
                            render_one_style,
                            browser,
                            set_style(html_text, style),
                            f"{args.input.name} [style={style}]",
                            out_dir / style,
                            base,
                            args,
                        )
                        for style in ("apple", "google")
                    ]
                    rcs = [f.result() for f in futs]
                for rc in rcs:
                    if rc != 0:
                        return rc
                return 0
            for style in ("apple", "google"):
                styled_html = set_style(html_text, style)
                rc = render_one_style(
                    browser,
                    styled_html,
                    f"{args.input.name} [style={style}]",
                    out_dir / style,
                    base,
                    args,
                )
                if rc != 0:
                    return rc
            return 0

        return render_one_style(browser, html_text, args.input.name, out_dir, base, args)
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
