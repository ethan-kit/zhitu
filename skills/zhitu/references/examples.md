# zhitu 声明式 HTML 组件与路由范本（全 4 种图型）

用 `scripts/build.py` 拼装页面，不要手工复制模板：把节点片段写入 `body.html`（即下文的 `__BODY__`），连线数组写入 `edges.json`（即 `__EDGES_JSON__`），再执行 `python3 scripts/build.py --body body.html --edges edges.json --title "标题" [--style google] [--width 1360] -o diagram.html`。宽度推荐：架构图与甘特图 `1440`，流程图/状态机 `1360`；高度会在渲染时自动调整。

---

## 0. 连线路由参数速查（`#zhitu-edges` JSON）

| 字段 | 说明 | 示例 |
| :--- | :--- | :--- |
| `from` / `to` | 起止节点 `id`（必须是具体卡片/菱形/圆点，不能是 `.group`） | `"c_web"` → `"c_nginx"` |
| `type` | `default`（灰）/ `accent`（蓝主链）/ `error`（红告警） | `"accent"` |
| `dashed` | 虚线（回调、退回、告警） | `true` |
| `exit` / `entry` | 指定进出边：`left` / `right` / `top` / `bottom`（可省略自动推断） | `"right"` / `"left"` |
| `exitOffset` / `entryOffset` | 端口偏移比例 `0.15~0.85`（**省略时同口多线自动按 `1/(n+1)` 均匀散开！**） | `0.3` |
| `midX` / `midY` | 手动指定中间折线坐标（尊重显式值，不再被覆盖） | `360` |
| `laneSpacing` | 平行错道间距（垂直通道默认 `18`px、水平通道默认 `16`px） | `14` |
| `route` | 外圈绕行：`top-loop` / `bottom-loop` / `right-loop` / `left-loop`（均按整图最外沿自动绕行并多线错道） | `"bottom-loop"` |
| `lane` | 绕行外边距（px：`bottom-loop` 默认 `38`、`top-loop` 默认 `26`、`right-loop`/`left-loop` 默认 `16`、同侧进出默认 `24`） | `42` |
| `points` | 自定义严格正交路径点 `[[x1,y1], ...]`（**跨层告警优先用 `route:"bottom-loop"` / `"right-loop"`，严禁斜线，门禁 `E-NON-ORTHOGONAL-EDGE` 会直接拦截**） | `[[1280,180],[1380,180],[1380,680]]` |
| `label` | 边标签文字（自动在候选槽位中避开节点、边框、其他线与标签） | `"HTTPS"` |
| `labelPos` | 手动微调标签：支持数字比例 `0.15~0.85` 或对象 `{seg, t, dx, dy}` | `0.35` 或 `{"seg": 1, "t": 0.4, "dy": -8}` |

---

## 1. 架构 / 部署拓扑图（节选片段，完整骨架见第 5 节；Tonal 分区在 Google 自动显色、Apple 自动纯中性）

```html
<div class="header">
  <div>
    <div class="title">AI Agent &amp; RAG 平台总体架构</div>
    <div class="subtitle">多端接入 · 统一网关 · RAG 混合检索 · 多模型推理闭环</div>
  </div>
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
      <div class="card" id="c_web"><div class="badge blue"><!-- icons.py client --></div><div class="card-body"><div class="card-title">Web 工作台</div><div class="card-sub">对话与知识库管理</div></div></div>
      <div class="card" id="c_ide"><div class="badge neutral"><!-- icons.py --brand github --></div><div class="card-body"><div class="card-title">IDE / CLI 插件</div><div class="card-sub">开发者工作流集成</div></div></div>
      <div class="card" id="c_bot"><div class="badge red"><!-- icons.py --brand feishu --></div><div class="card-body"><div class="card-title">飞书 / Slack 机器人</div><div class="card-sub">群聊问答与推送</div></div></div>
    </div>
  </div>

  <div class="col-stack">
    <div class="group tonal-blue" id="grp_gw">
      <div class="group-hdr"><div class="group-title">网关与安全层</div></div>
      <div class="grid-2">
        <div class="card" id="c_nginx"><div class="badge green"><!-- icons.py --brand nginx --></div><div class="card-body"><div class="card-title">Nginx 入口网关</div><div class="card-sub">TLS 卸载 · 负载均衡</div></div></div>
        <div class="card" id="c_apigw"><div class="badge blue"><!-- icons.py shield --></div><div class="card-body"><div class="card-title">API 网关</div><div class="card-sub">鉴权 · 限流 · 审计</div></div></div>
      </div>
    </div>
    <div class="group tonal-purple" id="grp_ai"><!-- .grid-4 AI cards + .brand-strip --></div>
    <div class="group tonal-green" id="grp_data"><!-- .grid-4 Storage cards vertically aligned! --></div>
  </div>
</div>
```

