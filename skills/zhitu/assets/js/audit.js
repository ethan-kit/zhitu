  const runtimeIssues = [...earlyIssues];

  // 0. E-EDGE-NOT-RENDERED, E-ARROW-DIRECTION, E-ARROW-DETACHED
  if (allPolylines.length !== edges.length && !earlyIssues.some(i => i.code === 'E-EDGE-NOT-RENDERED' || i.code === 'E-SELF-LOOP')) {
    runtimeIssues.push({ severity: 'ERROR', code: 'E-EDGE-NOT-RENDERED', message: `Declared ${edges.length} edges but rendered ${allPolylines.length}.` });
  }
  for (const pl of allPolylines) {
    const endPt = pl.pts[pl.pts.length - 1];
    let prevPt = null;
    for (let k = pl.pts.length - 2; k >= 0; k--) {
      if (Math.hypot(endPt[0] - pl.pts[k][0], endPt[1] - pl.pts[k][1]) > 1) {
        prevPt = pl.pts[k];
        break;
      }
    }
    if (prevPt) {
      const dx = endPt[0] - prevPt[0], dy = endPt[1] - prevPt[1];
      const okDir =
        (pl.entry === 'left' && dx > 2 && Math.abs(dy) < 1) ||
        (pl.entry === 'right' && dx < -2 && Math.abs(dy) < 1) ||
        (pl.entry === 'top' && dy > 2 && Math.abs(dx) < 1) ||
        (pl.entry === 'bottom' && dy < -2 && Math.abs(dx) < 1);
      if (!okDir) {
        runtimeIssues.push({ severity: 'ERROR', code: 'E-ARROW-DIRECTION', message: `Edge '${pl.from}->${pl.to}' enters '${pl.entry}' side with wrong final vector (${dx.toFixed(0)},${dy.toFixed(0)}). Final segment must enter perpendicularly.` });
      }
    }
    const tb = pl.targetBox;
    if (tb) {
      let dist = 999, inSpan = false;
      if (pl.entry === 'left') { dist = Math.abs(endPt[0] - tb.x); inSpan = endPt[1] >= tb.y - 1 && endPt[1] <= tb.y + tb.h + 1; }
      else if (pl.entry === 'right') { dist = Math.abs(endPt[0] - (tb.x + tb.w)); inSpan = endPt[1] >= tb.y - 1 && endPt[1] <= tb.y + tb.h + 1; }
      else if (pl.entry === 'top') { dist = Math.abs(endPt[1] - tb.y); inSpan = endPt[0] >= tb.x - 1 && endPt[0] <= tb.x + tb.w + 1; }
      else if (pl.entry === 'bottom') { dist = Math.abs(endPt[1] - (tb.y + tb.h)); inSpan = endPt[0] >= tb.x - 1 && endPt[0] <= tb.x + tb.w + 1; }
      if (dist > 2 || !inSpan) {
        runtimeIssues.push({ severity: 'ERROR', code: 'E-ARROW-DETACHED', message: `Edge '${pl.from}->${pl.to}' arrow endpoint (${endPt[0].toFixed(0)},${endPt[1].toFixed(0)}) detached from '${pl.to}' ${pl.entry} border (dist=${dist.toFixed(1)}px).` });
      }
    }
  }

  // 1. E-BROKEN-IMG
  for (const img of canvas.querySelectorAll('img')) {
    if (!img.complete || img.naturalWidth === 0) {
      runtimeIssues.push({ severity: 'ERROR', code: 'E-BROKEN-IMG', message: `Image '${img.alt || img.src.slice(0, 32)}' failed to load (naturalWidth=0).` });
    }
  }

  // 2. E-NODE-OVERLAP
  for (let i = 0; i < nodeBoxes.length; i++) {
    for (let j = i + 1; j < nodeBoxes.length; j++) {
      const A = nodeBoxes[i], B = nodeBoxes[j];
      const ox = Math.min(A.x + A.w, B.x + B.w) - Math.max(A.x, B.x);
      const oy = Math.min(A.y + A.h, B.y + B.h) - Math.max(A.y, B.y);
      if (ox > 1 && oy > 1) {
        runtimeIssues.push({ severity: 'ERROR', code: 'E-NODE-OVERLAP', message: `Nodes '${A.id}' and '${B.id}' overlap by ${ox.toFixed(0)}x${oy.toFixed(0)}px.` });
      }
    }
  }

  // 3. E-CANVAS-CLIP (edges + nodes)
  for (const nb of nodeBoxes) {
    if (nb.x < 2 || nb.y < 2 || nb.x + nb.w > cr.width - 2 || nb.y + nb.h > realHeight - 2) {
      runtimeIssues.push({ severity: 'ERROR', code: 'E-CANVAS-CLIP', message: `Node '${nb.id}' (${nb.x.toFixed(0)}..${(nb.x+nb.w).toFixed(0)}, ${nb.y.toFixed(0)}..${(nb.y+nb.h).toFixed(0)}) exceeds canvas (${cr.width.toFixed(0)}x${realHeight}).` });
    }
  }
  for (const pl of allPolylines) {
    for (const [px, py] of pl.pts) {
      if (px < 4 || py < 4 || px > cr.width - 4 || py > realHeight - 4) {
        runtimeIssues.push({ severity: 'ERROR', code: 'E-CANVAS-CLIP', message: `Edge '${pl.from}->${pl.to}' point (${px.toFixed(0)},${py.toFixed(0)}) exceeds canvas (${cr.width.toFixed(0)}x${realHeight}).` });
        break;
      }
    }
  }

  // 4. E-STACKED-EDGES
  const segs = [];
  for (const pl of allPolylines) {
    for (let i = 0; i < pl.pts.length - 1; i++) {
      const [x1, y1] = pl.pts[i], [x2, y2] = pl.pts[i + 1];
      if (Math.hypot(x2 - x1, y2 - y1) > 4) segs.push({ key: `${pl.from}->${pl.to}`, x1, y1, x2, y2 });
    }
  }
  for (let i = 0; i < segs.length; i++) {
    for (let j = i + 1; j < segs.length; j++) {
      const s1 = segs[i], s2 = segs[j];
      if (s1.key === s2.key) continue;
      if (Math.abs(s1.x1 - s1.x2) < 1 && Math.abs(s2.x1 - s2.x2) < 1 && Math.abs(s1.x1 - s2.x1) < 3) {
        const ov = Math.min(Math.max(s1.y1, s1.y2), Math.max(s2.y1, s2.y2)) - Math.max(Math.min(s1.y1, s1.y2), Math.min(s2.y1, s2.y2));
        if (ov > 10) runtimeIssues.push({ severity: 'ERROR', code: 'E-STACKED-EDGES', message: `Edges '${s1.key}' and '${s2.key}' stack vertically at x=${s1.x1.toFixed(0)} (${ov.toFixed(0)}px).` });
      }
      if (Math.abs(s1.y1 - s1.y2) < 1 && Math.abs(s2.y1 - s2.y2) < 1 && Math.abs(s1.y1 - s2.y1) < 3) {
        const ov = Math.min(Math.max(s1.x1, s1.x2), Math.max(s2.x1, s2.x2)) - Math.max(Math.min(s1.x1, s1.x2), Math.min(s2.x1, s2.x2));
        if (ov > 10) runtimeIssues.push({ severity: 'ERROR', code: 'E-STACKED-EDGES', message: `Edges '${s1.key}' and '${s2.key}' stack horizontally at y=${s1.y1.toFixed(0)} (${ov.toFixed(0)}px).` });
      }
    }
  }

  // 5. E-NON-ORTHOGONAL-EDGE & E-EDGE-THROUGH-CARD (including back-entry through start/end cards)
  for (const pl of allPolylines) {
    for (let i = 0; i < pl.pts.length - 1; i++) {
      const [x1, y1] = pl.pts[i], [x2, y2] = pl.pts[i + 1];
      if (Math.abs(x1 - x2) > 2 && Math.abs(y1 - y2) > 2) {
        runtimeIssues.push({ severity: 'ERROR', code: 'E-NON-ORTHOGONAL-EDGE', message: `Edge '${pl.from}->${pl.to}' has diagonal segment (${x1.toFixed(0)},${y1.toFixed(0)})->(${x2.toFixed(0)},${y2.toFixed(0)}). Use orthogonal route/bottom-loop instead of diagonal points.` });
        continue;
      }
      const minX = Math.min(x1, x2), maxX = Math.max(x1, x2), minY = Math.min(y1, y2), maxY = Math.max(y1, y2);
      for (const nb of nodeBoxes) {
        const isEnd = (nb.id === pl.from || nb.id === pl.to);
        const pad = isEnd ? 6 : 2;
        const sMinX = isEnd ? minX + 6 : minX;
        const sMaxX = isEnd ? maxX - 6 : maxX;
        const sMinY = isEnd ? minY + 6 : minY;
        const sMaxY = isEnd ? maxY - 6 : maxY;
        if (Math.abs(x1 - x2) < 1 && x1 > nb.x + pad && x1 < nb.x + nb.w - pad && sMinY < nb.y + nb.h - pad && sMaxY > nb.y + pad) {
          runtimeIssues.push({ severity: 'ERROR', code: 'E-EDGE-THROUGH-CARD', message: `Edge '${pl.from}->${pl.to}' passes vertically through '${nb.id}' at x=${x1.toFixed(0)}.` });
        }
        if (Math.abs(y1 - y2) < 1 && y1 > nb.y + pad && y1 < nb.y + nb.h - pad && sMinX < nb.x + nb.w - pad && sMaxX > nb.x + pad) {
          runtimeIssues.push({ severity: 'ERROR', code: 'E-EDGE-THROUGH-CARD', message: `Edge '${pl.from}->${pl.to}' passes horizontally through '${nb.id}' at y=${y1.toFixed(0)}.` });
        }
      }
    }
  }

  // 6. E-LABEL-ON-BORDER, E-LABEL-ON-CARD, E-LABEL-OVERLAP, E-EDGE-THROUGH-LABEL
  const labelBoxes = labelElsAll.map(le => {
    const r = le.getBoundingClientRect();
    return { x: r.left - cr.left, y: r.top - cr.top, w: r.width, h: r.height, txt: le.textContent, ownKey: le.dataset.edgeKey || '' };
  });
  for (let i = 0; i < labelBoxes.length; i++) {
    const lb = labelBoxes[i];
    if (lb.x < 2 || lb.y < 2 || lb.x + lb.w > cr.width - 2 || lb.y + lb.h > realHeight - 2) {
      runtimeIssues.push({ severity: 'ERROR', code: 'E-CANVAS-CLIP', message: `Edge label '${lb.txt}' at (${lb.x.toFixed(0)},${lb.y.toFixed(0)}) clipped at canvas edge.` });
    }
    for (let j = i + 1; j < labelBoxes.length; j++) {
      const lb2 = labelBoxes[j];
      const ox = Math.min(lb.x + lb.w, lb2.x + lb2.w) - Math.max(lb.x, lb2.x);
      const oy = Math.min(lb.y + lb.h, lb2.y + lb2.h) - Math.max(lb.y, lb2.y);
      if (ox > 0 && oy > 0) {
        runtimeIssues.push({ severity: 'ERROR', code: 'E-LABEL-OVERLAP', message: `Edge labels '${lb.txt}' and '${lb2.txt}' overlap by ${ox.toFixed(0)}x${oy.toFixed(0)}px.` });
      }
    }
    for (const nb of nodeBoxes) {
      const ox = Math.min(lb.x + lb.w, nb.x + nb.w) - Math.max(lb.x, nb.x);
      const oy = Math.min(lb.y + lb.h, nb.y + nb.h) - Math.max(lb.y, nb.y);
      if (ox > 1 && oy > 1) {
        runtimeIssues.push({ severity: 'ERROR', code: 'E-LABEL-ON-CARD', message: `Edge label '${lb.txt}' overlaps node '${nb.id}' by ${ox.toFixed(0)}x${oy.toFixed(0)}px.` });
      }
    }
    for (const gb of groupBoxes) {
      const horizOverlap = lb.x < gb.x + gb.w && lb.x + lb.w > gb.x;
      const vertOverlap = lb.y < gb.y + gb.h && lb.y + lb.h > gb.y;
      if (horizOverlap && ((lb.y < gb.y + 3 && lb.y + lb.h > gb.y - 3) || (lb.y < gb.y + gb.h + 3 && lb.y + lb.h > gb.y + gb.h - 3))) {
        runtimeIssues.push({ severity: 'ERROR', code: 'E-LABEL-ON-BORDER', message: `Edge label '${lb.txt}' (y=${lb.y.toFixed(0)}..${(lb.y+lb.h).toFixed(0)}) overlaps horizontal border of '${gb.id}'.` });
      }
      if (vertOverlap && ((lb.x < gb.x + 3 && lb.x + lb.w > gb.x - 3) || (lb.x < gb.x + gb.w + 3 && lb.x + lb.w > gb.x + gb.w - 3))) {
        runtimeIssues.push({ severity: 'ERROR', code: 'E-LABEL-ON-BORDER', message: `Edge label '${lb.txt}' (x=${lb.x.toFixed(0)}..${(lb.x+lb.w).toFixed(0)}) overlaps vertical border of '${gb.id}'.` });
      }
    }
    for (const s of segs) {
      if (s.key === lb.ownKey) continue;
      if (Math.abs(s.x1 - s.x2) < 1 && s.x1 > lb.x + 1 && s.x1 < lb.x + lb.w - 1 && Math.min(s.y1, s.y2) < lb.y + lb.h && Math.max(s.y1, s.y2) > lb.y) {
        runtimeIssues.push({ severity: 'ERROR', code: 'E-EDGE-THROUGH-LABEL', message: `Edge '${s.key}' passes through label '${lb.txt}' at x=${s.x1.toFixed(0)}.` });
      }
      if (Math.abs(s.y1 - s.y2) < 1 && s.y1 > lb.y + 1 && s.y1 < lb.y + lb.h - 1 && Math.min(s.x1, s.x2) < lb.x + lb.w && Math.max(s.x1, s.x2) > lb.x) {
        runtimeIssues.push({ severity: 'ERROR', code: 'E-EDGE-THROUGH-LABEL', message: `Edge '${s.key}' passes through label '${lb.txt}' at y=${s.y1.toFixed(0)}.` });
      }
    }
  }

  // 7. E-EDGE-THROUGH-TEXT
  const textBoxes = Array.from(canvas.querySelectorAll('.group-title, .group-meta')).map(el => {
    const r = el.getBoundingClientRect();
    return { txt: el.textContent.trim(), x: r.left - cr.left, y: r.top - cr.top, w: r.width, h: r.height };
  });
  for (const pl of allPolylines) {
    for (let i = 0; i < pl.pts.length - 1; i++) {
      const [x1, y1] = pl.pts[i], [x2, y2] = pl.pts[i + 1];
      const minX = Math.min(x1, x2), maxX = Math.max(x1, x2), minY = Math.min(y1, y2), maxY = Math.max(y1, y2);
      for (const tb of textBoxes) {
        if (!tb.txt || tb.w < 2) continue;
        if (Math.abs(x1 - x2) < 1 && x1 > tb.x && x1 < tb.x + tb.w && minY < tb.y + tb.h && maxY > tb.y) {
          runtimeIssues.push({ severity: 'ERROR', code: 'E-EDGE-THROUGH-TEXT', message: `Edge '${pl.from}->${pl.to}' crosses text '${tb.txt}'.` });
        }
        if (Math.abs(y1 - y2) < 1 && y1 > tb.y && y1 < tb.y + tb.h && minX < tb.x + tb.w && maxX > tb.x) {
          runtimeIssues.push({ severity: 'ERROR', code: 'E-EDGE-THROUGH-TEXT', message: `Edge '${pl.from}->${pl.to}' crosses text '${tb.txt}'.` });
        }
      }
    }
  }

  // 8. W-EDGE-CROSS
  for (let i = 0; i < segs.length; i++) {
    for (let j = i + 1; j < segs.length; j++) {
      const a = segs[i], b = segs[j];
      if (a.key === b.key) continue;
      const aVert = Math.abs(a.x1 - a.x2) < 1, bVert = Math.abs(b.x1 - b.x2) < 1;
      const aHoriz = Math.abs(a.y1 - a.y2) < 1, bHoriz = Math.abs(b.y1 - b.y2) < 1;
      if (aVert && bHoriz && a.x1 > Math.min(b.x1, b.x2) + 2 && a.x1 < Math.max(b.x1, b.x2) - 2 && b.y1 > Math.min(a.y1, a.y2) + 2 && b.y1 < Math.max(a.y1, a.y2) - 2) {
        runtimeIssues.push({ severity: 'WARN', code: 'W-EDGE-CROSS', message: `Edges '${a.key}' and '${b.key}' cross at (${a.x1.toFixed(0)},${b.y1.toFixed(0)}).` });
      } else if (aHoriz && bVert && b.x1 > Math.min(a.x1, a.x2) + 2 && b.x1 < Math.max(a.x1, a.x2) - 2 && a.y1 > Math.min(b.y1, b.y2) + 2 && a.y1 < Math.max(b.y1, b.y2) - 2) {
        runtimeIssues.push({ severity: 'WARN', code: 'W-EDGE-CROSS', message: `Edges '${a.key}' and '${b.key}' cross at (${b.x1.toFixed(0)},${a.y1.toFixed(0)}).` });
      }
    }
  }

  // 9. E-TEXT-OVERFLOW (comprehensive coverage across ALL text containers + chips!)
  for (const el of canvas.querySelectorAll('.card-title, .card-sub, .gantt-bar, .gantt-task, .gantt-phase, .ms-label, .group-title, .legend-item, .brand-chip')) {
    if (el.scrollWidth > el.clientWidth + 2) {
      runtimeIssues.push({ severity: 'ERROR', code: 'E-TEXT-OVERFLOW', message: `Overflow (${el.scrollWidth - el.clientWidth}px) in '.${el.className.split(' ')[0]}': '${el.textContent.trim().slice(0, 24)}'.` });
    }
  }

  // 10. E-GANTT-COL-MISMATCH (runtime task column alignment check; defaults to 6 cols when --gantt-cols omitted)
  for (const grid of canvas.querySelectorAll('.gantt-grid')) {
    if (grid.style.gridTemplateColumns) continue;
    const rawCols = parseInt(getComputedStyle(grid).getPropertyValue('--gantt-cols').trim(), 10);
    const colsVar = (!Number.isNaN(rawCols) && rawCols > 0) ? rawCols : 6;
    const firstHead = grid.querySelector('.gantt-head');
    const baseLeft = firstHead ? firstHead.getBoundingClientRect().left : null;
    if (baseLeft !== null) {
      for (const t of grid.querySelectorAll('.gantt-task')) {
        const dx = Math.abs(t.getBoundingClientRect().left - baseLeft);
        if (dx > 4) {
          runtimeIssues.push({ severity: 'ERROR', code: 'E-GANTT-COL-MISMATCH', message: `Gantt task '${t.textContent.trim().slice(0, 20)}' shifted into wrong column (dx=${dx.toFixed(0)}px, expected cols=${colsVar}). Check grid-column: span K cell counts.` });
        }
      }
    }
  }

  document.documentElement.setAttribute('data-zhitu-audited', '1');

  const metaScript = document.createElement('script');
  metaScript.type = 'application/json';
  metaScript.id = 'zhitu-runtime-meta';
  metaScript.textContent = JSON.stringify({
    width: Math.ceil(cr.width),
    height: realHeight,
    nodeCount: nodeBoxes.length,
    declaredEdges: edges.length,
    renderedEdges: allPolylines.length,
    nonce: document.documentElement.getAttribute('data-zhitu-nonce') || '',
  });
  document.body.appendChild(metaScript);

  const outScript = document.createElement('script');
  outScript.type = 'application/json';
  outScript.id = 'zhitu-runtime-audit';
  outScript.textContent = JSON.stringify(runtimeIssues);
  document.body.appendChild(outScript);
})();
