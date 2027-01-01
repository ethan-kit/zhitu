简体中文 | [English](./README.en.md)

# zhitu (`/zhitu`)

[![CI](https://github.com/ethan-kit/zhitu/actions/workflows/test.yml/badge.svg)](https://github.com/ethan-kit/zhitu/actions/workflows/test.yml)
[![Release](https://img.shields.io/github/v/release/ethan-kit/zhitu)](https://github.com/ethan-kit/zhitu/releases)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](./LICENSE)

> **面向 AI Agent 的出版级技术制图 Skill**  
> 内置 **Apple HIG（默认）** 与 **Google Material 3** 双设计系统、碰撞感知自动正交 SVG 路由器，以及 **Chrome 像素级实时几何双门禁**——默认强制零交叉（支持 `--allow-crossings` 显式放行）、防箭头错向、并发一键导出 2x 浅/深色高清 PNG。

---

![架构图示例](./docs/showcase/apple/01-agent-rag-arch-light.png)

## 不装 Agent，先试一下

```bash
cd skills/zhitu
python3 scripts/build.py --spec examples/architecture.json -o /tmp/arch.html
python3 scripts/render.py /tmp/arch.html --out-dir diagram-previews --name arch
```

Windows 请把 `/tmp/arch.html` 换成任意本地路径。

---

## 一键安装（直接复制发给你的 AI）

将下面这段话直接复制发送给任意支持 Skill 的 AI Agent（WorkBuddy、Codex、Cursor、Antigravity、豆包等），AI 会自动完成安装：

```text
请帮我安装 https://github.com/ethan-kit/zhitu 中的 zhitu Skill（核心目录为 skills/zhitu/，推荐指定 tag v1.2.0，也可安装 main 最新版），
安装到当前环境的全局 skills 目录，并检查本机是否已安装 Python 3 与 Chrome / Edge 浏览器
（zhitu 直接使用本机浏览器无头导出 2x 高清 PNG，无需安装额外软件或 pip/npm 包）。
安装完成后运行 python3 scripts/icons.py --list 验证可用，并告诉我如何通过 /zhitu 调用。
```

**安装与调用示意**（界面示意，实际安装提示词请直接复制上方代码块）：

<table>
  <tr>
    <th width="50%" align="center">Step 1 · 复制发送给 AI 自动安装</th>
    <th width="50%" align="center">Step 2 · 安装完成后输入 <code>/zhitu</code> 调用</th>
  </tr>
  <tr>
    <td width="50%" align="center"><img src="./docs/showcase/install-step1.png" alt="Step 1 · 复制安装提示词发给 AI" width="100%"></td>
    <td width="50%" align="center"><img src="./docs/showcase/install-step2.png" alt="Step 2 · 输入 /zhitu 调用" width="100%"></td>
  </tr>
</table>

> **联网与缓存说明**：日常出图与 28 个内置语义图标完全离线可用；仅当节点需要拉取品牌图标（`icons.py --brand` / `--brands`）时，首次会从开源图标源（`lobe-icons` / `simple-icons` / `Iconify` / `svgl.app`）联网拉取并自动缓存至本 Skill 目录下的 `icons/`；断网时请改用 `python3 scripts/icons.py <语义图标名>` 的 28 个内置离线图标。  
> **本地小模型提速建议**：若使用本地推理模型（如 35B 级别），建议将思考强度设为 `Medium`，可避免过度推演坐标导致的长耗时。

### 快速上手

安装完成后，在任意对话中输入 `/zhitu` 即可调用：

- `/zhitu 画一个微服务网关与 RAG 检索平台总体架构图`（默认 Apple 风格，输出浅/深 2x PNG）
- `/zhitu 用 google 风格画一个 PR 自动化评审与阻断流程图`
- `/zhitu 画一个订单发布生命周期状态机（含异常回滚回环）`
- `/zhitu 用 apple 和 google 双风格各画一张 6 周研发排期甘特图`

> 更多进阶实战模板可直接参考根目录的 [`测试提示词.md`](./测试提示词.md)（含考题一架构拓扑与 6 周甘特、考题二 3 菱形流程图与 7 状态机，以及考题三 PayPulse 跨境支付架构与 8 周跨周甘特）。

---

## 效果展示（全 4 大图型 · Apple HIG vs Google Material 3）

以下 12 张 2x 高清图由根目录 [`测试提示词.md`](./测试提示词.md) 中的**考题一与考题二**一键生成，零手工修图（不同模型生成的排版细节可能略有差异）：

### 1. 系统架构拓扑图（考题一）

> **生成环境**：Agent **豆包** · 基于 **`v1.2.0`**（`build.py` 流程，静态 `audit.py` 0 error / 0 warning）

| Apple HIG（浅色） | Google Material 3（浅色） |
| :---: | :---: |
| ![Apple Light Arch](./docs/showcase/apple/01-agent-rag-arch-light.png) | ![Google Light Arch](./docs/showcase/google/01-agent-rag-arch-light.png) |

<details>
<summary>展开查看深色版（Apple Dark / Google Dark）</summary>

| Apple HIG（深色） | Google Material 3（深色） |
| :---: | :---: |
| ![Apple Dark Arch](./docs/showcase/apple/01-agent-rag-arch-dark.png) | ![Google Dark Arch](./docs/showcase/google/01-agent-rag-arch-dark.png) |

</details>

### 2. 项目排期甘特图（考题一 · 动态周数 & 工期比例条）

> **生成环境**：Agent **豆包** · 基于 **`v1.2.0`**（`build.py` 流程，静态 `audit.py` 0 error / 0 warning）

| Apple HIG（浅色） | Google Material 3（浅色） |
| :---: | :---: |
| ![Apple Light Gantt](./docs/showcase/apple/02-ai-platform-gantt-light.png) | ![Google Light Gantt](./docs/showcase/google/02-ai-platform-gantt-light.png) |

<details>
<summary>展开查看深色版（Apple Dark / Google Dark）</summary>

| Apple HIG（深色） | Google Material 3（深色） |
| :---: | :---: |
| ![Apple Dark Gantt](./docs/showcase/apple/02-ai-platform-gantt-dark.png) | ![Google Dark Gantt](./docs/showcase/google/02-ai-platform-gantt-dark.png) |

</details>

### 3. 3 菱形流程图（考题二 · Google Material 3）

> **生成环境**：Agent **豆包** · 基于 **`v1.2.0`**（`build.py` 流程，静态 `audit.py` 0 error / 0 warning）

![Google Light PR Flow](./docs/showcase/google/03-pr-review-flow-light.png)

<details>
<summary>展开查看深色版（Google Dark）</summary>

![Google Dark PR Flow](./docs/showcase/google/03-pr-review-flow-dark.png)

</details>

### 4. 7 状态生命周期状态机（考题二 · Apple HIG · 底部回环）

> **生成环境**：Agent **豆包** · 基于 **`v1.2.0`**（`build.py` 流程，静态 `audit.py` 0 error / 0 warning）

![Apple Light State Machine](./docs/showcase/apple/04-release-state-light.png)

<details>
<summary>展开查看深色版（Apple Dark）</summary>

![Apple Dark State Machine](./docs/showcase/apple/04-release-state-dark.png)

</details>

---

## 核心特性

1. **开箱即用，无额外依赖**：
   - 仅需 **Python 3** 与本机已有的 **Chrome / Edge / Chromium**，无需 `pip install` 或 `npm`，macOS / Windows / Linux 全平台通用。
2. **Apple HIG 与 Google Material 3 双主题设计系统**：
   - **`apple`（默认）**：`#F5F5F7` / 纯黑 `#000000`、纯净中性灰阶层叠容器与甘特阶段行、同心大圆角（`26 / 18 / 14 / 9`）、Squircle 徽章、`12px` 顺滑折线、胶囊边标签与甘特条。
   - **`google`**：`#F8F9FA` / Material 炭灰 `#131314` + 顶部 4 色细条、**Tonal 浅色语义分区**衬托纯白/深炭灰 `8px` 利落卡片、圆形徽章、`4px` 锐利折线、方正小圆角网格甘特条。
   - 支持 **`render.py --both`**：读同一份 HTML 并发导出 `apple/` + `google/` 共 4 张 2x PNG（`--jobs` 为**全局** Chrome 并发上限，默认 `min(3, CPU 核数)`，超时自动重试 1 次）。
3. **声明式排版 + 碰撞感知正交 SVG 路由器**：
   - 节点由浏览器原生 CSS Grid / Flexbox 排版，支持任意周数动态甘特图（CSS 变量 `--gantt-cols`，默认 6 列）、在 **`.gantt-cell`** 上写 `grid-column: span K` 跨周，以及按工期比例缩放的 `--w` / `--offset` 任务条；
   - 同口多线自动按 `1/(n+1)` 均匀散开进出端口 + 横竖双向错道；`bottom-loop` / `top-loop` / `right-loop` / `left-loop` 具备真实卡片碰撞逃逸与共线折返剪枝能力（被四面包围的中间卡片也能自动绕出不穿卡）；标签自动候选槽位避让节点、边框与其他连线。
4. **双层像素级强制质检门禁（`audit.py` + `render.py`）**：
   - 静态门禁（15 项 ERROR + 3 项 WARN，含 `E-GANTT-COL-MISMATCH` 跨周列数校验、`E-SELF-LOOP`、`W-LEGEND-MISMATCH`）+ 浏览器真实 DOM 运行时像素门禁（19 项检查，含随机 Nonce 防止纯静态手写伪造 `E-MISSING-RUNTIME-AUDIT`、`E-EDGE-NOT-RENDERED`、`E-ARROW-DIRECTION`、防御兜底 `E-ARROW-DETACHED`、`E-NON-ORTHOGONAL-EDGE`、`E-EDGE-THROUGH-CARD`、`E-GANTT-COL-MISMATCH`、`E-TEXT-OVERFLOW` 及连线交叉 `W-EDGE-CROSS`），报错附带精确像素坐标与修复指引，不过关直接拒绝出图。
5. **开源品牌图标 + 离线语义图标系统（`icons.py`）**：
   - 内置 **60+ 常见技术品牌（67 个名称/别名）**，支持 `--brands a,b,c` 批量并发拉取（输出 JSON 映射）与 `--search <query>` 在线检索（`svgl.app` + `Iconify`），首次拉取自动缓存至本 Skill 目录下的 `icons/`；
   - 深色模式下彩色图标自动垫柔亮底板防吃色，单色标自动 `currentColor` 亮暗反色；
   - 内置 **28 个 MIT 几何语义图标**离线可用。
6. **灵活交付格式**：默认输出通用 2x 浅/深色 PNG，按需支持 `--pdf`（精确画布尺寸 1 页矢量 PDF）与 `--html`（交互式缩放与亮暗切换预览页）。

---

## 目录结构

```text
zhitu/
├── LICENSE                      # MIT License
├── README.md                    # 中文主文档
├── README.en.md                 # English README
├── CHANGELOG.md
├── 测试提示词.md                 # 进阶提示词示例（架构图 / 甘特图 / 流程图 / 状态机）
├── .github/workflows/test.yml   # GitHub Actions CI（Chrome 全量回归测试）
├── docs/showcase/               # 全 4 大图型 12 张效果图与安装示意
├── tests/test_zhitu.py          # 静态 / 运行时 / 箭头 / 逃逸路由 / 甘特 / PDF 全量回归测试
└── skills/zhitu/
    ├── SKILL.md                 # 核心规范、双门禁工作流与设计纪律
    ├── assets/
    │   └── template.html        # Apple/Google 4 套 CSS 设计系统 + 页面骨架（脚本见 assets/js/）
    ├── references/
    │   └── examples.md          # 路由参数速查 + 拓扑图 / 流程图 / 状态机 / 动态甘特图范本
    └── scripts/
        ├── icons.py             # 本地自动缓存 + 60+ 品牌图标源 + --brands 并发 + 28 个 MIT 语义图标
        ├── spec.py              # 结构化 JSON → 节点与连线
        ├── build.py             # 拼装 body.html + edges.json 与模板
        ├── audit.py             # 静态规范质检门禁（15 ERROR + 3 WARN）
        └── render.py            # Chrome/Edge 运行时像素门禁（19 项）+ 并发 --both / --pdf / --html
```

---

## 开源协议与商标声明

本项目所有代码、样式模板与 28 个内置几何语义图标均采用 **MIT License**（`Copyright (c) 2026 Ethan`）。  
运行时按需拉取的第三方品牌图标来自 `lobehub/lobe-icons`（MIT）、`simple-icons`（CC0）、`svgl.app` 与 `Iconify`，本仓库不打包、不分发任何第三方品牌 `.svg` 文件；各品牌商标权归其各自所有者所有，仅用于技术架构图中的组件标识。