> 多线汇入同一个入口（如 `c_web` / `c_ide` / `c_bot` → `c_nginx`）时，直接写三条 edge 即可，路由器自动把三个落点散开到 `25% / 50% / 75%` 并自动错道！

---

## 2. 流程图 + 判断菱形（完整可运行布局与连线）

```html
<div style="display:grid; grid-template-columns: 240px 260px 240px; gap: 56px 72px; align-items:center; justify-content:center;">
  <div class="card" id="f_pr">
    <div class="badge neutral"><!-- icons.py --brand github --></div>
    <div class="card-body"><div class="card-title">收到 GitHub PR</div><div class="card-sub">触发自动化审查</div></div>
  </div>
  <div class="diamond-wrap" id="dec_sast">
    <svg class="diamond-svg" viewBox="0 0 260 76" preserveAspectRatio="none">
      <polygon points="130,2 258,38 130,74 2,38" fill="var(--decision-bg)" stroke="var(--decision-border)" stroke-width="1.4"/>
    </svg>
    <div class="diamond-text">静态扫描（SAST）通过？</div>
  </div>
  <div class="card" id="f_ai">
    <div class="badge purple"><!-- icons.py ai --></div>
    <div class="card-body"><div class="card-title">AI 代码审查</div><div class="card-sub">缺陷检测与评分</div></div>
  </div>
  <div></div>
  <div class="card highlight-red" id="f_block">
    <div class="badge red"><!-- icons.py shield --></div>
    <div class="card-body"><div class="card-title">阻断合并</div><div class="card-sub">高危漏洞需先修复</div></div>
  </div>
  <div class="card highlight-green" id="f_merge">
    <div class="badge green"><!-- icons.py rocket --></div>
    <div class="card-body"><div class="card-title">自动合并预发</div><div class="card-sub">触发 CI 部署</div></div>
  </div>
</div>
```

流程图连线 JSON：
```json
[
  {"from": "f_pr", "to": "dec_sast", "type": "accent"},
  {"from": "dec_sast", "to": "f_ai", "label": "是", "type": "accent"},
  {"from": "dec_sast", "to": "f_block", "label": "否 · 高危漏洞", "type": "error", "exit": "bottom", "entry": "top"},
  {"from": "f_ai", "to": "f_merge", "label": "评分 ≥ 80", "type": "accent", "exit": "bottom", "entry": "top"}
]
```

---

## 3. 状态机（起始圆点自动对齐 + 终态药丸 + `bottom-loop` 左进回环）

```html
<div style="display:grid; grid-template-columns: 36px repeat(4, 1fr); gap: 68px 80px; align-items:center;">
  <div class="start-dot" id="s_start"></div>
  <div class="card" id="s_pending">
    <div class="badge amber"><!-- icons.py clock --></div>
    <div class="card-body"><div class="card-title">待审批 Pending</div><div class="card-sub">等待审批人确认</div></div>
  </div>
  <div class="card" id="s_build">
    <div class="badge blue"><!-- icons.py model --></div>
    <div class="card-body"><div class="card-title">构建中 Building</div><div class="card-sub">编译 · 单测 · 打包</div></div>
  </div>
  <div class="card" id="s_canary">
    <div class="badge purple"><!-- icons.py broadcast --></div>
    <div class="card-body"><div class="card-title">灰度发布 Canary</div><div class="card-sub">10% 流量验证 15m</div></div>
  </div>
  <div class="card" id="s_released">
    <div class="badge green"><!-- icons.py rocket --></div>
    <div class="card-body"><div class="card-title">全量发布 Released</div><div class="card-sub">全量流量生效</div></div>
    <div class="pills"><span class="pill green">终态</span></div>
  </div>

  <div></div>
  <div class="card" id="s_cancel">
    <div class="badge neutral"><!-- icons.py doc --></div>
    <div class="card-body"><div class="card-title">已取消 Cancelled</div><div class="card-sub">审批拒绝或撤回</div></div>
    <div class="pills"><span class="pill">终态</span></div>
  </div>
  <div class="card" id="s_fail">
    <div class="badge red"><!-- icons.py shield --></div>
    <div class="card-body"><div class="card-title">构建失败 Failed</div><div class="card-sub">编译或单测不通过</div></div>
    <div class="pills"><span class="pill red">终态</span></div>
  </div>
  <div></div>
  <div class="card" id="s_rollback">
    <div class="badge red"><!-- icons.py queue --></div>
    <div class="card-body"><div class="card-title">已回滚 RolledBack</div><div class="card-sub">自动回切上一版本</div></div>
    <div class="pills"><span class="pill red">终态</span></div>
  </div>
</div>
```

