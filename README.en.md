[简体中文](./README.md) | English

> Note: The [Chinese README](./README.md) is authoritative.

# zhitu (`/zhitu`)

[![CI](https://github.com/ethan-kit/zhitu/actions/workflows/test.yml/badge.svg)](https://github.com/ethan-kit/zhitu/actions/workflows/test.yml)
[![Release](https://img.shields.io/github/v/release/ethan-kit/zhitu)](https://github.com/ethan-kit/zhitu/releases)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](./LICENSE)

> **Publication-grade technical diagramming Skill for AI Agents**  
> Dual **Apple HIG (default)** & **Google Material 3** design systems, a collision-aware orthogonal SVG router, and a **two-stage Chrome pixel-level geometry audit gate** — zero third-party packages, concurrent 2x Retina Light & Dark PNG export.

---

## Try it without an agent

```bash
cd skills/zhitu
python3 scripts/build.py --spec examples/architecture.json -o /tmp/arch.html
python3 scripts/render.py /tmp/arch.html --out-dir diagram-previews --name arch
```

---

## One-Click Install (Copy & Send to Your AI Agent)

Paste this prompt into any Skill-capable AI Agent (WorkBuddy, Codex, Cursor, Antigravity, Doubao, etc.):

```text
Please install the zhitu Skill from https://github.com/ethan-kit/zhitu (core directory: skills/zhitu/, recommended tag v1.2.0 or default branch main)
into my global skills directory, and verify that Python 3 and Chrome / Edge are available on this machine
(zhitu exports 2x PNGs directly via headless browser with zero extra apps or pip/npm dependencies).
After installing, run `python3 scripts/icons.py --list` to verify it works and tell me how to invoke it with /zhitu.
```

> **Network & Caching**: Offline rendering and all 28 built-in MIT semantic icons require zero network access. Only `icons.py --brand` / `--brands` fetches open-source brand SVGs on first use (`lobe-icons` / `simple-icons` / `Iconify` / `svgl.app`) and caches them locally under `<skill-dir>/icons/`. When offline, use `python3 scripts/icons.py <semantic-name>`.

### Quick Examples

- `/zhitu Draw a microservices gateway & RAG retrieval platform architecture diagram`
- `/zhitu Draw a PR review and blocking flowchart in google style`
- `/zhitu Draw a release lifecycle state machine with rollback loop`
- `/zhitu Draw a 6-week engineering Gantt chart in both apple and google styles`

---

## Showcase (All 4 Diagram Types · Apple HIG vs Google Material 3)

### 1. System Architecture Topology
> Generated with **Doubao** on **`v1.2.0`** (`build.py` workflow, static `audit.py` 0 error / 0 warning)

| Apple HIG (Light) | Google Material 3 (Light) |
| :---: | :---: |
| ![Apple Light Arch](./docs/showcase/apple/01-agent-rag-arch-light.png) | ![Google Light Arch](./docs/showcase/google/01-agent-rag-arch-light.png) |

<details>
<summary>Show Dark Mode (Apple Dark / Google Dark)</summary>

| Apple HIG (Dark) | Google Material 3 (Dark) |
| :---: | :---: |
| ![Apple Dark Arch](./docs/showcase/apple/01-agent-rag-arch-dark.png) | ![Google Dark Arch](./docs/showcase/google/01-agent-rag-arch-dark.png) |

</details>

### 2. Engineering Gantt Chart (Dynamic Columns & Proportional Bars)
> Generated with **Doubao** on **`v1.2.0`** (`build.py` workflow, static `audit.py` 0 error / 0 warning)

| Apple HIG (Light) | Google Material 3 (Light) |
| :---: | :---: |
| ![Apple Light Gantt](./docs/showcase/apple/02-ai-platform-gantt-light.png) | ![Google Light Gantt](./docs/showcase/google/02-ai-platform-gantt-light.png) |

<details>
<summary>Show Dark Mode (Apple Dark / Google Dark)</summary>

| Apple HIG (Dark) | Google Material 3 (Dark) |
| :---: | :---: |
| ![Apple Dark Gantt](./docs/showcase/apple/02-ai-platform-gantt-dark.png) | ![Google Dark Gantt](./docs/showcase/google/02-ai-platform-gantt-dark.png) |

</details>

### 3. 3-Diamond Flowchart (Google Material 3)
> Generated with **Doubao** on **`v1.2.0`** (`build.py` workflow, static `audit.py` 0 error / 0 warning)

![Google Light PR Flow](./docs/showcase/google/03-pr-review-flow-light.png)

<details>
<summary>Show Dark Mode (Google Dark)</summary>

![Google Dark PR Flow](./docs/showcase/google/03-pr-review-flow-dark.png)

</details>

### 4. 7-State Lifecycle State Machine (Apple HIG)
> Generated with **Doubao** on **`v1.2.0`** (`build.py` workflow, static `audit.py` 0 error / 0 warning)

![Apple Light State Machine](./docs/showcase/apple/04-release-state-light.png)

<details>
<summary>Show Dark Mode (Apple Dark)</summary>

![Apple Dark State Machine](./docs/showcase/apple/04-release-state-dark.png)

</details>

---

## Key Features

- **Zero External Packages**: Requires only Python 3 + local Chrome / Edge / Chromium (macOS, Windows, Linux).
- **Authentic Dual Design Systems**: Apple HIG (neutral grayscale layers, concentric radii, pill labels/bars) and Google Material 3 (4-color top bar, Tonal semantic zones, crisp `8px` cards). Export both at once via `render.py --both`.
- **Collision-Aware Orthogonal SVG Router**: Automatic port fan-out (`1/(n+1)`), parallel corridor staggering, collision-escape bypasses for surrounded interior cards on all 4 loop routes (`bottom-loop` / `top-loop` / `right-loop` / `left-loop`), and candidate-slot label avoidance.
- **Two-Stage Hard Quality Gate**: Static audit (`audit.py`: 15 ERROR + 3 WARN, including `E-GANTT-COL-MISMATCH`) + headless Chrome runtime pixel audit (`render.py`: 19 checks with random-nonce static anti-forge verification, arrow normal direction `E-ARROW-DIRECTION`, defensive `E-ARROW-DETACHED`, zero-crossing enforcement with optional `--allow-crossings`).
- **Concurrent Export & Multi-Format Output**: Globally bounded concurrent Chrome rendering (`--jobs`, isolated `--user-data-dir`, auto-retry on timeout), `icons.py --brands` batch JSON fetch, 2x Light/Dark PNG by default, plus on-demand exact-size single-page vector `--pdf` and interactive `--html` viewer.

---

## License

MIT License (`Copyright (c) 2026 Ethan`). Third-party brand SVGs fetched at runtime belong to their respective trademark owners and are never bundled into this repository.
