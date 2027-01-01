#!/usr/bin/env python3
"""
zhitu icon utility (icons.py) — MIT License.

Priority order for --brand <name>:
  1. Local cache: skills/zhitu/icons/<name>.svg (auto-cached on first fetch; gitignored)
  2. Curated CDN sources (lobe-icons MIT / Iconify logos & devicon / simple-icons CC0)
     - Validates <svg header (rejects HTML / Cloudflare challenge pages)
     - Monochrome marks inline with fill="currentColor" (auto-adapt Light & Dark!)
     - Brand-colored marks keep official colors and embed as Base64 <img>
  3. Automatic online discovery fallback (svgl.app + Iconify Search API) for unlisted brands
  4. Offline fallback for internal/abstract modules:
     28 built-in MIT geometric SVG icons (zero network, currentColor).

Also supports --search <query> to browse official brand logos online via svgl.app & Iconify.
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
import subprocess
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

LOCAL_ICONS_DIR = pathlib.Path(__file__).resolve().parent.parent / "icons"

SEMANTIC_ICONS: dict[str, str] = {
    "ai": '<path d="M12 3l2.2 6.2L20.5 11.5l-6.3 2.3L12 20l-2.2-6.2L3.5 11.5l6.3-2.3Z"/>',
    "api": '<path d="M8 7l-4 5 4 5M16 7l4 5-4 5M13.5 5l-3 14"/>',
    "audio": '<path d="M4 10v4M8 6v12M12 3v18M16 7v10M20 10v4"/>',
    "audit": '<path d="M9 5H7a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V7a2 2 0 0 0-2-2h-2"/><rect x="9" y="3" width="6" height="4" rx="1"/><path d="M9 14l2 2 4-4"/>',
    "bell": '<path d="M6 16h12l-1.5-2.5V10a4.5 4.5 0 0 0-9 0v3.5L6 16Z"/><path d="M10 19a2 2 0 0 0 4 0"/>',
    "broadcast": '<circle cx="12" cy="12" r="2"/><path d="M8.5 8.5a5 5 0 0 0 0 7M15.5 8.5a5 5 0 0 1 0 7M5.5 5.5a9 9 0 0 0 0 13M18.5 5.5a9 9 0 0 1 0 13"/>',
    "chart": '<path d="M4 19h16M7 15v-4M12 15V7M17 15v-6"/>',
    "client": '<rect x="3" y="4" width="18" height="12" rx="2"/><path d="M2 20h20M8 16l-1 4M16 16l1 4"/>',
    "clock": '<circle cx="12" cy="12" r="8"/><path d="M12 7v5l3 2"/>',
    "cloud": '<path d="M6.5 18h11a4 4 0 0 0 .8-7.9A5.5 5.5 0 0 0 7.7 8.4 3.8 3.8 0 0 0 6.5 18Z"/>',
    "code": '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M8 10l-2 2 2 2M16 10l2 2-2 2M13 9l-2 6"/>',
    "db": '<ellipse cx="12" cy="6" rx="7" ry="3"/><path d="M5 6v12c0 1.7 3.1 3 7 3s7-1.3 7-3V6"/><path d="M5 12c0 1.7 3.1 3 7 3s7-1.3 7-3"/>',
    "doc": '<path d="M6 3h8l4 4v14H6V3Z"/><path d="M14 3v4h4M9 12h6M9 16h6"/>',
    "gateway": '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M7 9h10M7 12h6M7 15h8"/>',
    "globe": '<circle cx="12" cy="12" r="8"/><path d="M4 12h16M12 4a12 12 0 0 1 0 16M12 4a12 12 0 0 0 0 16"/>',
    "lock": '<rect x="5" y="11" width="14" height="9" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/>',
    "mic": '<rect x="9" y="3" width="6" height="10" rx="3"/><path d="M5 10a7 7 0 0 0 14 0M12 17v4M8 21h8"/>',
    "model": '<rect x="6" y="6" width="12" height="12" rx="2"/><path d="M9 2v4M15 2v4M9 18v4M15 18v4M2 9h4M2 15h4M18 9h4M18 15h4"/>',
    "policy": '<path d="M12 3l7 3v5c0 4.5-3 8.2-7 10-4-1.8-7-5.5-7-10V6l7-3Z"/><path d="M12 8v4M12 15.5h.01"/>',
    "queue": '<rect x="3" y="4" width="18" height="4" rx="1"/><rect x="3" y="10" width="18" height="4" rx="1"/><rect x="3" y="16" width="18" height="4" rx="1"/>',
    "rocket": '<path d="M12 3c4 2 6 6 6 10l-3 3H9l-3-3c0-4 2-8 6-10Z"/><circle cx="12" cy="10" r="1.5"/><path d="M9 16l-2 4M15 16l2 4"/>',
    "search": '<circle cx="11" cy="11" r="6"/><path d="M20 20l-4.2-4.2"/>',
    "shield": '<path d="M12 3l7 3v5c0 4.5-3 8.2-7 10-4-1.8-7-5.5-7-10V6l7-3Z"/><path d="M9 12l2 2 4-4"/>',
    "storage": '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 13h18M7 16h2M11 16h2"/>',
    "terminal": '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M7 9l3 3-3 3M12 15h5"/>',
    "user": '<circle cx="12" cy="8" r="4"/><path d="M4 20c0-3.8 3.6-6 8-6s8 2.2 8 6"/>',
    "vector": '<circle cx="6" cy="6" r="2.2"/><circle cx="18" cy="6" r="2.2"/><circle cx="12" cy="18" r="2.2"/><path d="M8 7l8 0M7 8l4 8M17 8l-4 8"/>',
    "workflow": '<rect x="3" y="4" width="6" height="6" rx="1.5"/><rect x="15" y="4" width="6" height="6" rx="1.5"/><rect x="9" y="14" width="6" height="6" rx="1.5"/><path d="M9 7h6M12 7v7"/>',
}

LOBE_CDN = "https://unpkg.com/@lobehub/icons-static-svg@1.107.0/icons/"
SIMPLE_CDN = "https://cdn.jsdelivr.net/npm/simple-icons@13/icons/"
ICONIFY_CDN = "https://api.iconify.design/"

# brand -> (source, slug, tint_hex | "currentColor" | None_for_multicolor)
BRAND_MAP: dict[str, tuple[str, str, str | None]] = {
    # AI & LLM
    "openai": ("lobe", "openai", "currentColor"),
    "claude": ("lobe", "claude-color", None),
    "anthropic": ("lobe", "anthropic", "currentColor"),
    "gemini": ("lobe", "gemini-color", None),
    "qwen": ("lobe", "qwen-color", None),
    "deepseek": ("lobe", "deepseek-color", None),
    "doubao": ("lobe", "doubao-color", None),
    "ollama": ("lobe", "ollama", "currentColor"),
    "langchain": ("lobe", "langchain-color", None),
    "huggingface": ("lobe", "huggingface-color", None),
    "pytorch": ("iconify", "logos/pytorch-icon", None),
    # VCS & DevOps
    "github": ("simple", "github", "currentColor"),
    "gitlab": ("simple", "gitlab", "#FC6D26"),
    "git": ("simple", "git", "#F05032"),
    "nginx": ("simple", "nginx", "#009639"),
    "kubernetes": ("simple", "kubernetes", "#326CE5"),
    "k8s": ("simple", "kubernetes", "#326CE5"),
    "docker": ("simple", "docker", "#2496ED"),
    "terraform": ("simple", "terraform", "#844FBA"),
    "argo": ("simple", "argo", "#EF7B4D"),
    "jenkins": ("simple", "jenkins", "#D24939"),
    "prometheus": ("simple", "prometheus", "#E6522C"),
    "grafana": ("simple", "grafana", "#F46800"),
    "sentry": ("simple", "sentry", "#362D59"),
    "vercel": ("simple", "vercel", "currentColor"),
    # Data & Messaging
    "kafka": ("simple", "apachekafka", "#E67E00"),
    "redis": ("simple", "redis", "#DC382D"),
    "postgresql": ("simple", "postgresql", "#4169E1"),
    "postgres": ("simple", "postgresql", "#4169E1"),
    "mysql": ("simple", "mysql", "#4479A1"),
    "sqlite": ("simple", "sqlite", "#00758F"),
    "mongodb": ("simple", "mongodb", "#47A248"),
    "milvus": ("simple", "milvus", "#00A1EA"),
    "qdrant": ("simple", "qdrant", "#DC244C"),
    "elasticsearch": ("simple", "elasticsearch", "#005571"),
    "clickhouse": ("simple", "clickhouse", "#FFCC01"),
    "minio": ("simple", "minio", "#C72E49"),
    "supabase": ("simple", "supabase", "#3ECF8E"),
    # Cloud Providers
    "aws": ("iconify", "logos/aws", None),
    "gcp": ("iconify", "logos/google-cloud", None),
    "googlecloud": ("iconify", "logos/google-cloud", None),
    "azure": ("iconify", "logos/microsoft-azure", None),
    "aliyun": ("simple", "alibabacloud", "#FF6A00"),
    "alibabacloud": ("simple", "alibabacloud", "#FF6A00"),
    "huawei": ("simple", "huawei", "#CF0A2C"),
    "cloudflare": ("simple", "cloudflare", "#F38020"),
    # Collaboration & SaaS (community icon packs: Iconify / IconPark / Remix Icon)
    "slack": ("iconify", "logos/slack-icon", None),
    "feishu": ("iconify", "icon-park/new-lark", None),
    "lark": ("iconify", "icon-park/new-lark", None),
    "dingtalk": ("iconify", "ri/dingding-fill", "#0089FF"),
    "wechat": ("simple", "wechat", "#07C160"),
    "notion": ("simple", "notion", "currentColor"),
    "figma": ("iconify", "logos/figma", None),
    "stripe": ("simple", "stripe", "#635BFF"),
    # Languages & Frameworks
    "python": ("iconify", "logos/python", None),
    "go": ("simple", "go", "#00ADD8"),
    "rust": ("simple", "rust", "currentColor"),
    "nodejs": ("simple", "nodedotjs", "#339933"),
    "typescript": ("simple", "typescript", "#3178C6"),
    "react": ("simple", "react", "#61DAFB"),
    "vue": ("simple", "vuedotjs", "#4FC08D"),
    "nextjs": ("simple", "nextdotjs", "currentColor"),
    "fastapi": ("simple", "fastapi", "#009688"),
    "springboot": ("simple", "springboot", "#6DB33F"),
    "flutter": ("iconify", "logos/flutter", None),
    "swift": ("simple", "swift", "#F05138"),
    "apple": ("simple", "apple", "currentColor"),
}


def is_valid_svg(raw: bytes) -> bool:
    head = raw.decode("utf-8", errors="ignore").lstrip().lower()
    if "<html" in head or "<!doctype" in head or "just a moment" in head:
        return False
    return head.startswith("<svg") or head.startswith("<?xml")


SVG_NS = "http://www.w3.org/2000/svg"
ET.register_namespace("", SVG_NS)
ET.register_namespace("xlink", "http://www.w3.org/1999/xlink")
# Allow-list: anything not named here (script, foreignObject, animation, a, ...) is dropped.
SAFE_TAGS = {
    "svg", "g", "path", "rect", "circle", "ellipse", "line", "polyline", "polygon", "defs",
    "linearGradient", "radialGradient", "stop", "clipPath", "mask", "pattern", "symbol",
    "use", "title", "desc", "style", "text", "tspan",
}


def _is_external(value: str) -> bool:
    v = value.lower()
    if "@import" in v or "javascript:" in v or "\\" in v:
        return True
    return any(not u.strip(" '\"").startswith("#") for u in re.findall(r"url\(([^)]*)\)", v))


def sanitize_svg(text: str) -> str:
    """Return a safe copy of an untrusted SVG; raise ValueError if it cannot be parsed."""
    if "<!entity" in text.lower():
        raise ValueError("SVG with entity declarations is not allowed")
    try:
        root = ET.fromstring(text.strip().encode("utf-8"))
    except ET.ParseError as exc:
        raise ValueError(f"Malformed SVG: {exc}") from exc

    def local(name: str) -> str:
        return name.rsplit("}", 1)[-1]

    if local(root.tag) != "svg":
        raise ValueError("Root element is not <svg>")

    def clean(el) -> None:
        for name, value in list(el.attrib.items()):
            key = local(name).lower()
            if key.startswith("on") or _is_external(value) or (key == "href" and not value.startswith("#")):
                del el.attrib[name]
        for child in list(el):
            tag = child.tag if isinstance(child.tag, str) else ""
            ns_ok = tag.startswith("{" + SVG_NS + "}") or not tag.startswith("{")
            if not ns_ok or local(tag) not in SAFE_TAGS or (local(tag) == "style" and _is_external(child.text or "")):
                el.remove(child)
            else:
                clean(child)

    clean(root)
    return ET.tostring(root, encoding="unicode")


def inline_semantic_svg(name: str) -> str:
    body = SEMANTIC_ICONS[name]
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" '
        f'fill="none" stroke="currentColor" stroke-width="2" '
        f'stroke-linecap="round" stroke-linejoin="round">{body}</svg>'
    )


def find_local_svg(brand: str) -> pathlib.Path | None:
    if not LOCAL_ICONS_DIR.is_dir():
        return None
    q = re.sub(r"[^a-z0-9]", "", brand.lower())
    if not q:
        return None
    for p in sorted(LOCAL_ICONS_DIR.glob("*.svg")):
        stem = re.sub(r"[^a-z0-9]", "", p.stem.lower())
        if stem == q:
            return p
    return None


def http_get(url: str, timeout: int = 12) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "zhitu-icons/1.0"})
    try:
        return urllib.request.urlopen(req, timeout=timeout).read()
    except Exception:
        res = subprocess.run(
            ["curl", "-sL", "--max-time", str(timeout), "-A", "zhitu-icons/1.0", url],
            capture_output=True,
        )
        if res.returncode != 0 or not res.stdout:
            raise RuntimeError(f"Failed to fetch {url}")
        return res.stdout


def fetch_svg(url: str) -> bytes:
    raw = http_get(url, timeout=12)
    if not is_valid_svg(raw):
        raise ValueError(f"Invalid SVG payload from {url}")
    return raw


def search_online(query: str, limit: int = 10) -> list[dict[str, str]]:
    """Search official brand SVGs online via svgl.app and Iconify API."""
    if os.environ.get("ZHITU_OFFLINE") == "1":
        raise RuntimeError("ZHITU_OFFLINE=1: online icon search is disabled.")
    results: list[dict[str, str]] = []
    seen: set[str] = set()
    q = urllib.parse.quote(query.strip())

    # 1. svgl.app (curated official tech brand SVGs)
    try:
        raw = http_get(f"https://api.svgl.app?search={q}", timeout=8)
        items = json.loads(raw.decode("utf-8", errors="ignore"))
        if isinstance(items, list):
            for it in items[:limit]:
                title = str(it.get("title", "")).strip()
                route = it.get("route", "")
                if isinstance(route, dict):
                    route = route.get("light") or route.get("dark") or ""
                if route and route not in seen:
                    seen.add(route)
                    results.append({"source": "svgl", "name": title, "url": str(route)})
    except Exception:
        pass

    # 2. Iconify (logos, devicon, simple-icons, lucide)
    try:
        url = (
            f"https://api.iconify.design/search?query={q}"
            f"&prefixes=logos,devicon,simple-icons,icon-park,ri,lucide&limit={limit}"
        )
        raw = http_get(url, timeout=8)
        data = json.loads(raw.decode("utf-8", errors="ignore"))
        for icon_id in data.get("icons", [])[:limit]:
            if ":" not in icon_id:
                continue
            prefix, name = icon_id.split(":", 1)
            svg_url = f"{ICONIFY_CDN}{prefix}/{name}.svg"
            if svg_url not in seen:
                seen.add(svg_url)
                results.append({"source": f"iconify:{prefix}", "name": icon_id, "url": svg_url})
    except Exception:
        pass

    return results[:limit]


def format_svg_html(key: str, txt: str, tint: str | None) -> tuple[str, str]:
    """Sanitize an untrusted SVG and return (html_snippet, svg_text)."""
    if tint and not re.fullmatch(r"currentColor|#[0-9a-fA-F]{3,8}|[a-zA-Z]+", tint):
        raise ValueError(f"Invalid color {tint!r}")
    txt = sanitize_svg(txt)
    if tint:
        if re.search(r'(?<![-\w])fill="(?!none)', txt):
            txt = re.sub(r'(?<![-\w])fill="(?!none)[^"]*"', f'fill="{tint}"', txt)
        else:
            txt = txt.replace("<svg", f'<svg fill="{tint}"', 1)
    if 'fill="currentColor"' in txt:
        # Inline so CSS colour applies; drop fixed size on the ROOT tag only.
        txt = re.sub(r"<svg\b[^>]*>", lambda m: re.sub(r'\s(?:width|height)="[^"]*"', "", m.group(0)), txt, count=1)
        return txt, txt
    b64 = base64.b64encode(txt.encode("utf-8")).decode("ascii")
    return f'<img alt="{html_mod.escape(key)}" src="data:image/svg+xml;base64,{b64}"/>', txt


def cache_path(key: str) -> pathlib.Path | None:
    """Cache of UNTINTED sources. The .raw suffix ignores older, possibly tinted caches."""
    safe = re.sub(r"[^a-z0-9_-]", "", key.lower())
    return LOCAL_ICONS_DIR / f"{safe}.raw.svg" if safe else None


def save_local_cache(key: str, svg_text: str, tint: str | None) -> None:
    path = cache_path(key)
    if not path:
        return
    try:
        root = ET.fromstring(sanitize_svg(svg_text))
        if tint:
            root.set("data-zhitu-tint", tint)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(ET.tostring(root, encoding="unicode"), encoding="utf-8")
    except (OSError, ValueError):
        pass


def fetch_brand_html(brand: str, color_override: str | None = None, use_cache: bool = True) -> str:
    key = brand.strip().lower()
    # 1. Local cache
    path = cache_path(key)
    if use_cache and path and path.is_file():
        txt = path.read_text(encoding="utf-8")
        m = re.search(r'data-zhitu-tint="([^"]*)"', txt)
        txt = re.sub(r' data-zhitu-tint="[^"]*"', "", txt)
        return format_svg_html(key, txt, color_override or (m.group(1) if m else None))[0]

    if os.environ.get("ZHITU_OFFLINE") == "1":
        raise RuntimeError(f"ZHITU_OFFLINE=1 and no cached icon for {brand!r}. Use a built-in semantic icon.")

    # 2. Curated BRAND_MAP, then simple-icons slug, then online search
    raw: bytes | None = None
    tint: str | None = None  # source default, never the user's override
    if key in BRAND_MAP:
        src, slug, tint = BRAND_MAP[key]
        base = LOBE_CDN if src == "lobe" else ICONIFY_CDN if src == "iconify" else SIMPLE_CDN
        raw = fetch_svg(f"{base}{slug}.svg")
    else:
        try:
            raw = fetch_svg(f"{SIMPLE_CDN}{key}.svg")
            tint = "currentColor"
        except Exception:
            for h in search_online(key, limit=5):
                try:
                    raw = fetch_svg(h["url"])
                    tint = "currentColor" if h["source"] == "iconify:simple-icons" else None
                    break
                except Exception:
                    continue

    if raw is None:
        raise RuntimeError(f"Could not find official SVG logo for brand {brand!r}. Try --search {brand!r} or use a built-in semantic icon.")

    txt = raw.decode("utf-8", errors="ignore")
    html, _ = format_svg_html(key, txt, color_override or tint)
    if use_cache:
        save_local_cache(key, txt, tint)
    return html


def main() -> int:
    ap = argparse.ArgumentParser(description="zhitu MIT semantic & brand icon helper")
    ap.add_argument("name", nargs="?", help="Built-in semantic icon name")
    ap.add_argument("--brand", help="Resolve single brand icon (local cache -> curated CDN -> online search)")
    ap.add_argument("--brands", help="Comma-separated brand names to fetch concurrently (returns JSON map)")
    ap.add_argument("--search", help="Search official brand SVGs online (svgl.app + Iconify)")
    ap.add_argument("--color", help="Optional hex color override for monochrome SVG")
    ap.add_argument("--no-cache", action="store_true", help="Do not read or write local icons/ cache")
    ap.add_argument("--list", action="store_true", help="List built-in semantic icons and curated brands")
    ap.add_argument("--json", action="store_true", help="JSON output")
    args = ap.parse_args()

    if args.list:
        if args.json:
            print(json.dumps({"semantic": sorted(SEMANTIC_ICONS), "brands": sorted(BRAND_MAP)}, indent=2))
        else:
            print(f"Semantic ({len(SEMANTIC_ICONS)}, MIT offline):", ", ".join(sorted(SEMANTIC_ICONS)))
            print(f"Brands ({len(BRAND_MAP)}, cached/CDN + auto-search):", ", ".join(sorted(BRAND_MAP)))
        return 0

    if args.search:
        hits = search_online(args.search)
        if args.json:
            print(json.dumps(hits, indent=2, ensure_ascii=False))
        elif not hits:
            print(f"No online SVG logos found for {args.search!r}.")
        else:
            for h in hits:
                print(f"  [{h['source']}] {h['name']} -> {h['url']}")
        return 0

    if args.brands:
        names = [b.strip() for b in args.brands.split(",") if b.strip()]
        if not names:
            sys.exit("Error: --brands requires at least one brand name.")
        results: dict[str, str] = {}
        try:
            with ThreadPoolExecutor(max_workers=min(4, len(names))) as ex:
                futs = {n: ex.submit(fetch_brand_html, n, args.color, not args.no_cache) for n in names}
                for n, fut in futs.items():
                    results[n] = fut.result()
        except Exception as exc:
            sys.exit(f"Error: {exc}")
        print(json.dumps(results, ensure_ascii=False, indent=2))
        return 0

    if args.brand:
        try:
            print(fetch_brand_html(args.brand, color_override=args.color, use_cache=not args.no_cache))
        except Exception as exc:
            sys.exit(f"Error: {exc}")
        return 0

    if not args.name or args.name not in SEMANTIC_ICONS:
        sys.exit(f"Unknown semantic icon {args.name!r}. Use --list to see available icons.")
    print(inline_semantic_svg(args.name))
    return 0


if __name__ == "__main__":
    sys.exit(main())
