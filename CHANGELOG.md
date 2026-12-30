# Changelog

## v1.0.1 (2026-12-30)

- **门禁严密性与鲁棒性修复**：
  - `render.py` 新增 `E-MISSING-RUNTIME-AUDIT`，拒绝未执行 `template.html` 运行时自检的普通 HTML 假 PASS；所有 Chrome 无头调用新增 `30s` 超时保护；门禁报错附带针对性修复指引。
  - `template.html` 新增 `E-NON-ORTHOGONAL-EDGE`（拦截斜线段）、修补 `E-EDGE-THROUGH-CARD`（拦截连线背穿起点/终点卡片）、支持近对齐卡片（≤ 16px / ≤ 10px）自动拉直。
  - `audit.py` 修复 `#zhitu-edges` 为非数组或含非对象元素时的异常崩溃，统一输出 `E-BAD-EDGES-JSON`。
  - `icons.py` 移除不严谨的品牌近似代理映射，未找到品牌时优雅报错退出（不打印 Python 堆栈）。
- **路由器与主题修补**：
  - `right-loop` / `left-loop` / `bottom-loop` / `top-loop` 统一按整图最外沿绕行并支持多线自动错道；
  - `labelPos` 同时兼容数字比例（`0.35`）与对象格式（`{seg, t, dx, dy}`）；
  - 补齐 Google Material 3 浅/深模式的 `--gantt-phase-bg` 变量。
- **文档与防死循环护栏**：
  - `SKILL.md` 新增大小模型通用防死循环纪律（默认 ≤ 4 组 / ≤ 14 卡、相邻层相连、禁手算像素 `points`、最多迭代 3 轮）；
  - `README.md` 新增安装与调用步骤双图、示例生成环境说明、联网/缓存透明声明与 4 行换行安装代码块；修正 `测试提示词.md` 状态数笔误与 `examples.md` 里程碑行范本。

## v1.0.0 (2026-12-30)

首个正式版本发布：

- **双设计系统（Apple HIG / Google Material 3）**：内置浅/深共 4 套设计主题，支持架构拓扑图、流程图、状态机与动态 N 周甘特图，支持 `render.py --both` 从单份 HTML 一键生成双风格 4 张 2x 高清 PNG。
- **智能正交 SVG 路由器**：支持同口多线自动按 `1/(n+1)` 均匀散开端口、横竖双向错道、自定义 `midX / midY / laneSpacing / labelPos / points`、`top-loop` / `bottom-loop` 外圈回环、标签多候选槽位自动避让与精确画布高度自适应。
- **双层像素级强制质检门禁**：静态规范检查（`audit.py`）+ Chrome 无头浏览器真实 DOM 像素级几何门禁（`render.py`）。
- **品牌与语义图标引擎（`icons.py`）**：内置常见技术品牌（支持 `svgl.app` + `Iconify` 在线检索与首次拉取本地自动缓存）、深色彩色图标柔亮底板自适应、单色标 `currentColor` 亮暗反色，以及 28 个离线 MIT 几何语义图标。
- **多格式输出**：默认输出 2x 浅/深色 PNG，按需支持 `--pdf`（矢量 PDF）与 `--html`（交互式缩放与亮暗切换预览页）。
