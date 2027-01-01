#!/usr/bin/env python3
"""
zhitu v1.1.1 automated regression test suite (offline, zero third-party deps).

Covers:
  - Static audit: malformed #zhitu-edges, E-SELF-LOOP, W-LEGEND-MISMATCH
  - Icons CLI: --list, clean non-zero exit on unknown brand
  - Runtime anti-forge: plain HTML & forged empty audit tags -> E-MISSING-RUNTIME-AUDIT
  - Arrow hard gates: E-ARROW-DIRECTION, E-EDGE-NOT-RENDERED, offset clamping, same-side routing
  - Full positive regressions (0 error, 0 warning):
      * Exam 1A: 4-layer Architecture Topology (--both + --pdf exact MediaBox + --html)
      * Exam 1B: 6-week Gantt with .ms-cell .ms-diamond (--both)
      * Exam 2A: 3-Diamond PR Flowchart (google)
      * Exam 2B: 7-State Lifecycle State Machine with bottom-loop (apple)
  - Gracefully skips browser tests if Chrome/Edge is not installed.
"""
from __future__ import annotations

import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import time

REPO = pathlib.Path(__file__).resolve().parent.parent
SKILL = REPO / "skills/zhitu"
sys.path.insert(0, str(SKILL / "scripts"))
from build import load_template  # noqa: E402

TPL = load_template()
AUDIT = str(SKILL / "scripts/audit.py")
ICONS = str(SKILL / "scripts/icons.py")
RENDER = str(SKILL / "scripts/render.py")


