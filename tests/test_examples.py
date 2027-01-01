#!/usr/bin/env python3
"""Examples and hard cases: build from spec, static audit, and (if available) browser render."""
import json, os, pathlib, subprocess, sys, tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills/zhitu"
sys.path.insert(0, str(SKILL / "scripts"))
import render


def long_arch():
    layers = [{"title": f"第 {i} 层", "nodes": [
        {"id": f"n{i}_{j}", "title": f"超长中英文混排服务名称 Very Long Service Name {i}-{j}", "sub": "说明文字" * 6, "icon": "db"}
        for j in range(4)]} for i in range(6)]
    edges = [{"from": f"n{i}_{j}", "to": f"n{i + 1}_{j}"} for i in range(5) for j in range(4)]
    return {"type": "architecture", "title": "难例：24 个节点与超长标题" * 2, "layers": layers, "edges": edges}


def long_gantt():
    tasks = [{"name": f"任务 {i} 超长名称超长名称超长名称", "start": i, "span": 1, "label": "5d"} for i in range(1, 13)]
    return {"type": "gantt", "title": "难例：12 周", "weeks": 12, "phases": [{"name": "阶段", "tasks": tasks}]}


try:
    render.find_browser()
    browser = True
except FileNotFoundError:
    browser = False
    if os.environ.get("ZHITU_REQUIRE_BROWSER") == "1":
        raise

cases = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted((SKILL / "examples").glob("*.json"))}
cases.update(long_arch=long_arch(), long_gantt=long_gantt())
with tempfile.TemporaryDirectory() as td:
    for name, data in cases.items():
        d = pathlib.Path(td)
        (d / f"{name}.json").write_text(json.dumps(data), encoding="utf-8")
        run = lambda *a: subprocess.run([sys.executable, *map(str, a)], capture_output=True, text=True, encoding="utf-8", errors="replace")
        scripts = SKILL / "scripts"
        for cmd in ([scripts / "build.py", "--spec", d / f"{name}.json", "-o", d / f"{name}.html"],
                    [scripts / "audit.py", d / f"{name}.html"]) + (
                    ([scripts / "render.py", d / f"{name}.html", "--out-dir", d / name, "--json", d / f"{name}.report.json"],) if browser else ()):
            r = run(*cmd)
            assert r.returncode == 0, f"{name}: {r.stdout}{r.stderr}"
        if browser:
            assert json.loads((d / f"{name}.report.json").read_text(encoding="utf-8"))["ok"] is True
        print(f"[PASS] {name}" + ("" if browser else " (static only)"))