状态机连线 JSON（`s_start → s_pending` 自动垂直居中成直线，底部大回环 `bottom-loop` 自动绕行）：
```json
[
  {"from": "s_start", "to": "s_pending", "type": "accent"},
  {"from": "s_pending", "to": "s_build", "label": "审批通过", "type": "accent"},
  {"from": "s_pending", "to": "s_cancel", "label": "审批拒绝", "type": "default", "exit": "bottom", "entry": "top"},
  {"from": "s_build", "to": "s_canary", "label": "构建成功", "type": "accent"},
  {"from": "s_build", "to": "s_fail", "label": "构建失败", "type": "default", "exit": "bottom", "entry": "top"},
  {"from": "s_canary", "to": "s_released", "label": "指标正常 15m", "type": "accent"},
  {"from": "s_canary", "to": "s_rollback", "label": "错误率 > 1%", "type": "error", "exit": "bottom", "entry": "left"},
  {"from": "s_released", "to": "s_rollback", "label": "线上 P0 故障", "type": "error", "dashed": true, "exit": "bottom", "entry": "top"},
  {"from": "s_rollback", "to": "s_pending", "label": "修复后重新发起", "type": "default", "dashed": true, "exit": "bottom", "entry": "left", "route": "bottom-loop", "lane": 42}
]
```

---

## 4. 动态 N 周甘特图（通过 CSS 变量 `--gantt-cols` 适配任意周数，支持跨周 `span K`、工期比例 `--w` / `--offset`）

```html
<div class="gantt">
  <div class="gantt-grid" style="--gantt-cols: 6; --gantt-task-w: 260px;">
    <div class="gantt-head">阶段 / 任务</div>
    <div class="gantt-head">W1<small>第 1 周</small></div>
    <div class="gantt-head">W2<small>第 2 周</small></div>
    <div class="gantt-head">W3<small>第 3 周</small></div>
    <div class="gantt-head">W4<small>第 4 周</small></div>
    <div class="gantt-head">W5<small>第 5 周</small></div>
    <div class="gantt-head">W6<small>第 6 周</small></div>

    <div class="gantt-phase blue"><span>阶段 1 · 基础底座</span><span>W1–W2 · 合计 10d</span></div>
    <div class="gantt-row even">
      <div class="gantt-task"><span class="dot blue"></span>网关鉴权与多租户底座</div>
      <div class="gantt-cell"><div class="gantt-bar blue">5d · 鉴权与限流</div></div>
      <div class="gantt-cell"></div><div class="gantt-cell"></div><div class="gantt-cell"></div><div class="gantt-cell"></div><div class="gantt-cell"></div>
    </div>
    <div class="gantt-row odd">
      <div class="gantt-task"><span class="dot purple"></span>Agent 工具调用与多模型路由</div>
      <div class="gantt-cell"></div><div class="gantt-cell"></div><div class="gantt-cell"></div>
      <div class="gantt-cell"><div class="gantt-bar purple" style="--w: 80%; --offset: 0%;">4d · 核心联调</div></div>
      <div class="gantt-cell"></div><div class="gantt-cell"></div>
    </div>
    <div class="gantt-row even">
      <div class="gantt-task"><span class="dot red"></span>全链路压测与风控拦截</div>
      <div class="gantt-cell"></div><div class="gantt-cell"></div><div class="gantt-cell"></div><div class="gantt-cell"></div>
      <div class="gantt-cell"><div class="gantt-bar red">5d · 压测过关</div></div>
      <div class="gantt-cell"></div>
    </div>
    <div class="gantt-row odd">
      <div class="gantt-task"><span class="dot amber"></span>关键里程碑</div>
      <div class="gantt-cell"></div>
      <div class="gantt-cell"><div class="ms-cell"><span class="ms-diamond"></span><span class="ms-label">M1 底座</span><span class="ms-sub">W2 末</span></div></div>
      <div class="gantt-cell"></div>
      <div class="gantt-cell"><div class="ms-cell"><span class="ms-diamond"></span><span class="ms-label">M2 内测</span><span class="ms-sub">W4 末</span></div></div>
      <div class="gantt-cell"></div>
      <div class="gantt-cell"><div class="ms-cell"><span class="ms-diamond"></span><span class="ms-label">M3 发布</span><span class="ms-sub">W6 末</span></div></div>
    </div>
  </div>
</div>
```

---

## 5. 最小完整可运行骨架示例

1. `body.html`：上方任意一段 `.header` + 主体布局，末尾加 `<div class="footer"><span>系统总体架构</span><span>架构视图</span></div>`
2. `edges.json`：对应的连线 JSON 数组（甘特图等无线图可省略）
3. 在 Skill 根目录执行：

```bash
python3 scripts/build.py --body body.html --edges edges.json --title "系统总体架构" --height 780 -o diagram.html
python3 scripts/audit.py diagram.html
python3 scripts/render.py diagram.html --both --out-dir diagram-previews --name 01-arch
```