def run(cmd: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")


def sem_icon(name: str) -> str:
    res = run([sys.executable, ICONS, name])
    assert res.returncode == 0, f"icons.py {name} failed: {res.stderr}"
    return res.stdout.strip()


def fill(body: str, edges: list[dict], title: str, style: str = "apple", width: int = 1440, height: int = 760) -> str:
    return (
        TPL.replace("__STYLE__", style)
        .replace("__MODE__", "light")
        .replace("__TITLE__", title)
        .replace("__WIDTH__", str(width))
        .replace("__HEIGHT__", str(height))
        .replace("__BODY__", body)
        .replace("__EDGES_JSON__", json.dumps(edges, ensure_ascii=False))
    )


def has_browser() -> bool:
    sys.path.insert(0, str(SKILL / "scripts"))
    import render as render_mod  # type: ignore

    try:
        render_mod.find_browser()
        return True
    except FileNotFoundError:
        return False


def test_static_and_icons(td: pathlib.Path) -> None:
    # 1. Malformed #zhitu-edges -> E-BAD-EDGES-JSON, no traceback
    for name, payload in [("obj.html", '{"bad": 1}'), ("arr.html", "[123, null]")]:
        f = td / name
        f.write_text(f'<html data-style="apple"><body><script id="zhitu-edges" type="application/json">{payload}</script></body></html>', encoding="utf-8")
        r = run([sys.executable, AUDIT, str(f)])
        assert r.returncode == 1 and "E-BAD-EDGES-JSON" in r.stdout and "Traceback" not in r.stderr, r.stdout + r.stderr

    # 2. Self-loop + phantom legend swatch
    f = td / "self_legend.html"
    f.write_text(
        '<html data-style="apple"><body>'
        '<div class="legend"><div class="legend-item"><span class="swatch error dashed"></span>告警</div></div>'
        '<div class="card" id="a">A</div>'
        '<script id="zhitu-edges" type="application/json">[{"from":"a","to":"a","type":"default"}]</script>'
        '<div class="footer">x</div></body></html>',
        encoding="utf-8",
    )
    r = run([sys.executable, AUDIT, str(f)])
    assert r.returncode == 1 and "E-SELF-LOOP" in r.stdout and "W-LEGEND-MISMATCH" in r.stdout, r.stdout

    # 3. E-GANTT-COL-MISMATCH static check (bad span sum fails; valid span 2 passes)
    f_gb = td / "bad_gantt.html"
    f_gb.write_text(
        '<html data-style="apple"><body><div class="gantt-grid" style="--gantt-cols: 4;">'
        '<div class="gantt-row"><div class="gantt-task">T1</div>'
        '<div class="gantt-cell" style="grid-column: span 2;"><div class="gantt-bar blue">2w</div></div>'
        '<div class="gantt-cell"></div><div class="gantt-cell"></div><div class="gantt-cell"></div>'
        '</div></div><div class="footer">x</div></body></html>',
        encoding="utf-8",
    )
    r_gb = run([sys.executable, AUDIT, str(f_gb)])
    assert r_gb.returncode == 1 and "E-GANTT-COL-MISMATCH" in r_gb.stdout, r_gb.stdout

    f_go = td / "ok_gantt.html"
    f_go.write_text(
        '<html data-style="apple"><body><div class="gantt-grid" style="--gantt-cols: 4;">'
        '<div class="gantt-row"><div class="gantt-task">T1</div>'
        '<div class="gantt-cell" style="grid-column: span 2;"><div class="gantt-bar blue">2w</div></div>'
        '<div class="gantt-cell"></div><div class="gantt-cell"></div>'
        '</div></div><div class="footer">x</div></body></html>',
        encoding="utf-8",
    )
    r_go = run([sys.executable, AUDIT, str(f_go)])
    assert r_go.returncode == 0, r_go.stdout

    # 3b. Default 6-column Gantt mismatch (no --gantt-cols specified, 7 cells -> E-GANTT-COL-MISMATCH)
    f_g6 = td / "bad_gantt_default6.html"
    f_g6.write_text(
        '<html data-style="apple"><body><div class="gantt-grid">'
        '<div class="gantt-row"><div class="gantt-task">T1</div>'
        + '<div class="gantt-cell"></div>' * 7
        + '</div></div><div class="footer">x</div></body></html>',
        encoding="utf-8",
    )
    r_g6 = run([sys.executable, AUDIT, str(f_g6)])
    assert r_g6.returncode == 1 and "E-GANTT-COL-MISMATCH" in r_g6.stdout, r_g6.stdout

    # 4. icons.py --list & clean error on unknown brand / --brands
    r = run([sys.executable, ICONS, "--list", "--json"])
    assert r.returncode == 0
    data = json.loads(r.stdout)
    assert len(data["semantic"]) == 28 and len(data["brands"]) >= 65
    r2 = run([sys.executable, ICONS, "--brand", "zzz_unknown_brand_999", "--no-cache"])
    assert r2.returncode != 0 and "Traceback" not in r2.stderr and "Error:" in r2.stderr, r2.stderr
    r3 = run([sys.executable, ICONS, "--brands", "zzz_unknown_brand_999", "--no-cache"])
    assert r3.returncode != 0 and "Traceback" not in r3.stderr and "Error:" in r3.stderr, r3.stderr
    print("[PASS] Static audit (malformed JSON, E-SELF-LOOP, W-LEGEND-MISMATCH, E-GANTT-COL-MISMATCH) & icons CLI")


def test_runtime_gates_and_exams(td: pathlib.Path) -> None:
    if not has_browser():
        if os.environ.get("ZHITU_REQUIRE_BROWSER") == "1":
            raise AssertionError("ZHITU_REQUIRE_BROWSER=1 is set, but no Chrome/Edge browser was found!")
        print("[SKIP] No Chrome/Edge browser found; skipping runtime browser tests.")
        return

    ic = {k: sem_icon(k) for k in ("client", "code", "broadcast", "gateway", "shield", "doc", "workflow", "search", "model", "db", "queue", "storage", "clock", "rocket")}

    # 4. Plain HTML & forged empty audit tags -> E-MISSING-RUNTIME-AUDIT
    plain = td / "plain.html"
    plain.write_text("<!DOCTYPE html><html><body><h1>Plain</h1></body></html>", encoding="utf-8")
    r = run([sys.executable, RENDER, str(plain), "--out-dir", str(td / "o_plain"), "--name", "p"])
    assert r.returncode == 1 and "E-MISSING-RUNTIME-AUDIT" in r.stdout, r.stdout

    forged = td / "forged.html"
    forged.write_text(
        '<!DOCTYPE html><html data-style="apple"><body>'
        '<script id="zhitu-runtime-meta" type="application/json">{"width":800,"height":400}</script>'
        '<script id="zhitu-runtime-audit" type="application/json">[]</script>'
        '</body></html>',
        encoding="utf-8",
    )
    r = run([sys.executable, RENDER, str(forged), "--out-dir", str(td / "o_forged"), "--name", "f"])
    assert r.returncode == 1 and "E-MISSING-RUNTIME-AUDIT" in r.stdout, r.stdout
    # Forged2: full hand-forged data-zhitu-audited="1" + matching declaredEdges -> blocked by random nonce!
    forged2 = td / "forged2.html"
    forged2.write_text(
        '<!DOCTYPE html><html data-style="apple" data-zhitu-audited="1"><body>'
        '<script id="zhitu-edges" type="application/json">[{"from":"a","to":"b"}]</script>'
        '<script id="zhitu-runtime-meta" type="application/json">'
        '{"width":800,"height":400,"nodeCount":2,"declaredEdges":1,"renderedEdges":1,"nonce":"fake"}'
        '</script>'
        '<script id="zhitu-runtime-audit" type="application/json">[]</script>'
        '</body></html>',
        encoding="utf-8",
    )
    r = run([sys.executable, RENDER, str(forged2), "--out-dir", str(td / "o_forged2"), "--name", "f2"])
    assert r.returncode == 1 and "E-MISSING-RUNTIME-AUDIT" in r.stdout, r.stdout
    print("[PASS] Anti-forge & fake-PASS blocked including full forged2.html (random nonce)")

    # 5. Arrow direction gate: sliding UP along entry:'left' border via points -> E-ARROW-DIRECTION
    b_arr = """
    <div class="header"><div><div class="title">箭头方向测试</div><div class="subtitle">验证末段法线进边</div></div></div>
    <div style="display:grid; grid-template-columns: 1fr 1fr; gap: 60px 160px;">
      <div class="card" id="a"><div class="card-body"><div class="card-title">起点</div><div class="card-sub">A</div></div></div>
      <div class="card" id="b"><div class="card-body"><div class="card-title">终点</div><div class="card-sub">B</div></div></div>
    </div>
    <div class="footer"><span>测试</span><span>箭头</span></div>
    """
    # End point on b's left edge (x~570), previous point straight below it -> vertical UP slide into left border!
    e_bad_dir = [{"from": "a", "to": "b", "exit": "right", "entry": "left", "points": [[570, 260]]}]
    f_dir = td / "bad_dir.html"
    f_dir.write_text(fill(b_arr, e_bad_dir, "bad_dir", "apple", 1000, 380), encoding="utf-8")
    r = run([sys.executable, RENDER, str(f_dir), "--out-dir", str(td / "o_dir"), "--name", "d"])
    assert r.returncode == 1 and "E-ARROW-DIRECTION" in r.stdout, r.stdout

    # 6. Missing edge target -> E-EDGE-NOT-RENDERED
    f_miss = td / "miss_edge.html"
    f_miss.write_text(fill(b_arr, [{"from": "a", "to": "nonexistent"}], "miss", "apple", 1000, 380), encoding="utf-8")
    r = run([sys.executable, RENDER, str(f_miss), "--out-dir", str(td / "o_miss"), "--name", "m"])
    assert r.returncode == 1 and "E-EDGE-NOT-RENDERED" in r.stdout, r.stdout

    # 7. Same-side left->left + out-of-range entryOffset clamp -> PASS (0 errors!)
    b_same = """
    <div class="header"><div><div class="title">同侧路由与越界偏移</div><div class="subtitle">验证合法同侧左进左出与偏移夹紧</div></div></div>
    <div style="display:flex; flex-direction:column; gap: 48px; width: 320px; margin-left: 80px;">
      <div class="card" id="s1"><div class="card-body"><div class="card-title">服务 1</div><div class="card-sub">上</div></div></div>
      <div class="card" id="s2"><div class="card-body"><div class="card-title">服务 2</div><div class="card-sub">下</div></div></div>
    </div>
    <div class="footer"><span>测试</span><span>同侧</span></div>
    """
    e_same = [{"from": "s1", "to": "s2", "exit": "left", "entry": "left", "entryOffset": 2.5}]
    f_same = td / "same_side.html"
    f_same.write_text(fill(b_same, e_same, "same", "apple", 640, 420), encoding="utf-8")
    r = run([sys.executable, RENDER, str(f_same), "--out-dir", str(td / "o_same"), "--name", "s"])
    assert r.returncode == 0, r.stdout + r.stderr
    print("[PASS] Arrow gates (E-ARROW-DIRECTION, E-EDGE-NOT-RENDERED), offset clamp & same-side routing")

    # 7b. Collision-escape routing adversarial suite: surrounded center card b2 -> c1 (bottom-loop) & b2 -> c3 (right-loop)
    b_esc = """
    <div class="header"><div><div class="title">包围卡片逃逸路由测试</div><div class="subtitle">验证四面被围中间卡片 bottom-loop 与 right-loop 自动绕行</div></div></div>
    <div style="display:grid; grid-template-columns: repeat(3, 1fr); gap: 56px 64px;">
      <div class="card" id="a1"><div class="card-body"><div class="card-title">A1</div><div class="card-sub">左上</div></div></div>
      <div class="card" id="a2"><div class="card-body"><div class="card-title">A2</div><div class="card-sub">正上</div></div></div>
      <div class="card" id="a3"><div class="card-body"><div class="card-title">A3</div><div class="card-sub">右上</div></div></div>
      <div class="card" id="b1"><div class="card-body"><div class="card-title">B1</div><div class="card-sub">正左</div></div></div>
      <div class="card" id="b2"><div class="card-body"><div class="card-title">B2 中心</div><div class="card-sub">四面被围</div></div></div>
      <div class="card" id="b3"><div class="card-body"><div class="card-title">B3</div><div class="card-sub">正右</div></div></div>
      <div class="card" id="c1"><div class="card-body"><div class="card-title">C1</div><div class="card-sub">左下</div></div></div>
      <div class="card" id="c2"><div class="card-body"><div class="card-title">C2</div><div class="card-sub">正下</div></div></div>
      <div class="card" id="c3"><div class="card-body"><div class="card-title">C3</div><div class="card-sub">右下</div></div></div>
    </div>
    <div class="footer"><span>逃逸路由</span><span>对抗测试</span></div>
    """
    e_esc = [
        {"from": "b2", "to": "c1", "type": "error", "dashed": True, "exit": "bottom", "entry": "left", "route": "bottom-loop"},
        {"from": "b2", "to": "c3", "type": "accent", "exit": "right", "entry": "right", "route": "right-loop"},
    ]
    f_esc = td / "escape.html"
    f_esc.write_text(fill(b_esc, e_esc, "escape", "apple", 1200, 560), encoding="utf-8")
    r_esc = run([sys.executable, RENDER, str(f_esc), "--strict", "--out-dir", str(td / "o_esc"), "--name", "esc"])
    assert r_esc.returncode == 0, r_esc.stdout + r_esc.stderr

    # 7c. top-loop (with back-side entry:'bottom') + left-loop on surrounded center card
    e_esc2 = [
        {"from": "b2", "to": "a1", "type": "accent", "exit": "top", "entry": "bottom", "route": "top-loop"},
        {"from": "b2", "to": "c1", "type": "default", "exit": "left", "entry": "left", "route": "left-loop"},
    ]
    f_esc2 = td / "escape2.html"
    f_esc2.write_text(fill(b_esc, e_esc2, "escape2", "apple", 1200, 560), encoding="utf-8")
    r_esc2 = run([sys.executable, RENDER, str(f_esc2), "--strict", "--out-dir", str(td / "o_esc2"), "--name", "esc2"])
    assert r_esc2.returncode == 0, r_esc2.stdout + r_esc2.stderr

    # 7d. 3 concurrent bottom-loops in tight 28px vertical gap (tests edge-lane compression + collision-verified escapeY)
    b_tight = b_esc.replace("gap: 56px 64px;", "gap: 28px 64px;")
    e_tight = [
        {"from": "b2", "to": "c1", "type": "error", "dashed": True, "exit": "bottom", "entry": "left", "route": "bottom-loop"},
        {"from": "b3", "to": "c1", "type": "default", "exit": "bottom", "entry": "left", "route": "bottom-loop"},
        {"from": "a3", "to": "b1", "type": "accent", "exit": "right", "entry": "left", "route": "bottom-loop"},
    ]
    f_tight = td / "escape_tight.html"
    f_tight.write_text(fill(b_tight, e_tight, "tight", "apple", 1200, 520), encoding="utf-8")
    r_tight = run([sys.executable, RENDER, str(f_tight), "--allow-crossings", "--out-dir", str(td / "o_tight"), "--name", "tight"])
    assert r_tight.returncode == 0, r_tight.stdout + r_tight.stderr
    print("[PASS] Surrounded-card collision-escape routing (all 4 loops + back-side entry + 3x tight gap)")

    # 8. Exam 1A: 4-Layer Architecture Topology + --both + --pdf (verify landscape MediaBox!) + --html
    topo_body = f"""
    <div class="header">
      <div><div class="title">AI Agent &amp; RAG 平台总体架构</div><div class="subtitle">多端接入 · 统一网关 · RAG 混合检索 · 多模型推理闭环</div></div>
      <div class="legend">
        <div class="legend-item"><span class="swatch accent"></span>主链路</div>
        <div class="legend-item"><span class="swatch"></span>落库 / 协作</div>
        <div class="legend-item"><span class="swatch error dashed"></span>拦截告警</div>
      </div>
    </div>
    <div class="arch-layout">
      <div class="group tonal-neutral" id="grp_in">
        <div class="group-hdr"><div class="group-title">接入层</div><div class="group-meta">多端入口</div></div>
        <div class="card-stack" style="height:calc(100% - 36px); justify-content:space-around;">
          <div class="card" id="c_web"><div class="badge blue">{ic['client']}</div><div class="card-body"><div class="card-title">Web 工作台</div><div class="card-sub">对话与知识库管理</div></div></div>
          <div class="card" id="c_ide"><div class="badge neutral">{ic['code']}</div><div class="card-body"><div class="card-title">IDE / CLI 插件</div><div class="card-sub">开发者工作流集成</div></div></div>
          <div class="card" id="c_bot"><div class="badge red">{ic['broadcast']}</div><div class="card-body"><div class="card-title">飞书 / Slack 机器人</div><div class="card-sub">群聊问答与推送</div></div></div>
        </div>
      </div>
      <div class="col-stack">
        <div class="group tonal-blue" id="grp_gw">
          <div class="group-hdr"><div class="group-title">网关与安全层</div></div>
          <div class="grid-2">
            <div class="card" id="c_nginx"><div class="badge green">{ic['gateway']}</div><div class="card-body"><div class="card-title">Nginx 入口网关</div><div class="card-sub">TLS 卸载 · 负载均衡</div></div></div>
            <div class="card" id="c_apigw"><div class="badge blue">{ic['shield']}</div><div class="card-body"><div class="card-title">API 网关</div><div class="card-sub">鉴权 · 限流 · 审计</div></div></div>
          </div>
        </div>
        <div class="group tonal-purple" id="grp_ai">
          <div class="group-hdr"><div class="group-title">AI 编排与引擎层</div></div>
          <div class="grid-4">
            <div class="card" id="c_doc"><div class="badge blue">{ic['doc']}</div><div class="card-body"><div class="card-title">文档解析与切片</div><div class="card-sub">多格式解析</div></div></div>
            <div class="card" id="c_agent"><div class="badge purple">{ic['workflow']}</div><div class="card-body"><div class="card-title">Agent 编排引擎</div><div class="card-sub">意图路由 · 工具</div></div></div>
            <div class="card" id="c_rag"><div class="badge cyan">{ic['search']}</div><div class="card-body"><div class="card-title">RAG 检索服务</div><div class="card-sub">混合召回 · 精排</div></div></div>
            <div class="card" id="c_llm"><div class="badge amber">{ic['model']}</div><div class="card-body"><div class="card-title">模型网关</div><div class="card-sub">多模型智能路由</div></div></div>
          </div>
        </div>
        <div class="group tonal-green" id="grp_data">
          <div class="group-hdr"><div class="group-title">数据与中间件层</div></div>
          <div class="grid-4">
            <div class="card" id="c_milvus"><div class="badge cyan">{ic['db']}</div><div class="card-body"><div class="card-title">Milvus 向量库</div><div class="card-sub">向量语义检索</div></div></div>
            <div class="card" id="c_kafka"><div class="badge amber">{ic['queue']}</div><div class="card-body"><div class="card-title">Kafka 事件总线</div><div class="card-sub">异步消息解耦</div></div></div>
            <div class="card" id="c_redis"><div class="badge red">{ic['storage']}</div><div class="card-body"><div class="card-title">Redis 缓存</div><div class="card-sub">会话与热点缓存</div></div></div>
            <div class="card" id="c_pg"><div class="badge blue">{ic['db']}</div><div class="card-body"><div class="card-title">PostgreSQL</div><div class="card-sub">元数据与审计</div></div></div>
          </div>
        </div>
      </div>
    </div>
    <div class="footer"><span>AI Agent &amp; RAG 平台总体架构</span><span>架构视图</span></div>
    """
    topo_edges = [
        {"from": "c_web", "to": "c_nginx", "type": "accent"},
        {"from": "c_ide", "to": "c_nginx", "type": "accent"},
        {"from": "c_bot", "to": "c_nginx", "type": "accent"},
        {"from": "c_nginx", "to": "c_apigw", "type": "accent", "label": "转发"},
        {"from": "c_apigw", "to": "c_agent", "type": "accent", "label": "请求路由", "exit": "bottom", "entry": "top"},
        {"from": "c_agent", "to": "c_rag", "type": "accent", "label": "检索"},
        {"from": "c_rag", "to": "c_llm", "type": "accent", "label": "推理"},
        {"from": "c_doc", "to": "c_milvus", "type": "default", "label": "向量入库", "exit": "bottom", "entry": "top"},
        {"from": "c_agent", "to": "c_kafka", "type": "default", "label": "异步事件", "exit": "bottom", "entry": "top"},
        {"from": "c_rag", "to": "c_redis", "type": "default", "label": "结果缓存", "exit": "bottom", "entry": "top"},
        {"from": "c_llm", "to": "c_pg", "type": "default", "label": "审计落库", "exit": "bottom", "entry": "top"},
        {"from": "c_apigw", "to": "c_bot", "type": "error", "dashed": True, "label": "敏感词 / 越权拦截告警", "exit": "right", "entry": "left", "route": "bottom-loop"},
    ]
    f_topo = td / "exam1_topo.html"
    f_topo.write_text(fill(topo_body, topo_edges, "AI Agent & RAG"), encoding="utf-8")
    r_a = run([sys.executable, AUDIT, "--strict", str(f_topo)])
    assert r_a.returncode == 0, r_a.stdout
    t0 = time.monotonic()
    r_r = run([sys.executable, RENDER, str(f_topo), "--both", "--pdf", "--html", "--strict", "--out-dir", str(td / "o_topo"), "--name", "topo"])
    dt_both = time.monotonic() - t0
    assert r_r.returncode == 0, r_r.stdout + r_r.stderr
    # Exact PDF page size & page count verification
    sz_m = re.search(r"auto-size=(\d+)x(\d+)", r_r.stdout)
    assert sz_m, f"Missing auto-size in output: {r_r.stdout}"
    exp_w_pt = int(sz_m.group(1)) * 0.75
    exp_h_pt = int(sz_m.group(2)) * 0.75
    pdf_bytes = (td / "o_topo/apple/topo-light.pdf").read_bytes()
    mb = re.search(rb"/MediaBox\s*\[\s*0\s+0\s+([\d.]+)\s+([\d.]+)\s*\]", pdf_bytes)
    assert mb, "Missing /MediaBox in PDF"
    got_w, got_h = float(mb.group(1)), float(mb.group(2))
    assert abs(got_w - exp_w_pt) <= 1.5 and abs(got_h - exp_h_pt) <= 1.5, f"PDF MediaBox {got_w}x{got_h} != expected {exp_w_pt}x{exp_h_pt}"
    pages = re.findall(rb"/Type\s*/Page\b(?!s)", pdf_bytes)
    assert len(pages) == 1, f"Expected 1 PDF page, got {len(pages)}"
    print(f"[PASS] Exam 1A Topology (--both --pdf --html in {dt_both:.1f}s, PDF={got_w}x{got_h}pt, pages=1)")

    # 9. Exam 1B: 6-week Gantt with .ms-cell .ms-diamond
    gantt_body = """
    <div class="header"><div><div class="title">AI 平台 6 周研发排期计划</div><div class="subtitle">基础架构 → RAG 与 Agent 闭环 → 压测与正式发布</div></div></div>
    <div class="gantt"><div class="gantt-grid" style="--gantt-cols: 6; --gantt-task-w: 260px;">
      <div class="gantt-head">阶段 / 任务</div>
      <div class="gantt-head">W1<small>第 1 周</small></div><div class="gantt-head">W2<small>第 2 周</small></div>
      <div class="gantt-head">W3<small>第 3 周</small></div><div class="gantt-head">W4<small>第 4 周</small></div>
      <div class="gantt-head">W5<small>第 5 周</small></div><div class="gantt-head">W6<small>第 6 周</small></div>
      <div class="gantt-phase blue"><span>阶段 1 · 基础底座</span><span>W1–W2 · 合计 10d</span></div>
      <div class="gantt-row even"><div class="gantt-task"><span class="dot blue"></span>网关鉴权底座</div><div class="gantt-cell"><div class="gantt-bar blue">5d · 鉴权限流</div></div><div class="gantt-cell"></div><div class="gantt-cell"></div><div class="gantt-cell"></div><div class="gantt-cell"></div><div class="gantt-cell"></div></div>
      <div class="gantt-row odd"><div class="gantt-task"><span class="dot amber"></span>关键里程碑</div><div class="gantt-cell"></div><div class="gantt-cell"><div class="ms-cell"><span class="ms-diamond"></span><span class="ms-label">M1 底座</span><span class="ms-sub">W2 末</span></div></div><div class="gantt-cell"></div><div class="gantt-cell"><div class="ms-cell"><span class="ms-diamond"></span><span class="ms-label">M2 内测</span><span class="ms-sub">W4 末</span></div></div><div class="gantt-cell"></div><div class="gantt-cell"><div class="ms-cell"><span class="ms-diamond"></span><span class="ms-label">M3 发布</span><span class="ms-sub">W6 末</span></div></div></div>
    </div></div>
    <div class="footer"><span>AI 平台 6 周研发排期计划</span><span>甘特排期</span></div>
    """
    f_gantt = td / "exam1_gantt.html"
    f_gantt.write_text(fill(gantt_body, [], "Gantt", "apple", 1440, 420), encoding="utf-8")
    assert run([sys.executable, AUDIT, "--strict", str(f_gantt)]).returncode == 0
    r_g = run([sys.executable, RENDER, str(f_gantt), "--both", "--strict", "--out-dir", str(td / "o_gantt"), "--name", "gantt"])
    assert r_g.returncode == 0, r_g.stdout + r_g.stderr
    print("[PASS] Exam 1B 6-Week Gantt (.ms-cell .ms-diamond, --both)")

    # 10. Exam 2A: 3-Diamond Flowchart (google)
    flow_body = f"""
    <div class="header">
      <div><div class="title">PR 评审与阻断流程</div><div class="subtitle">静态扫描 · AI 代码审查 · 人工复核</div></div>
      <div class="legend">
        <div class="legend-item"><span class="swatch accent"></span>通过主链</div>
        <div class="legend-item"><span class="swatch dashed"></span>退回修改</div>
        <div class="legend-item"><span class="swatch error"></span>高危阻断</div>
      </div>
    </div>
    <div style="display:grid; grid-template-columns: 220px 250px 220px 250px; gap: 64px 56px; align-items:center; justify-content:center;">
      <div class="card" id="f_pr"><div class="badge blue">{ic['code']}</div><div class="card-body"><div class="card-title">收到 PR 事件</div><div class="card-sub">触发评审流水线</div></div></div>
      <div class="diamond-wrap" id="d1"><svg class="diamond-svg" viewBox="0 0 260 76" preserveAspectRatio="none"><polygon points="130,2 258,38 130,74 2,38" fill="var(--decision-bg)" stroke="var(--decision-border)" stroke-width="1.4"/></svg><div class="diamond-text">SAST 扫描通过？</div></div>
      <div class="card" id="f_ai"><div class="badge purple">{ic['model']}</div><div class="card-body"><div class="card-title">AI 代码审查</div><div class="card-sub">评分与缺陷识别</div></div></div>
      <div class="diamond-wrap" id="d2"><svg class="diamond-svg" viewBox="0 0 260 76" preserveAspectRatio="none"><polygon points="130,2 258,38 130,74 2,38" fill="var(--decision-bg)" stroke="var(--decision-border)" stroke-width="1.4"/></svg><div class="diamond-text">评分 ≥ 80 无 P0？</div></div>
      <div></div>
      <div class="card highlight-red" id="f_blk"><div class="badge red">{ic['shield']}</div><div class="card-body"><div class="card-title">阻断合并</div><div class="card-sub">高危漏洞拦截</div></div></div>
      <div class="card" id="f_rev"><div class="badge blue">{ic['client']}</div><div class="card-body"><div class="card-title">人工复核</div><div class="card-sub">Reviewer 审批</div></div></div>
      <div class="diamond-wrap" id="d3"><svg class="diamond-svg" viewBox="0 0 260 76" preserveAspectRatio="none"><polygon points="130,2 258,38 130,74 2,38" fill="var(--decision-bg)" stroke="var(--decision-border)" stroke-width="1.4"/></svg><div class="diamond-text">≥ 1 Approve？</div></div>
      <div></div><div></div>
      <div class="card" id="f_draft"><div class="badge neutral">{ic['doc']}</div><div class="card-body"><div class="card-title">保持 Draft</div><div class="card-sub">等待补充修改</div></div></div>
      <div class="card highlight-green" id="f_ci"><div class="badge green">{ic['rocket']}</div><div class="card-body"><div class="card-title">自动合并预发</div><div class="card-sub">触发 CI 发布</div></div></div>
    </div>
    <div class="footer"><span>CodeGate PR 评审流程</span><span>流程图</span></div>
    """
    flow_edges = [
        {"from": "f_pr", "to": "d1", "type": "accent"},
        {"from": "d1", "to": "f_blk", "type": "error", "label": "否", "exit": "bottom", "entry": "top"},
        {"from": "d1", "to": "f_ai", "type": "accent", "label": "是"},
        {"from": "f_ai", "to": "d2", "type": "accent"},
        {"from": "d2", "to": "f_pr", "type": "default", "dashed": True, "label": "否 · 重新 Push", "exit": "top", "entry": "top", "route": "top-loop"},
        {"from": "d2", "to": "f_rev", "type": "accent", "label": "是", "exit": "bottom", "entry": "top"},
        {"from": "f_rev", "to": "d3", "type": "accent"},
        {"from": "d3", "to": "f_draft", "type": "default", "dashed": True, "label": "否", "exit": "right", "entry": "bottom", "route": "bottom-loop"},
        {"from": "d3", "to": "f_ci", "type": "accent", "label": "是", "exit": "bottom", "entry": "top"},
    ]
    f_flow = td / "exam2_flow.html"
    f_flow.write_text(fill(flow_body, flow_edges, "PR Flow", "google", 1360, 620), encoding="utf-8")
    r_fa = run([sys.executable, AUDIT, "--strict", str(f_flow)])
    assert r_fa.returncode == 0, r_fa.stdout
    r_fr = run([sys.executable, RENDER, str(f_flow), "--strict", "--out-dir", str(td / "o_flow"), "--name", "flow"])
    assert r_fr.returncode == 0, r_fr.stdout + r_fr.stderr
    print("[PASS] Exam 2A 3-Diamond Flowchart (google, 0 error, 0 warning)")

    # 11. Exam 2B: 7-State Lifecycle State Machine with bottom-loop (apple)
    sm_body = f"""
    <div class="header">
      <div><div class="title">发布单生命周期状态机</div><div class="subtitle">7 状态流转 · 异常熔断 · 回滚重提</div></div>
      <div class="legend">
        <div class="legend-item"><span class="swatch accent"></span>正常推进</div>
        <div class="legend-item"><span class="swatch"></span>取消 / 失败 / 重提</div>
        <div class="legend-item"><span class="swatch error"></span>回滚触发</div>
      </div>
    </div>
    <div style="display:grid; grid-template-columns: 28px repeat(4, 1fr); gap: 68px 72px; align-items:center;">
      <div class="start-dot" id="s0"></div>
      <div class="card" id="s_pend"><div class="badge amber">{ic['clock']}</div><div class="card-body"><div class="card-title">待审批 Pending</div><div class="card-sub">等待确认</div></div></div>
      <div class="card" id="s_bld"><div class="badge blue">{ic['model']}</div><div class="card-body"><div class="card-title">构建中 Building</div><div class="card-sub">编译与单测</div></div></div>
      <div class="card" id="s_can"><div class="badge purple">{ic['broadcast']}</div><div class="card-body"><div class="card-title">灰度发布 Canary</div><div class="card-sub">10% 流量验证</div></div></div>
      <div class="card" id="s_rel"><div class="badge green">{ic['rocket']}</div><div class="card-body"><div class="card-title">全量发布 Released</div><div class="card-sub">全量生效</div></div><div class="pills"><span class="pill green">终态</span></div></div>
      <div></div>
      <div class="card" id="s_cnc"><div class="badge neutral">{ic['doc']}</div><div class="card-body"><div class="card-title">已取消 Cancelled</div><div class="card-sub">审批拒绝</div></div><div class="pills"><span class="pill">终态</span></div></div>
      <div class="card" id="s_fai"><div class="badge red">{ic['shield']}</div><div class="card-body"><div class="card-title">失败 Failed</div><div class="card-sub">构建不通过</div></div><div class="pills"><span class="pill red">终态</span></div></div>
      <div></div>
      <div class="card" id="s_rb"><div class="badge red">{ic['queue']}</div><div class="card-body"><div class="card-title">已回滚 RolledBack</div><div class="card-sub">回切上一版本</div></div><div class="pills"><span class="pill red">终态</span></div></div>
    </div>
    <div class="footer"><span>发布单生命周期状态机</span><span>状态机</span></div>
    """
    sm_edges = [
        {"from": "s0", "to": "s_pend", "type": "accent"},
        {"from": "s_pend", "to": "s_bld", "type": "accent", "label": "审批通过"},
        {"from": "s_pend", "to": "s_cnc", "type": "default", "label": "审批拒绝", "exit": "bottom", "entry": "top"},
        {"from": "s_bld", "to": "s_can", "type": "accent", "label": "构建成功"},
        {"from": "s_bld", "to": "s_fai", "type": "default", "label": "构建失败", "exit": "bottom", "entry": "top"},
        {"from": "s_can", "to": "s_rel", "type": "accent", "label": "指标正常"},
        {"from": "s_can", "to": "s_rb", "type": "error", "label": "错误率 > 1%", "exit": "bottom", "entry": "left"},
        {"from": "s_rel", "to": "s_rb", "type": "error", "dashed": True, "label": "线上 P0", "exit": "bottom", "entry": "top"},
        {"from": "s_rb", "to": "s_pend", "type": "default", "dashed": True, "label": "修复后重新发起", "exit": "bottom", "entry": "left", "route": "bottom-loop", "lane": 42},
    ]
    f_sm = td / "exam2_sm.html"
    f_sm.write_text(fill(sm_body, sm_edges, "State Machine", "apple", 1360, 480), encoding="utf-8")
    r_sa = run([sys.executable, AUDIT, "--strict", str(f_sm)])
    assert r_sa.returncode == 0, r_sa.stdout
    r_sr = run([sys.executable, RENDER, str(f_sm), "--strict", "--out-dir", str(td / "o_sm"), "--name", "sm"])
    assert r_sr.returncode == 0, r_sr.stdout + r_sr.stderr
    print("[PASS] Exam 2B 7-State Lifecycle State Machine (apple, 0 error, 0 warning)")


def main() -> int:
    with tempfile.TemporaryDirectory() as td:
        td_path = pathlib.Path(td)
        test_static_and_icons(td_path)
        test_runtime_gates_and_exams(td_path)
    print("\nALL ZHITU V1.1.1 REGRESSION TESTS PASSED!" if has_browser() else "\nSTATIC TESTS PASSED; RUNTIME BROWSER TESTS SKIPPED.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
