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
  5. Optional on-demand --pdf (vector PDF), --svg (pure vector SVG), and --html (pan/zoom Light/Dark viewer).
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


_SVG_EXPORTER_JS = r"""
<script>
(function(){
  function esc(s){return String(s||"").replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;");}
  function num(v){const n=parseFloat(v);return Number.isFinite(n)?n:0;}
  function round(v){return Math.round(v*100)/100;}
  function parseColor(c){
    if(!c||c==="transparent"||c==="rgba(0, 0, 0, 0)")return {color:"none",opacity:0};
    const m=c.match(/^rgba?\(\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)(?:\s*,\s*([\d.]+))?\s*\)$/);
    if(!m)return {color:c,opacity:1};
    const r=Math.round(+m[1]),g=Math.round(+m[2]),b=Math.round(+m[3]);
    const a=m[4]===undefined?1:+m[4];
    if(a<=0)return {color:"none",opacity:0};
    const hex="#"+[r,g,b].map(x=>x.toString(16).padStart(2,"0")).join("");
    return {color:hex,opacity:Math.round(a*1000)/1000};
  }
  function emitSvg(){
    const canvas=document.querySelector(".canvas")||document.body;
    const cb=canvas.getBoundingClientRect();
    const W=Math.round(cb.width), H=Math.round(cb.height);
    const ox=cb.left, oy=cb.top;
    const csCanvas=getComputedStyle(canvas);
    const bg=parseColor(csCanvas.backgroundColor);
    const isDark=document.documentElement.getAttribute("data-mode")==="dark";

    const parts=[];
    const defs=[];
    if(!isDark){
      defs.push('<filter id="zh-shadow" x="-10%" y="-10%" width="120%" height="130%"><feDropShadow dx="0" dy="1.5" stdDeviation="3" flood-color="#000000" flood-opacity="0.06"/></filter>');
    }
    const edgesSvg=document.getElementById("zhitu-edges-svg")||canvas.querySelector("svg.edges-layer");
    let edgeInner="";
    if(edgesSvg){
      const d=edgesSvg.querySelector("defs");
      if(d)defs.push(d.innerHTML);
      const clone=edgesSvg.cloneNode(true);
      const cd=clone.querySelector("defs");
      if(cd)cd.remove();
      edgeInner=clone.innerHTML;
    }

    function rectAttr(el,r,fillFallback,withShadow){
      const cs=getComputedStyle(el);
      const f=parseColor(cs.backgroundColor);
      const b=parseColor(cs.borderTopColor);
      const bw=num(cs.borderTopWidth);
      const rad=Math.min(num(cs.borderTopLeftRadius),r.width/2,r.height/2);
      const fill=f.color==="none"?(fillFallback||"none"):f.color;
      const fo=f.color==="none"?1:f.opacity;
      let s='<rect x="'+round(r.left-ox)+'" y="'+round(r.top-oy)+'" width="'+round(r.width)+'" height="'+round(r.height)+'"';
      if(rad>0)s+=' rx="'+round(rad)+'" ry="'+round(rad)+'"';
      s+=' fill="'+fill+'"';
      if(fo<1&&fill!=="none")s+=' fill-opacity="'+fo+'"';
      if(bw>0&&b.color!=="none"){
        s+=' stroke="'+b.color+'" stroke-width="'+round(bw)+'"';
        if(b.opacity<1)s+=' stroke-opacity="'+b.opacity+'"';
      }
      if(withShadow&&!isDark&&cs.boxShadow&&cs.boxShadow!=="none")s+=' filter="url(#zh-shadow)"';
      return s+'/>';
    }

    function emitText(el,overrideX,overrideAnchor){
      if(!el)return;
      const cs=getComputedStyle(el);
      if(cs.display==="none"||cs.visibility==="hidden"||num(cs.opacity)===0)return;
      const raw=(el.textContent||"").trim();
      if(!raw)return;
      const col=parseColor(cs.color);
      const fs=num(cs.fontSize);
      const fw=cs.fontWeight||"400";
      const ff=(cs.fontFamily||'"PingFang SC","Helvetica Neue",Arial,sans-serif').replace(/"/g,"'");
      const ta=overrideAnchor||(cs.textAlign==="center"?"middle":cs.textAlign==="right"?"end":"start");
      const lines=[];
      const walker=document.createTreeWalker(el,NodeFilter.SHOW_TEXT,null);
      let node;
      const lineMap=new Map();
      while((node=walker.nextNode())){
        const t=node.nodeValue;
        if(!t||!t.trim())continue;
        for(let i=0;i<t.length;i++){
          const range=document.createRange();
          range.setStart(node,i);range.setEnd(node,i+1);
          const rr=range.getBoundingClientRect();
          if(!rr||rr.width===0&&rr.height===0)continue;
          const key=Math.round(rr.top/6)*6;
          if(!lineMap.has(key))lineMap.set(key,{left:rr.left,right:rr.right,top:rr.top,bottom:rr.bottom,text:""});
          const entry=lineMap.get(key);
          entry.left=Math.min(entry.left,rr.left);
          entry.right=Math.max(entry.right,rr.right);
          entry.top=Math.min(entry.top,rr.top);
          entry.bottom=Math.max(entry.bottom,rr.bottom);
          entry.text+=t[i];
        }
      }
      const keys=Array.from(lineMap.keys()).sort((a,b)=>a-b);
      for(const k of keys){
        const entry=lineMap.get(k);
        const txt=entry.text.trim();
        if(!txt)continue;
        const x=overrideX!==undefined?overrideX:(ta==="middle"?(entry.left+entry.right)/2-ox:ta==="end"?entry.right-ox:entry.left-ox);
        const y=(entry.top+entry.bottom)/2-oy+fs*0.35;
        let tag='<text x="'+round(x)+'" y="'+round(y)+'" fill="'+(col.color==="none"?"#1d1d1f":col.color)+'"';
        if(col.opacity<1)tag+=' fill-opacity="'+col.opacity+'"';
        tag+=' font-family="'+ff+'" font-size="'+round(fs)+'px" font-weight="'+fw+'" text-anchor="'+ta+'">'+esc(txt)+'</text>';
        parts.push(tag);
      }
    }

    function emitInlineSvg(svgEl){
      const r=svgEl.getBoundingClientRect();
      if(r.width<=0||r.height<=0)return;
      const cs=getComputedStyle(svgEl);
      const col=parseColor(cs.color);
      const vb=(svgEl.getAttribute("viewBox")||("0 0 "+r.width+" "+r.height)).trim().split(/[\s,]+/).map(Number);
      const clone=svgEl.cloneNode(true);
      clone.setAttribute("x",String(round(r.left-ox)));
      clone.setAttribute("y",String(round(r.top-oy)));
      clone.setAttribute("width",String(round(r.width)));
      clone.setAttribute("height",String(round(r.height)));
      clone.removeAttribute("class");
      clone.removeAttribute("style");
      let s=clone.outerHTML;
      if(col.color!=="none")s=s.replace(/currentColor/g,col.color);
      parts.push(s);
    }

    // 1. Canvas background
    parts.push('<rect x="0" y="0" width="'+W+'" height="'+H+'" fill="'+(bg.color==="none"?"#ffffff":bg.color)+'"/>');

    // 2. Top accent bar (Google style)
    canvas.querySelectorAll(".top-accent-bar span").forEach(sp=>{
      const r=sp.getBoundingClientRect();
      if(r.width>0&&r.height>0)parts.push(rectAttr(sp,r));
    });

    // 3. Groups
    canvas.querySelectorAll(".group").forEach(g=>{
      const r=g.getBoundingClientRect();
      if(r.width<=0||r.height<=0)return;
      parts.push(rectAttr(g,r,null,true));
    });
    canvas.querySelectorAll(".group-title, .group-meta").forEach(el=>emitText(el));

    // 4. Cards & special nodes
    canvas.querySelectorAll(".card, .terminal").forEach(el=>{
      const r=el.getBoundingClientRect();
      if(r.width<=0||r.height<=0)return;
      parts.push(rectAttr(el,r,null,true));
    });
    canvas.querySelectorAll(".start-dot").forEach(el=>{
      const r=el.getBoundingClientRect();
      const cs=getComputedStyle(el);
      const f=parseColor(cs.backgroundColor);
      if(r.width>0)parts.push('<circle cx="'+round((r.left+r.right)/2-ox)+'" cy="'+round((r.top+r.bottom)/2-oy)+'" r="'+round(r.width/2)+'" fill="'+(f.color==="none"?"#1d1d1f":f.color)+'"/>');
    });
    canvas.querySelectorAll(".diamond-wrap svg").forEach(svgEl=>{
      const r=svgEl.getBoundingClientRect();
      const poly=svgEl.querySelector("polygon");
      if(poly&&r.width>0){
        const cs=getComputedStyle(poly);
        const f=parseColor(cs.fill);
        const st=parseColor(cs.stroke);
        const sw=num(cs.strokeWidth)||1.4;
        const vb=(svgEl.getAttribute("viewBox")||"0 0 260 76").split(/[\s,]+/).map(Number);
        const sx=r.width/(vb[2]||r.width), sy=r.height/(vb[3]||r.height);
        const pts=(poly.getAttribute("points")||"").trim().split(/\s+/).map(p=>{
          const [px,py]=p.split(",").map(Number);
          return round(r.left-ox+px*sx)+","+round(r.top-oy+py*sy);
        }).join(" ");
        parts.push('<polygon points="'+pts+'" fill="'+(f.color==="none"?"#fff9eb":f.color)+'" stroke="'+(st.color==="none"?"#f5b841":st.color)+'" stroke-width="'+round(sw)+'"/>');
      }
    });

    // 5. Badges & icons
    canvas.querySelectorAll(".badge").forEach(b=>{
      const r=b.getBoundingClientRect();
      if(r.width<=0||r.height<=0)return;
      parts.push(rectAttr(b,r));
      const innerSvg=b.querySelector("svg");
      if(innerSvg){
        emitInlineSvg(innerSvg);
      }else{
        const img=b.querySelector("img");
        if(img&&img.src){
          const ir=img.getBoundingClientRect();
          parts.push('<image href="'+esc(img.src)+'" x="'+round(ir.left-ox)+'" y="'+round(ir.top-oy)+'" width="'+round(ir.width)+'" height="'+round(ir.height)+'"/>');
        }
      }
    });

    // 6. Edges layer (above cards, below labels)
    if(edgeInner){
      const eb=edgesSvg.getBoundingClientRect();
      const ex=round(eb.left-ox), ey=round(eb.top-oy);
      parts.push('<g transform="translate('+ex+','+ey+')">'+edgeInner+'</g>');
    }

    // 7. Legend
    const leg=canvas.querySelector(".legend");
    if(leg){
      const lr=leg.getBoundingClientRect();
      if(lr.width>0&&lr.height>0)parts.push(rectAttr(leg,lr));
      leg.querySelectorAll(".swatch").forEach(sw=>{
        const sr=sw.getBoundingClientRect();
        const cs=getComputedStyle(sw);
        const col=parseColor(cs.borderTopWidth!=="0px"&&cs.borderTopColor?cs.borderTopColor:cs.backgroundColor);
        const dashed=(cs.borderTopStyle||"").includes("dashed")||(sw.className||"").includes("dashed");
        const cy=round((sr.top+sr.bottom)/2-oy);
        parts.push('<line x1="'+round(sr.left-ox)+'" y1="'+cy+'" x2="'+round(sr.right-ox)+'" y2="'+cy+'" stroke="'+(col.color==="none"?"#86868b":col.color)+'" stroke-width="2"'+(dashed?' stroke-dasharray="4,3"':'')+' stroke-linecap="round"/>');
      });
      leg.querySelectorAll(".legend-item").forEach(el=>emitText(el));
    }

    // 8. Header, card text, diamond text, footer
    canvas.querySelectorAll(".title, .subtitle, .card-title, .card-sub, .diamond-text, .terminal, .footer").forEach(el=>{
      if(el.classList.contains("terminal")&&el.children.length>0)return;
      emitText(el);
    });

    // 9. Edge labels
    canvas.querySelectorAll(".edge-label, .edge-label-box").forEach(el=>{
      const r=el.getBoundingClientRect();
      if(r.width<=0||r.height<=0)return;
      parts.push(rectAttr(el,r,null,true));
      emitText(el,(r.left+r.right)/2-ox,"middle");
    });

    const svg='<?xml version="1.0" encoding="UTF-8"?>\n'
      +'<svg xmlns="http://www.w3.org/2000/svg" width="'+W+'" height="'+H+'" viewBox="0 0 '+W+' '+H+'">\n'
      +(defs.length?'<defs>'+defs.join("")+'</defs>\n':'')
      +parts.join("\n")+'\n</svg>\n';
    const holder=document.createElement("script");
    holder.id="zhitu-exported-svg";
    holder.type="application/json";
    holder.textContent=JSON.stringify({svg:svg,width:W,height:H});
    document.body.appendChild(holder);
  }
  if(document.readyState==="complete")setTimeout(emitSvg,120);
  else window.addEventListener("load",()=>setTimeout(emitSvg,120));
})();
</script>
"""


