---
name: zhitu
description: 绘制 Apple/Google 风格架构图、流程图、拓扑图、状态机与甘特图，强制质检并输出 2x 浅/深色高清 PNG。
---

# zhitu — 出版级技术制图 Skill（`/zhitu`）

默认主题：**`apple`**（除非用户指定 `google`；Apple HIG 与 Google Material 3 必须呈现出各自标志性的视觉区分与同等高水准）。  
渲染引擎：**HTML/CSS + 走廊感知自动正交 SVG 路由器 + Chrome 像素级实时几何双门禁 → 本机 Chrome / Edge 导出 2x 浅/深色高清 PNG**（仅需 Python 3 与本机 Chrome / Edge，无需 `pip / npm`，macOS / Windows / Linux 开箱即用；默认只交付 2x 浅/深 PNG，按需支持 `--svg`、`--both`、`--pdf` 与 `--html`）。

---

## 一、强制双门禁闭环工作流（不过关绝不交付）

```text
1. 理解需求 & 锁定风格（默认仅输出 data-style="apple" 浅/深 2 张 PNG；仅当用户明确指定 google 或要求“双风格对比”时，才切换为 google 或使用 render.py --both）
        ↓
2. 准备图标（已知技术品牌优先调 icons.py --brand）：
   - 节点名包含具体技术品牌（GitHub / Slack / Feishu / DingTalk / Nginx / Kubernetes / Docker /
     AWS / GCP / Azure / Aliyun / Qwen / DeepSeek / OpenAI / Gemini / Milvus / Kafka / Redis /
     PostgreSQL 等）时，先执行：
       python3 scripts/icons.py --brand <name>
     或多个品牌一次并发拉取：
       python3 scripts/icons.py --brands github,nginx,redis,postgresql
     （本地缓存优先 → 内置 60+ 开源品牌图标源 → 自动在线检索 svgl.app / Iconify，首次拉取自动缓存到
      本 Skill 目录下的 icons/ 供离线复用；单色自动 currentColor 亮暗反色；彩色 Base64 内嵌且深色模式自动垫亮底）
   - 未列出的品牌可先检索：python3 scripts/icons.py --search <keyword>
   - 内部业务模块或断网环境，执行 python3 scripts/icons.py <name> 获取 28 个 MIT 内联 SVG
        ↓
3. 参照 references/examples.md 只写两个文件：节点片段 body.html 与连线 edges.json（放系统临时目录），
   （简单布局可改为只写一份 JSON：python3 scripts/build.py --spec diagram.json -o diagram.html，格式见 examples/）
   手写片段时再用脚本拼装（不要手工复制 template.html；甘特图无连线时省略 --edges）：
     python3 scripts/build.py --body body.html --edges edges.json --title "标题" -o diagram.html
   - 节点用 CSS Grid / Flexbox 声明式布局，同列纵向堆叠的 .group 容器天然左右对齐
   - 分组容器按业务域标注 .tonal-neutral / .tonal-blue / .tonal-green / .tonal-purple / .tonal-amber
     （Google 模式自动呈现官方 Tonal 浅色语义分区；Apple 模式自动保持纯净中性灰阶！）
   - 连线只写在 edges.json：
     * 同口多线自动按 1/(n+1) 散开端口，无需手算 entryOffset/exitOffset
     * 跨层告警/回环优先使用 route:"bottom-loop" / "top-loop" / "right-loop" / "left-loop"（即使起点/终点是被四面包围的中间卡片，路由器也会自动做碰撞检测并经层间走廊逃逸到画布外沿，严禁手算像素 points！）
     * 支持自定义 midX / midY / laneSpacing / labelPos / 严格正交 points:[[x,y],...]
     * 路由器自动候选槽位避让标签、自动对齐 start-dot、近对齐自动拉直、自动计算精确画布高度
        ↓
4. 【强制双审核门禁】
   a) 静态门禁：python3 scripts/audit.py <file.html>（必须 0 error）
   b) 像素级运行时几何门禁 + 2x 导出（默认把连线交叉 W-EDGE-CROSS 也视为 ERROR 拦截）：
      默认单风格：python3 scripts/render.py <file.html> --out-dir diagram-previews/<style> --name <name>
      仅当用户明确要求双风格对比时：python3 scripts/render.py <file.html> --both --out-dir diagram-previews --name <name>
      （硬检 19 项：E-MISSING-RUNTIME-AUDIT / E-EDGE-NOT-RENDERED / E-SELF-LOOP /
       E-ARROW-DIRECTION / E-ARROW-DETACHED（兜底）/ E-GANTT-COL-MISMATCH / E-BROKEN-IMG /
       E-CANVAS-CLIP / E-NODE-OVERLAP / E-STACKED-EDGES / E-NON-ORTHOGONAL-EDGE /
       E-EDGE-THROUGH-CARD / E-LABEL-ON-BORDER / E-LABEL-ON-CARD / E-LABEL-OVERLAP /
       E-EDGE-THROUGH-LABEL / E-EDGE-THROUGH-TEXT / E-TEXT-OVERFLOW / W-EDGE-CROSS，
       报错附带精确像素坐标与差值，任意 ERROR 直接拒绝出图！）
   c) 用看图工具（如 read_file）亲自逐项视觉复核浅色 + 深色两张 2x PNG
        ↓
5. 任意 1 项不通过 → 根据坐标提示定点修复 → 回到步骤 4 重审（可用 render.py --json report.json 读取结构化结果）
   - 最多自动修复 3 轮；仍未通过时向用户说明剩余问题并请其取舍
   - 语义自查：每个节点的输入来源、输出去向是否符合业务（例如处理类节点不应无人触发）
        ↓
6. 全部 PASS → 仅将成品 2x PNG 交付给用户（路径：diagram-previews/<style>/）
```

