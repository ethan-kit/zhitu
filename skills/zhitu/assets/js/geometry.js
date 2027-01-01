// Pure geometry helpers: no DOM access. Inlined by scripts/build.py; tested by tests/test_geometry.js.
  function port(b, side, off = 0.5) {
    const c = Math.max(0.08, Math.min(0.92, Number(off)));
    if (side === 'top') return [b.x + b.w * c, b.y];
    if (side === 'bottom') return [b.x + b.w * c, b.y + b.h];
    if (side === 'left') return [b.x, b.y + b.h * c];
    return [b.x + b.w, b.y + b.h * c];
  }
  function inferSides(a, b, ga, gb) {
    if (ga && gb && ga !== gb) {
      if (ga.x + ga.w <= gb.x + 4) return ['right', 'left'];
      if (gb.x + gb.w <= ga.x + 4) return ['left', 'right'];
      if (ga.y + ga.h <= gb.y + 4) return ['bottom', 'top'];
      if (gb.y + gb.h <= ga.y + 4) return ['top', 'bottom'];
    }
    const dx = (b.x + b.w / 2) - (a.x + a.w / 2);
    const dy = (b.y + b.h / 2) - (a.y + a.h / 2);
    if (Math.abs(dx) >= Math.abs(dy)) return dx >= 0 ? ['right', 'left'] : ['left', 'right'];
    return dy >= 0 ? ['bottom', 'top'] : ['top', 'bottom'];
  }
  function roundedPath(pts, radius) {
    if (pts.length < 2) return '';
    const p = [pts[0]];
    for (let i = 1; i < pts.length; i++) {
      if (Math.hypot(pts[i][0] - p[p.length - 1][0], pts[i][1] - p[p.length - 1][1]) > 0.5) p.push(pts[i]);
    }
    let d = `M ${p[0][0].toFixed(1)} ${p[0][1].toFixed(1)}`;
    for (let i = 1; i < p.length - 1; i++) {
      const prev = p[i - 1], cur = p[i], next = p[i + 1];
      const v1x = cur[0] - prev[0], v1y = cur[1] - prev[1];
      const v2x = next[0] - cur[0], v2y = next[1] - cur[1];
      const l1 = Math.hypot(v1x, v1y), l2 = Math.hypot(v2x, v2y);
      const r = Math.min(radius, l1 / 2, l2 / 2);
      const p1x = cur[0] - (v1x / l1) * r, p1y = cur[1] - (v1y / l1) * r;
      const p2x = cur[0] + (v2x / l2) * r, p2y = cur[1] + (v2y / l2) * r;
      d += ` L ${p1x.toFixed(1)} ${p1y.toFixed(1)} Q ${cur[0].toFixed(1)} ${cur[1].toFixed(1)} ${p2x.toFixed(1)} ${p2y.toFixed(1)}`;
    }
    const last = p[p.length - 1];
    return d + ` L ${last[0].toFixed(1)} ${last[1].toFixed(1)}`;
  }
  function stepOut(pt, side, d) {
    if (side === 'left') return [pt[0] - d, pt[1]];
    if (side === 'right') return [pt[0] + d, pt[1]];
    if (side === 'top') return [pt[0], pt[1] - d];
    return [pt[0], pt[1] + d];
  }
  function pruneBacktracks(rawPts) {
    let pts = [];
    for (const pt of rawPts) {
      if (!pts.length || Math.hypot(pt[0] - pts[pts.length - 1][0], pt[1] - pts[pts.length - 1][1]) > 0.5) {
        pts.push([pt[0], pt[1]]);
      }
    }
    let changed = true;
    while (changed && pts.length >= 3) {
      changed = false;
      for (let i = 1; i < pts.length - 1; i++) {
        const a = pts[i - 1], b = pts[i], c = pts[i + 1];
        const sameX = Math.abs(a[0] - b[0]) < 1 && Math.abs(b[0] - c[0]) < 1;
        const sameY = Math.abs(a[1] - b[1]) < 1 && Math.abs(b[1] - c[1]) < 1;
        if (sameX || sameY) {
          pts.splice(i, 1);
          changed = true;
          break;
        }
      }
    }
    return pts;
  }
  function segHitsBoxes(boxes, x1, y1, x2, y2, skipFrom, skipTo) {
    const minX = Math.min(x1, x2), maxX = Math.max(x1, x2);
    const minY = Math.min(y1, y2), maxY = Math.max(y1, y2);
    for (const nb of boxes) {
      if (nb.id === skipFrom || nb.id === skipTo) continue;
      if (Math.abs(x1 - x2) < 1 && x1 > nb.x - 2 && x1 < nb.x + nb.w + 2 && minY < nb.y + nb.h + 2 && maxY > nb.y - 2) return true;
      if (Math.abs(y1 - y2) < 1 && y1 > nb.y - 2 && y1 < nb.y + nb.h + 2 && minX < nb.x + nb.w + 2 && maxX > nb.x - 2) return true;
    }
    return false;
  }
