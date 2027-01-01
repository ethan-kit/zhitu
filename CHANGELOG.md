# Changelog

## v1.2.0 (2027-01-01)

- 运行时脚本拆分为 `assets/js/geometry.js`、`router.js`、`audit.js`，由 `build.py` 内联。**`template.html` 不能再单独复制使用。**
- 新增 `build.py --spec` 结构化输入与示例（`spec.py` 对非法 `highlight` 值严格抛错），`render.py --json` 结构化质检结果。
- CI 扩展到 Ubuntu / Windows / macOS（补齐 `setup-node` 与 Ubuntu Chromium 安装兜底）；新增几何单元测试与难例测试。
- 锁定 lobe-icons 版本（`1.107.0`）；新增 `SECURITY.md`、`CONTRIBUTING.md`、issue 模板，并开启仓库私密漏洞报告。
- 新增 `build.py`：由 `body.html` 与 `edges.json` 拼装页面，不再需要手工复制模板。
- `icons.py`：按白名单清洗 SVG；只移除根节点的宽高；缓存未染色的原图（旧缓存会重新下载）；新增 `ZHITU_OFFLINE=1`（同时拦截 `--brand` / `--brands` / `--search`）。
- `render.py`：默认保留 Chrome 沙箱，仅 root 或 `ZHITU_NO_SANDBOX=1` 时关闭。
- 测试：新增离线的图标安全测试；跳过浏览器测试时不再显示全部通过。
- 文档与展示：刷新全 4 大图型共 12 张 2x 示例图（基于 `v1.2.0` `build.py` 流程生成）；修复 README 安装示意表格为 50%/50% 等宽对齐。

## v1.1.1 (2026-12-30)

- **全局并发限流与重试（`render.py`）**：
  - 将嵌套并发改为全局 `threading.Semaphore(args.jobs)` 限流，确保 `--both` 模式下全进程同时运行的 Chrome 数量严格不超过 `--jobs`；
  - Chrome 超时或偶发失败自动重试 1 次，失败时优雅输出单行错误信息（不打印 Python 堆栈）。
- **逃逸路由边角修复（`template.html`）**：
  - 新增共线折返剪枝（`pruneBacktracks`），消除逃逸路径在画布底部折返产生的多余尾巴；
  - 补全 `top-loop` 配背侧 `entry:"bottom"` 与 `bottom-loop` 配 `entry:"top"` 的合法绕行路径；
  - 外沿多环路车道按可用边距均匀压缩（不再在 `x=12` 塌缩叠线）；`chooseEscapeY` 选位增加真实碰撞校验，窄间隙不盲穿下一行卡片。
- **甘特门禁默认 6 列兜底与文档收齐**：
  - 静态 `audit.py` 与运行时 `template.html` 在未显式声明 `--gantt-cols` 时均按默认 `6` 列校验；
  - 补齐 `top-loop`（含背侧入口）、`left-loop` 与 3 条并发 `bottom-loop` 窄间隙回归用例；对齐 `SKILL.md`、`README.md`、`README.en.md` 与 `测试提示词.md` 全站口径。

## v1.1.0 (2026-12-30)

- **碰撞感知逃逸路由（`template.html`）**：
  - `bottom-loop` / `top-loop` / `right-loop` / `left-loop` 升级为基于真实卡片碰撞检测的起点/终点对称逃逸路由，被四面包围的中间层卡片自动走层间空隙滑向最近画布外沿，多逃逸环路共享错道计数防叠线。
- **并发提速与批量图标（`render.py` + `icons.py`）**：
  - `render.py` 支持并发渲染（`--jobs`，默认 `min(3, CPU 核数)`），每个 Chrome 进程分配独立临时 `--user-data-dir` 防锁冲突，保持 `--virtual-time-budget=2500` 稳定性；
  - `icons.py` 新增 `--brands a,b,c` 批量并发拉取（并发上限 4、缓存优先、输出 JSON）。
- **甘特防错列双检与随机 Nonce 防伪造（`audit.py` + `template.html` + `render.py`）**：
  - 静态 `audit.py` 与运行时 `template.html` 双重新增 `E-GANTT-COL-MISMATCH`，按 `sum(span) == --gantt-cols` 精确校验并检测 `.gantt-task` 列位偏移，彻底杜绝跨周甘特错列；
  - `render.py` 注入随机 `data-zhitu-nonce` 并由模板脚本动态回写至 `#zhitu-runtime-meta`，防止纯静态手写伪造审计标签。
- **门面升级与 CI**：
  - 收录 CodeGate 3 菱形流程图（Google）与 7 状态机（Apple）共 4 张 2x 效果图，补全 README 全 4 大图型展示（浅色展开 + 深色折叠）；
  - 新增 `README.en.md` 中英双语互跳；新增 `.github/workflows/test.yml` CI（配置 Chrome + `ZHITU_REQUIRE_BROWSER=1`，拒绝无浏览器假绿）；
  - `tests/test_zhitu.py` 新增碰撞逃逸对抗测试、甘特错列测试、随机 Nonce 防伪造测试与精确 PDF 宽高/页数断言。

## v1.0.2 (2026-12-30)

- **箭头门禁三件套与路由器收尾加固（`template.html`）**：
  - 新增 `E-ARROW-DIRECTION`（末段必须严格沿入口法线进边）、`E-ARROW-DETACHED`（终点距目标边框 ≤ 2px 且在边区间内）、`E-EDGE-NOT-RENDERED`（声明边数必须等于实际渲染 `<path>` 数）；
  - `inferSides()` 升级为分组方位优先（左组→右组永远 `right→left`，上组→下组永远 `bottom→top`），消除高画布下箭头朝上误判；
  - `exitOffset` / `entryOffset` 自动 clamp 到 `[0.08, 0.92]`；同侧进出（`left→left` 等）走外侧不穿卡；`right-loop` / `left-loop` 统一支持 `lane` 参数（默认 `16`）；
  - 静态新增 `W-LEGEND-MISMATCH`（图例与实际边类型不一致），静态与运行时均新增 `E-SELF-LOOP`（自环边），`E-CANVAS-CLIP` 补充检查卡片右/底越界。
- **`--pdf` 裁切修复、跨平台与防伪造（`render.py`）**：
  - 导出 PDF 前自动注入 `@page { size: {w}px {h}px; margin: 0 }`，输出完整 1 页精确尺寸矢量 PDF，解决宽图右侧裁切；
  - 所有 Chrome `subprocess.run` 补齐 `encoding="utf-8", errors="replace"`，修复中文 Windows 解码风险；`--html` 标题增加 `html.escape()`；
  - 运行时门禁校验动态 `data-zhitu-audited="1"` 与 `declaredEdges` 边数对账，防止手写空数组静态伪造审计标记。
- **甘特里程碑修复与范本/测试入库**：
  - `template.html` 修复 `.ms-diamond`（`display: block`）并兼容 `.ms` / `.ms-cell`；`examples.md` 补全完整可运行的流程图范本与标准 `.ms-cell` 里程碑行；
  - 新增入库自动化回归测试套件 `tests/test_zhitu.py`（覆盖箭头三件套、同侧路由、假 PASS 伪造、`--pdf` 尺寸校验与考题一/二全量正例回归，无 Chrome 环境自动跳过）。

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