**绝对禁止**：
- 跳过 `audit.py` 或给 `render.py` 传 `--skip-runtime-audit` 绕过门禁；
- 已知技术品牌偷懒不调 `icons.py --brand`；
- 未经用户明确要求，禁止擅自传 `--both` 多出双风格（默认只输出 `apple` 浅/深 2 张 PNG），也不要主动交付 `.html`、`.pdf` 或中间临时文件；
- 在未实际查看浅/深两张 PNG 前声称“零瑕疵”。

---

## 二、核心设计纪律（Apple HIG vs Google Material 3）

1. **双主题真正区分（严禁画成同一种风格）**
   - **Apple HIG（`data-style="apple"`）**：浅 `#F5F5F7` / 纯黑 `#000000`；纯净中性灰阶容器与中性甘特阶段行；大号同心圆角（`26 / 18 / 14 / 9`）+ Squircle 徽章；`12px` 顺滑折线 + 胶囊圆头边标签与甘特条；禁用硬竖色条。
   - **Google Material 3（`data-style="google"`）**：浅 `#F8F9FA` / 炭灰 `#131314` + 顶部 4 色细条；**使用 `.group.tonal-blue / .tonal-green / .tonal-purple / .tonal-neutral` 语义浅色分区**衬托纯白/深炭灰利落 `8px` 卡片；圆形徽章；`4px` 利落折线 + 方圆角标签 + 方正小圆角网格甘特条与 Tonal 阶段标题行。
2. **纯净中性卡片（禁糖果色）**：普通节点一律用 `.card`（纯白/深灰底 + 清晰边界 + 左侧 `.badge` 图标 + 主副两行文字）；全图最多 ≤ 2 个关键节点允许使用 `.highlight-red` / `.highlight-green`。多模型/多品牌卡片可在副标下方放 `.brand-strip` + `.brand-chip`（`.brand-chip` 建议只放品牌图标或极短文字）。
3. **克制线条配色**：`#zhitu-edges` 的 `type` 仅限 3 档：`default`（中性灰，占 80%）、`accent`（主题蓝主链路）、`error`（红线告警/阻断），辅以 `dashed: true` 区分回调/退回。
4. **强制图例、防过度复杂与防死循环纪律（大小模型通用）**：
   - 多类连线必须配 `.legend`；`.group-meta` 避开垂直连线经过的区域；
   - **架构图默认推荐「左 1 列接入 + 右 3 层堆叠」（总计 ≤ 4 组、≤ 14 张卡）**，连线优先只连相邻层，底层存储列顺序主动与上层服务 1 对 1 垂直对齐实现 0 交叉；
   - **`W-DISCONNECTED-CARD` 仅为提醒而非报错**：可观测/监控/日志等横切能力禁止给每张卡拉满跨层蛛网线（可用 1 条 `route:"right-loop"` 聚合接入或独立成栏）；
   - **严禁手算像素 `points` 陷入死循环**：跨层或被四面包围的中间卡片绕行，一律直接写 `route:"bottom-loop"` / `"right-loop"` / `"top-loop"` / `"left-loop"`（路由器自动做碰撞检测经层间走廊逃逸并压缩外沿车道）；若重排列序、精简次要虚线后经 2~3 轮仍存在 1~2 处确实不可避免的非平面交叉，允许在向用户说明后加 `--allow-crossings` 放行。
5. **连线只连具体节点**：`from` / `to` 必须指向具体 `.card` / `.diamond-wrap` / `.start-dot` 的 `id`，严禁指到 `.group` 容器。
6. **甘特图动态周数与比例条**：在 `.gantt-grid` 设置 `style="--gantt-cols: N;"`（支持任意周数）；跨多周时在 **`.gantt-cell`** 上写 `style="grid-column: span K;"` 并确保该行所有 `.gantt-cell` 的列宽之和严格等于 `N`（否则 `E-GANTT-COL-MISMATCH` 会报错拦截）；支持在 `.gantt-bar` 上用 `style="--w: 80%; --offset: 10%;"` 按工期比例缩放宽度与起始偏移；阶段行带工期合计，底部配独立里程碑行（`.ms-cell`）。
7. **严禁内部术语泄露**：标题、副标题、页脚只写业务内容，禁止出现 `apple 主题`、`google 主题`、`斑马纹`、`降级`、`zhitu`、`渲染引擎` 等内部字眼。

---

## 三、常用命令（先 `cd` 到本 Skill 根目录后执行）

```bash
# 0. 进入本 Skill 根目录（例如 ~/.workbuddy/skills/zhitu 或 ~/.dsh/skills/zhitu）
cd "<本 Skill 根目录>"

# 1. 获取开源品牌图标（支持在线检索与本地缓存）或 28 个 MIT 语义图标
python3 scripts/icons.py --list
python3 scripts/icons.py --search feishu
python3 scripts/icons.py --brand qwen
python3 scripts/icons.py gateway

# 2. 静态门禁（返回非 0 必须修复）
python3 scripts/audit.py /tmp/diagram.html

# 3. 像素级运行时几何门禁 + 自动高度适配 + 导出 2x 浅/深色 PNG
python3 scripts/render.py /tmp/diagram.html --out-dir diagram-previews/apple --name 01-arch

# 4. 按需（仅当用户明确要求双风格对比时使用）：单份 HTML 同时输出 Apple + Google（4 张 2x PNG）
python3 scripts/render.py /tmp/diagram.html --both --out-dir diagram-previews --name 01-arch
```