def export_svg(
    browser: str,
    html_path: pathlib.Path,
    out_svg: pathlib.Path,
    w: int,
    h: int,
    profile_dir: pathlib.Path | None = None,
) -> None:
    out_svg.parent.mkdir(parents=True, exist_ok=True)
    raw_html = html_path.read_text(encoding="utf-8")
    svg_html_text = raw_html.replace("</body>", f"{_SVG_EXPORTER_JS}\n</body>", 1) if "</body>" in raw_html else raw_html + _SVG_EXPORTER_JS
    svg_tmp = html_path.with_name(html_path.stem + "-svg.html")
    svg_tmp.write_text(svg_html_text, encoding="utf-8")
    cmd = [
        browser,
        "--headless=new",
        "--disable-gpu",
        *sandbox_flags(),
        "--hide-scrollbars",
        f"--window-size={w},{max(h, 1600)}",
        "--virtual-time-budget=3000",
        "--dump-dom",
    ]
    if profile_dir is not None:
        cmd.append(f"--user-data-dir={profile_dir}")
    cmd.append(svg_tmp.resolve().as_uri())
    try:
        res = run_browser_cmd(cmd, timeout=30, retries=1)
    finally:
        if svg_tmp.exists():
            svg_tmp.unlink()
    if res.returncode != 0:
        raise RuntimeError(f"SVG export dump-dom failed: {res.stderr.strip()}")
    m = re.search(r'<script[^>]*id="zhitu-exported-svg"[^>]*>(.*?)</script>', res.stdout, re.S)
    if not m:
        raise RuntimeError("SVG export failed: serializer did not emit #zhitu-exported-svg")
    payload = json.loads(m.group(1))
    svg_text = payload["svg"]
    out_svg.write_text(svg_text, encoding="utf-8")
    print(f"OK [svg {payload.get('width', w)}x{payload.get('height', h)}] -> {out_svg} ({out_svg.stat().st_size} bytes)")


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
            if args.svg:
                export_svg(browser, audit_html, args.out.with_suffix(".svg"), w, h, profile_dir=td_path / "prof-single-svg")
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
            if args.svg:
                tasks.append(("svg", tmp_html, out_dir / f"{base}-{mode}.svg", td_path / f"prof-svg-{idx}"))

        def run_one(t: tuple[str, pathlib.Path, pathlib.Path, pathlib.Path]) -> None:
            kind, src_h, dst_p, prof = t
            if kind == "png":
                screenshot_html(browser, src_h, dst_p, w, h, args.scale, profile_dir=prof)
            elif kind == "svg":
                export_svg(browser, src_h, dst_p, w, h, profile_dir=prof)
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
    ap.add_argument("--svg", action="store_true", help="Also export pure vector SVG (on-demand, default off)")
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
