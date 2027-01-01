(function () {
  const canvas = document.getElementById('canvas');
  const svg = document.getElementById('edges-svg');
  const raw = document.getElementById('zhitu-edges')?.textContent?.trim() || '[]';
  let edges = [];
  try { edges = JSON.parse(raw); } catch (e) { edges = []; }

  const cs = getComputedStyle(document.documentElement);
  const colors = {
    default: cs.getPropertyValue('--edge-default').trim(),
    accent: cs.getPropertyValue('--edge-accent').trim(),
    error: cs.getPropertyValue('--edge-error').trim(),
  };
  const bendRadius = parseFloat(cs.getPropertyValue('--edge-bend-radius')) || 8;

  const NS = 'http://www.w3.org/2000/svg';
  const defs = document.createElementNS(NS, 'defs');
  for (const [k, col] of Object.entries(colors)) {
    const m = document.createElementNS(NS, 'marker');
    m.setAttribute('id', 'arrow-' + k);
    m.setAttribute('viewBox', '0 0 10 10');
    m.setAttribute('refX', '8.5');
    m.setAttribute('refY', '5');
    m.setAttribute('markerWidth', '7');
    m.setAttribute('markerHeight', '7');
    m.setAttribute('orient', 'auto');
    const p = document.createElementNS(NS, 'path');
    p.setAttribute('d', 'M 0 1.2 L 9 5 L 0 8.8 z');
    p.setAttribute('fill', col);
    m.appendChild(p);
    defs.appendChild(m);
  }
  svg.appendChild(defs);

  let cr = canvas.getBoundingClientRect();
  function box(id) {
    const el = document.getElementById(id);
    if (!el) return null;
    const r = el.getBoundingClientRect();
    return { x: r.left - cr.left, y: r.top - cr.top, w: r.width, h: r.height, el };
  }
  const groupBoxes = Array.from(canvas.querySelectorAll('.group')).map(el => {
    const r = el.getBoundingClientRect();
    return { id: el.id || '', x: r.left - cr.left, y: r.top - cr.top, w: r.width, h: r.height, el };
  });
  const nodeBoxes = Array.from(canvas.querySelectorAll('.card, .diamond-wrap, .start-dot, .gantt-bar')).map(el => {
    const r = el.getBoundingClientRect();
    return { id: el.id || '', x: r.left - cr.left, y: r.top - cr.top, w: r.width, h: r.height, el };
  });
  function ownerGroup(el) {
    const g = el?.closest('.group');
    return g ? groupBoxes.find(gb => gb.el === g) || null : null;
  }

  // Pass 1: Resolve endpoints + AUTOMATIC PORT FAN-OUT for shared exit/entry sides!
  const prepared = [];
  const earlyIssues = [];
  const exitPortBuckets = new Map();
  const entryPortBuckets = new Map();
  for (let idx = 0; idx < edges.length; idx++) {
    const e = edges[idx];
    const a = box(e.from), b = box(e.to);
    if (!a || !b) {
      earlyIssues.push({ severity: 'ERROR', code: 'E-EDGE-NOT-RENDERED', message: `Edge #${idx} '${e.from}->${e.to}' could not be rendered (missing DOM node).` });
      continue;
    }
    if (e.from === e.to) {
      earlyIssues.push({ severity: 'ERROR', code: 'E-SELF-LOOP', message: `Edge #${idx} '${e.from}->${e.to}' is a self-loop on the same node.` });
      continue;
    }
    const ga = ownerGroup(a.el), gb = ownerGroup(b.el);
    const [autoExit, autoEntry] = inferSides(a, b, ga, gb);
    const exit = e.exit || autoExit;
    const entry = e.entry || autoEntry;
    const item = {
      e, a, b, exit, entry,
      exitOffset: e.exitOffset,
      entryOffset: e.entryOffset,
      ga, gb,
    };
    prepared.push(item);
    if (e.exitOffset === undefined && !a.el.classList.contains('diamond-wrap') && !a.el.classList.contains('start-dot')) {
      const k = `${e.from}:${exit}`;
      if (!exitPortBuckets.has(k)) exitPortBuckets.set(k, []);
      exitPortBuckets.get(k).push(item);
    }
    if (e.entryOffset === undefined && !b.el.classList.contains('diamond-wrap')) {
      const k = `${e.to}:${entry}`;
      if (!entryPortBuckets.has(k)) entryPortBuckets.set(k, []);
      entryPortBuckets.get(k).push(item);
    }
  }
  for (const grp of exitPortBuckets.values()) {
    if (grp.length <= 1) continue;
    const horiz = grp[0].exit === 'top' || grp[0].exit === 'bottom';
    grp.sort((u, v) => horiz ? (u.b.x + u.b.w / 2) - (v.b.x + v.b.w / 2) : (u.b.y + u.b.h / 2) - (v.b.y + v.b.h / 2));
    grp.forEach((it, idx) => { it.exitOffset = (idx + 1) / (grp.length + 1); });
  }
  for (const grp of entryPortBuckets.values()) {
    if (grp.length <= 1) continue;
    const horiz = grp[0].entry === 'top' || grp[0].entry === 'bottom';
    grp.sort((u, v) => horiz ? (u.a.x + u.a.w / 2) - (v.a.x + v.a.w / 2) : (u.a.y + u.a.h / 2) - (v.a.y + v.a.h / 2));
    grp.forEach((it, idx) => { it.entryOffset = (idx + 1) / (grp.length + 1); });
  }

  // Pass 2: Compute port coords & parallel corridor staggering (respecting explicit midX/midY!)
  const xBuckets = new Map();
  const yBuckets = new Map();
  let bottomLoopCount = 0;
  let topLoopCount = 0;
  let rightLoopCount = 0;
  let leftLoopCount = 0;

  for (const item of prepared) {
    const { e, a, b, exit, entry } = item;
    item.p0 = port(a, exit, item.exitOffset ?? 0.5);
    item.p1 = port(b, entry, item.entryOffset ?? 0.5);
    // Align start-dot cleanly to target center if nearly aligned
    if (a.el.classList.contains('start-dot') && (exit === 'bottom' || exit === 'top') && Math.abs(item.p0[0] - item.p1[0]) < 24) {
      item.p1[0] = item.p0[0];
    }
    if (e.points && Array.isArray(e.points)) continue;
    if (e.route === 'bottom-loop') { item._loopIdx = bottomLoopCount++; continue; }
    if (e.route === 'top-loop') { item._loopIdx = topLoopCount++; continue; }
    if (e.route === 'right-loop') { item._loopIdx = rightLoopCount++; continue; }
    if (e.route === 'left-loop') { item._loopIdx = leftLoopCount++; continue; }

    if (!e.route && (exit === 'right' || exit === 'left') && (entry === 'right' || entry === 'left') && Math.abs(item.p0[1] - item.p1[1]) > 2) {
      if (e.midX !== undefined) {
        item._baseX = e.midX;
      } else {
        let baseX = (item.p0[0] + item.p1[0]) / 2;
        if (item.ga && item.gb && item.ga !== item.gb) {
          const leftG = item.ga.x < item.gb.x ? item.ga : item.gb;
          const rightG = item.ga.x < item.gb.x ? item.gb : item.ga;
          if (rightG.x > leftG.x + leftG.w + 16) baseX = (leftG.x + leftG.w + rightG.x) / 2;
        }
        item._baseX = baseX;
        const bkey = Math.round(baseX / 12);
        if (!xBuckets.has(bkey)) xBuckets.set(bkey, []);
        xBuckets.get(bkey).push(item);
      }
    } else if (!e.route && (exit === 'top' || exit === 'bottom') && (entry === 'top' || entry === 'bottom') && Math.abs(item.p0[0] - item.p1[0]) > 2) {
      if (e.midY !== undefined) {
        item._baseY = e.midY;
      } else {
        let baseY = (item.p0[1] + item.p1[1]) / 2;
        if (item.ga && item.gb && item.ga !== item.gb) {
          const topG = item.ga.y < item.gb.y ? item.ga : item.gb;
          const botG = item.ga.y < item.gb.y ? item.gb : item.ga;
          if (botG.y > topG.y + topG.h + 16) baseY = (topG.y + topG.h + botG.y) / 2;
        }
        item._baseY = baseY;
        const bkey = Math.round(baseY / 12);
        if (!yBuckets.has(bkey)) yBuckets.set(bkey, []);
        yBuckets.get(bkey).push(item);
      }
    }
  }

  for (const grp of xBuckets.values()) {
    if (grp.length <= 1) continue;
    const avgDy = grp.reduce((s, it) => s + (it.p1[1] - it.p0[1]), 0) / grp.length;
    grp.sort((u, v) => u.p0[1] - v.p0[1]);
    if (avgDy > 0) grp.reverse();
    const spacing = grp[0].e.laneSpacing || 18;
    const start = -((grp.length - 1) * spacing) / 2;
    grp.forEach((item, idx) => { item._staggerX = item._baseX + start + idx * spacing; });
  }
  for (const grp of yBuckets.values()) {
    if (grp.length <= 1) continue;
    const avgDx = grp.reduce((s, it) => s + (it.p1[0] - it.p0[0]), 0) / grp.length;
    grp.sort((u, v) => u.p0[0] - v.p0[0]);
    if (avgDx > 0) grp.reverse();
    const spacing = grp[0].e.laneSpacing || 16;
    const start = -((grp.length - 1) * spacing) / 2;
    grp.forEach((item, idx) => { item._staggerY = item._baseY + start + idx * spacing; });
  }

  const allPolylines = [];
  const lowestContentY = Math.max(
    groupBoxes.reduce((m, g) => Math.max(m, g.y + g.h), 0),
    nodeBoxes.reduce((m, n) => Math.max(m, n.y + n.h), 0)
  );
  const leftmostContentX = Math.min(
    groupBoxes.reduce((m, g) => Math.min(m, g.x), cr.width),
    nodeBoxes.reduce((m, n) => Math.min(m, n.x), cr.width)
  );
  const rightmostContentX = Math.max(
    groupBoxes.reduce((m, g) => Math.max(m, g.x + g.w), 0),
    nodeBoxes.reduce((m, n) => Math.max(m, n.x + n.w), 0)
  );

  // Pass 3: Build orthogonal polylines & render SVG paths
  const usedEscapeYs = [];
  let escapeLaneIdx = 0;
  const segHitsAnyCard = (...args) => segHitsBoxes(nodeBoxes, ...args);
  function chooseEscapeY(node, targetX, preferBelow, idx, skipFrom, skipTo) {
    const offsets = [10, 14, 18, 22, 6, 26, 30];
    const order = preferBelow ? [true, false] : [false, true];
    const xStart = node.x + node.w / 2;
    const candidates = [];
    for (const below of order) {
      for (const off of offsets) {
        const y = below ? (node.y + node.h + off) : Math.max(12, node.y - off);
        if (y < 10 || y > cr.height + 200) continue;
        candidates.push(y);
      }
    }
    for (const y of candidates) {
      if (usedEscapeYs.some(uy => Math.abs(uy - y) < 4)) continue;
      if (!segHitsAnyCard(xStart, y, targetX, y, skipFrom, skipTo)) {
        usedEscapeYs.push(y);
        return y;
      }
    }
    const fallback = preferBelow ? (node.y + node.h + 12 + idx * 6) : Math.max(12, node.y - 12 - idx * 6);
    usedEscapeYs.push(fallback);
    return fallback;
  }
  const totalOuterLoops = Math.max(1, bottomLoopCount + topLoopCount + rightLoopCount + leftLoopCount);
  function outerLeftX(baseX, idx) {
    const hi = Math.min(baseX, leftmostContentX) - 8;
    const lo = 10;
    const span = Math.max(0, hi - lo);
    const step = totalOuterLoops > 1 ? Math.min(12, span / totalOuterLoops) : Math.min(14, span);
    return Math.max(lo, hi - idx * Math.max(step, 4));
  }
  function outerRightX(baseX, idx) {
    const lo = Math.max(baseX, rightmostContentX) + 8;
    const hi = cr.width - 10;
    const span = Math.max(0, hi - lo);
    const step = totalOuterLoops > 1 ? Math.min(12, span / totalOuterLoops) : Math.min(14, span);
    return Math.min(hi, lo + idx * Math.max(step, 4));
  }

  for (const item of prepared) {
    const { e, a, b, exit, entry, p0, p1, ga, gb } = item;
    let pts = [p0];
    if (e.points && Array.isArray(e.points)) {
      pts.push(...e.points);
    } else if (e.route === 'bottom-loop') {
      const idx = item._loopIdx || 0;
      const yMax = lowestContentY + (e.lane ?? 38) + idx * 24;
      const rx = outerRightX(a.x + a.w, idx);
      const lxLoop = outerLeftX(b.x, idx);
      const preferLeft = (b.x + b.w / 2) <= (a.x + a.w / 2);
      const exitSideX = preferLeft ? lxLoop : rx;
      // Exit leg
      if (exit === 'right') {
        if (segHitsAnyCard(p0[0], p0[1], rx, p0[1], e.from, e.to)) {
          const escIdx = escapeLaneIdx++;
          const ey = chooseEscapeY(a, exitSideX, true, escIdx, e.from, e.to);
          const ox = Math.min(p0[0] + 12, cr.width - 10);
          pts.push([ox, p0[1]], [ox, ey], [exitSideX, ey], [exitSideX, yMax]);
        } else {
          pts.push([rx, p0[1]], [rx, yMax]);
        }
      } else if (exit === 'left') {
        if (segHitsAnyCard(p0[0], p0[1], lxLoop, p0[1], e.from, e.to)) {
          const escIdx = escapeLaneIdx++;
          const ey = chooseEscapeY(a, lxLoop, true, escIdx, e.from, e.to);
          const ox = Math.max(10, p0[0] - 12);
          pts.push([ox, p0[1]], [ox, ey], [lxLoop, ey], [lxLoop, yMax]);
        } else {
          pts.push([lxLoop, p0[1]], [lxLoop, yMax]);
        }
      } else if (segHitsAnyCard(p0[0], p0[1], p0[0], yMax, e.from, e.to)) {
        const escIdx = escapeLaneIdx++;
        const ey = chooseEscapeY(a, exitSideX, exit !== 'top', escIdx, e.from, e.to);
        pts.push([p0[0], ey], [exitSideX, ey], [exitSideX, yMax]);
      } else {
        pts.push([p0[0], yMax]);
      }
      // Entry leg
      if (entry === 'left') {
        if (segHitsAnyCard(lxLoop, p1[1], p1[0], p1[1], e.from, e.to)) {
          const escIdx = escapeLaneIdx++;
          const ey = chooseEscapeY(b, lxLoop, true, escIdx, e.from, e.to);
          const ix = Math.max(10, p1[0] - 14);
          pts.push([lxLoop, yMax], [lxLoop, ey], [ix, ey], [ix, p1[1]]);
        } else {
          pts.push([lxLoop, yMax], [lxLoop, p1[1]]);
        }
      } else if (entry === 'right') {
        if (segHitsAnyCard(rx, p1[1], p1[0], p1[1], e.from, e.to)) {
          const escIdx = escapeLaneIdx++;
          const ey = chooseEscapeY(b, rx, true, escIdx, e.from, e.to);
          const ix = Math.min(cr.width - 10, p1[0] + 14);
          pts.push([rx, yMax], [rx, ey], [ix, ey], [ix, p1[1]]);
        } else {
          pts.push([rx, yMax], [rx, p1[1]]);
        }
      } else if (entry === 'top') {
        const sideX = (p1[0] - lxLoop) <= (rx - p1[0]) ? lxLoop : rx;
        const ey = chooseEscapeY(b, sideX, false, escapeLaneIdx++, e.from, e.to);
        pts.push([sideX, yMax], [sideX, ey], [p1[0], ey]);
      } else if (segHitsAnyCard(p1[0], yMax, p1[0], p1[1], e.from, e.to)) {
        const sideX = (p1[0] - lxLoop) <= (rx - p1[0]) ? lxLoop : rx;
        const ey = chooseEscapeY(b, sideX, true, escapeLaneIdx++, e.from, e.to);
        pts.push([sideX, yMax], [sideX, ey], [p1[0], ey]);
      } else {
        pts.push([p1[0], yMax]);
      }
    } else if (e.route === 'top-loop') {
      const idx = item._loopIdx || 0;
      const topRef = Math.min(ga ? ga.y : a.y, gb ? gb.y : b.y, a.y, b.y);
      const yMin = Math.max(14, topRef - (e.lane ?? 26) - idx * 24);
      const rx = outerRightX(Math.max(a.x + a.w, b.x + b.w), idx);
      const lx = outerLeftX(Math.min(a.x, b.x), idx);
      const preferLeft = (b.x + b.w / 2) <= (a.x + a.w / 2);
      const exitSideX = preferLeft ? lx : rx;
      if (exit === 'right') {
        if (segHitsAnyCard(p0[0], p0[1], rx, p0[1], e.from, e.to)) {
          const ey = chooseEscapeY(a, rx, false, escapeLaneIdx++, e.from, e.to);
          const ox = Math.min(p0[0] + 12, cr.width - 10);
          pts.push([ox, p0[1]], [ox, ey], [rx, ey], [rx, yMin]);
        } else {
          pts.push([rx, p0[1]], [rx, yMin]);
        }
      } else if (exit === 'left') {
        if (segHitsAnyCard(p0[0], p0[1], lx, p0[1], e.from, e.to)) {
          const ey = chooseEscapeY(a, lx, false, escapeLaneIdx++, e.from, e.to);
          const ox = Math.max(10, p0[0] - 12);
          pts.push([ox, p0[1]], [ox, ey], [lx, ey], [lx, yMin]);
        } else {
          pts.push([lx, p0[1]], [lx, yMin]);
        }
      } else if (segHitsAnyCard(p0[0], p0[1], p0[0], yMin, e.from, e.to)) {
        const ey = chooseEscapeY(a, exitSideX, false, escapeLaneIdx++, e.from, e.to);
        pts.push([p0[0], ey], [exitSideX, ey], [exitSideX, yMin]);
      } else {
        pts.push([p0[0], yMin]);
      }
      if (entry === 'right') {
        if (segHitsAnyCard(rx, p1[1], p1[0], p1[1], e.from, e.to)) {
          const ey = chooseEscapeY(b, rx, false, escapeLaneIdx++, e.from, e.to);
          const ix = Math.min(cr.width - 10, p1[0] + 14);
          pts.push([rx, yMin], [rx, ey], [ix, ey], [ix, p1[1]]);
        } else {
          pts.push([rx, yMin], [rx, p1[1]]);
        }
      } else if (entry === 'left') {
        if (segHitsAnyCard(lx, p1[1], p1[0], p1[1], e.from, e.to)) {
          const ey = chooseEscapeY(b, lx, false, escapeLaneIdx++, e.from, e.to);
          const ix = Math.max(10, p1[0] - 14);
          pts.push([lx, yMin], [lx, ey], [ix, ey], [ix, p1[1]]);
        } else {
          pts.push([lx, yMin], [lx, p1[1]]);
        }
      } else if (entry === 'bottom') {
        const sideX = (p1[0] - lx) <= (rx - p1[0]) ? lx : rx;
        const ey = chooseEscapeY(b, sideX, true, escapeLaneIdx++, e.from, e.to);
        pts.push([sideX, yMin], [sideX, ey], [p1[0], ey]);
      } else if (segHitsAnyCard(p1[0], yMin, p1[0], p1[1], e.from, e.to)) {
        const sideX = (p1[0] - lx) <= (rx - p1[0]) ? lx : rx;
        const ey = chooseEscapeY(b, sideX, false, escapeLaneIdx++, e.from, e.to);
        pts.push([sideX, yMin], [sideX, ey], [p1[0], ey]);
      } else {
        pts.push([p1[0], yMin]);
      }
    } else if (e.route === 'right-loop') {
      const idx = item._loopIdx || 0;
      const xMax = e.lane !== undefined
        ? Math.min(Math.max(a.x + a.w, b.x + b.w, rightmostContentX) + e.lane + idx * 10, cr.width - 10)
        : outerRightX(Math.max(a.x + a.w, b.x + b.w), idx);
      const s0 = exit === 'right' ? p0 : stepOut(p0, exit, 14);
      const s1 = entry === 'right' ? p1 : stepOut(p1, entry, 14);
      if (exit !== 'right') pts.push(s0);
      if (segHitsAnyCard(s0[0], s0[1], xMax, s0[1], e.from, e.to)) {
        const ey = chooseEscapeY(a, xMax, (b.y >= a.y), escapeLaneIdx++, e.from, e.to);
        const ox = exit === 'right' ? Math.min(s0[0] + 12, cr.width - 10) : s0[0];
        if (exit === 'right') pts.push([ox, s0[1]]);
        pts.push([ox, ey], [xMax, ey]);
      } else {
        pts.push([xMax, s0[1]]);
      }
      if (segHitsAnyCard(xMax, s1[1], s1[0], s1[1], e.from, e.to)) {
        const ey = chooseEscapeY(b, xMax, (a.y >= b.y), escapeLaneIdx++, e.from, e.to);
        const ix = entry === 'right' ? Math.min(s1[0] + 12, cr.width - 10) : s1[0];
        pts.push([xMax, ey], [ix, ey]);
        if (entry === 'right') pts.push([ix, s1[1]]);
      } else {
        pts.push([xMax, s1[1]]);
      }
      if (entry !== 'right') pts.push(s1);
    } else if (e.route === 'left-loop') {
      const idx = item._loopIdx || 0;
      const xMin = e.lane !== undefined
        ? Math.max(10, Math.min(a.x, b.x, leftmostContentX) - e.lane - idx * 10)
        : outerLeftX(Math.min(a.x, b.x), idx);
      const s0 = exit === 'left' ? p0 : stepOut(p0, exit, 14);
      const s1 = entry === 'left' ? p1 : stepOut(p1, entry, 14);
      if (exit !== 'left') pts.push(s0);
      if (segHitsAnyCard(s0[0], s0[1], xMin, s0[1], e.from, e.to)) {
        const ey = chooseEscapeY(a, xMin, (b.y >= a.y), escapeLaneIdx++, e.from, e.to);
        const ox = exit === 'left' ? Math.max(10, s0[0] - 12) : s0[0];
        if (exit === 'left') pts.push([ox, s0[1]]);
        pts.push([ox, ey], [xMin, ey]);
      } else {
        pts.push([xMin, s0[1]]);
      }
      if (segHitsAnyCard(xMin, s1[1], s1[0], s1[1], e.from, e.to)) {
        const ey = chooseEscapeY(b, xMin, (a.y >= b.y), escapeLaneIdx++, e.from, e.to);
        const ix = entry === 'left' ? Math.max(10, s1[0] - 12) : s1[0];
        pts.push([xMin, ey], [ix, ey]);
        if (entry === 'left') pts.push([ix, s1[1]]);
      } else {
        pts.push([xMin, s1[1]]);
      }
      if (entry !== 'left') pts.push(s1);
    } else if (exit === 'left' && entry === 'left') {
      const mx = Math.max(12, Math.min(p0[0], p1[0]) - (e.lane ?? 24));
      pts.push([mx, p0[1]], [mx, p1[1]]);
    } else if (exit === 'right' && entry === 'right') {
      const mx = Math.min(cr.width - 12, Math.max(p0[0], p1[0]) + (e.lane ?? 24));
      pts.push([mx, p0[1]], [mx, p1[1]]);
    } else if (exit === 'top' && entry === 'top') {
      const my = Math.max(12, Math.min(p0[1], p1[1]) - (e.lane ?? 24));
      pts.push([p0[0], my], [p1[0], my]);
    } else if (exit === 'bottom' && entry === 'bottom') {
      const my = Math.max(p0[1], p1[1]) + (e.lane ?? 24);
      pts.push([p0[0], my], [p1[0], my]);
    } else if ((exit === 'right' || exit === 'left') && (entry === 'right' || entry === 'left')) {
      if (Math.abs(p0[1] - p1[1]) <= 10 && !e.exitOffset && !e.entryOffset) {
        const cy = (p0[1] + p1[1]) / 2;
        if (cy > a.y + 8 && cy < a.y + a.h - 8 && cy > b.y + 8 && cy < b.y + b.h - 8) {
          p0[1] = cy; p1[1] = cy; pts[0] = p0;
        }
      }
      if (Math.abs(p0[1] - p1[1]) > 2) {
        const mx = item._staggerX ?? item._baseX ?? (p0[0] + p1[0]) / 2;
        pts.push([mx, p0[1]], [mx, p1[1]]);
      }
    } else if ((exit === 'top' || exit === 'bottom') && (entry === 'top' || entry === 'bottom')) {
      if (Math.abs(p0[0] - p1[0]) <= 16 && !e.exitOffset && !e.entryOffset) {
        const cx = (p0[0] + p1[0]) / 2;
        if (cx > a.x + 10 && cx < a.x + a.w - 10 && cx > b.x + 10 && cx < b.x + b.w - 10) {
          p0[0] = cx; p1[0] = cx; pts[0] = p0;
        }
      }
      if (Math.abs(p0[0] - p1[0]) > 2) {
        const my = item._staggerY ?? item._baseY ?? (p0[1] + p1[1]) / 2;
        pts.push([p0[0], my], [p1[0], my]);
      }
    } else if (exit === 'bottom' || exit === 'top') {
      pts.push([p0[0], p1[1]]);
    } else {
      pts.push([p1[0], p0[1]]);
    }
    pts.push(p1);
    pts = pruneBacktracks(pts);
    item.pts = pts;
    allPolylines.push({ from: e.from, to: e.to, pts, entry, targetBox: b });

    const kind = colors[e.type] ? e.type : 'default';
    const path = document.createElementNS(NS, 'path');
    path.setAttribute('d', roundedPath(pts, bendRadius));
    path.setAttribute('fill', 'none');
    path.setAttribute('stroke', colors[kind]);
    path.setAttribute('stroke-width', e.width || '1.7');
    if (e.dashed) path.setAttribute('stroke-dasharray', '6 4');
    path.setAttribute('marker-end', `url(#arrow-${kind})`);
    svg.appendChild(path);
  }

  // Pass 4: Smart candidate-slot label placement (avoids borders, nodes, other labels, and other edges!)
  const placedLabels = [];
  function labelPenalty(lx, ly, lw, lh, ownKey) {
    const x1 = lx - lw / 2, y1 = ly - lh / 2, x2 = lx + lw / 2, y2 = ly + lh / 2;
    let pen = 0;
    if (x1 < 4 || y1 < 4 || x2 > cr.width - 4) pen += 1000;
    for (const nb of nodeBoxes) {
      if (x1 < nb.x + nb.w + 2 && nb.x - 2 < x2 && y1 < nb.y + nb.h + 2 && nb.y - 2 < y2) pen += 500;
    }
    for (const gb of groupBoxes) {
      const ho = x1 < gb.x + gb.w && x2 > gb.x;
      const vo = y1 < gb.y + gb.h && y2 > gb.y;
      if (ho && ((y1 < gb.y + 4 && y2 > gb.y - 4) || (y1 < gb.y + gb.h + 4 && y2 > gb.y + gb.h - 4))) pen += 400;
      if (vo && ((x1 < gb.x + 4 && x2 > gb.x - 4) || (x1 < gb.x + gb.w + 4 && x2 > gb.x + gb.w - 4))) pen += 400;
    }
    for (const ol of placedLabels) {
      if (x1 < ol.x2 + 2 && ol.x1 - 2 < x2 && y1 < ol.y2 + 2 && ol.y1 - 2 < y2) pen += 300;
    }
    for (const pl of allPolylines) {
      if (`${pl.from}->${pl.to}` === ownKey) continue;
      for (let i = 0; i < pl.pts.length - 1; i++) {
        const [ax, ay] = pl.pts[i], [bx, by] = pl.pts[i + 1];
        if (Math.abs(ax - bx) < 1 && ax > x1 - 1 && ax < x2 + 1 && Math.min(ay, by) < y2 && Math.max(ay, by) > y1) pen += 200;
        if (Math.abs(ay - by) < 1 && ay > y1 - 1 && ay < y2 + 1 && Math.min(ax, bx) < x2 && Math.max(ax, bx) > x1) pen += 200;
      }
    }
    return pen;
  }

  for (const item of prepared) {
    const { e, p0, p1, ga, gb, pts } = item;
    if (!e.label) continue;
    const lbl = document.createElement('div');
    lbl.className = 'edge-label-box';
    lbl.textContent = e.label;
    lbl.style.left = '-9999px';
    lbl.style.top = '-9999px';
    canvas.appendChild(lbl);
    const lr = lbl.getBoundingClientRect();
    const lw = lr.width, lh = lr.height;

    const cands = [];
    // Preferred corridor midpoint for straight vertical cross-group edges
    if (pts.length === 2 && Math.abs(p0[0] - p1[0]) < 2 && ga && gb && ga !== gb) {
      const topG = ga.y < gb.y ? ga : gb;
      const botG = ga.y < gb.y ? gb : ga;
      if (botG.y > topG.y + topG.h + 16) cands.push([p0[0], (topG.y + topG.h + botG.y) / 2]);
    }
    // Sort segments longest-first and sample mid + shifted positions
    const segList = [];
    for (let i = 0; i < pts.length - 1; i++) {
      const len = Math.hypot(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]);
      segList.push({ i, len, a: pts[i], b: pts[i + 1] });
    }
    segList.sort((u, v) => v.len - u.len);
    const lp = e.labelPos;
    const isObjLp = lp && typeof lp === 'object';
    const ratios = typeof lp === 'number' ? [lp]
      : (isObjLp && typeof lp.t === 'number' ? [lp.t] : [0.5, 0.35, 0.65, 0.25, 0.75]);
    const lpDx = (isObjLp && typeof lp.dx === 'number') ? lp.dx : 0;
    const lpDy = (isObjLp && typeof lp.dy === 'number') ? lp.dy : 0;
    const orderedSegs = (isObjLp && typeof lp.seg === 'number' && segList.find(s => s.i === lp.seg))
      ? [segList.find(s => s.i === lp.seg), ...segList.filter(s => s.i !== lp.seg)]
      : segList;
    for (const seg of orderedSegs) {
      if (seg.len < 24) continue;
      for (const t of ratios) {
        cands.push([seg.a[0] + (seg.b[0] - seg.a[0]) * t + lpDx, seg.a[1] + (seg.b[1] - seg.a[1]) * t + lpDy]);
      }
    }
    if (!cands.length) cands.push([(p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2]);

    const ownKey = `${e.from}->${e.to}`;
    let best = cands[0], bestPen = Infinity;
    for (const [cx, cy] of cands) {
      const pen = labelPenalty(cx, cy, lw, lh, ownKey);
      if (pen < bestPen) { bestPen = pen; best = [cx, cy]; }
      if (pen === 0) break;
    }
    lbl.style.left = `${best[0].toFixed(1)}px`;
    lbl.style.top = `${best[1].toFixed(1)}px`;
    lbl.dataset.edgeKey = ownKey;
    placedLabels.push({ x1: best[0] - lw / 2, y1: best[1] - lh / 2, x2: best[0] + lw / 2, y2: best[1] + lh / 2 });
  }

  // === Auto-fit Canvas Height ===
  const footerEl = canvas.querySelector('.footer');
  let maxEdgeY = 0;
  for (const pl of allPolylines) {
    for (const [, py] of pl.pts) maxEdgeY = Math.max(maxEdgeY, py);
  }
  const labelElsAll = Array.from(canvas.querySelectorAll('.edge-label-box'));
  for (const le of labelElsAll) {
    const r = le.getBoundingClientRect();
    maxEdgeY = Math.max(maxEdgeY, r.bottom - cr.top);
  }
  if (footerEl && maxEdgeY > 0) {
    const fr = footerEl.getBoundingClientRect();
    const fTop = fr.top - cr.top;
    if (fTop < maxEdgeY + 20) {
      footerEl.style.marginTop = `${Math.ceil((maxEdgeY + 26) - fTop + parseFloat(getComputedStyle(footerEl).marginTop))}px`;
    }
  }
  canvas.style.minHeight = '0px';
  const realHeight = Math.ceil(Math.max(canvas.scrollHeight, maxEdgeY + 32));
  canvas.style.height = `${realHeight}px`;
  cr = canvas.getBoundingClientRect();

  // === Runtime Pixel-Level Geometry Audit (with exact pixel coords & deltas!) ===
