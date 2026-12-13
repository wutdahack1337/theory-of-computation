/** Tiện ích xử lý đồ thị trạng thái Mealy Machine và render SVG thuần. */

const SVG_NS = "http://www.w3.org/2000/svg";
const SHORT_LABELS = {
  COIN_ACCEPTED: "Nhận xu", MAX_BALANCE_EXCEEDED: "Vượt trần", DISPENSE: "Nhả hàng",
  INSUFFICIENT_FUNDS: "Thiếu tiền", OUT_OF_STOCK: "Hết hàng", REFUNDED: "Hoàn tiền", NO_BALANCE_TO_REFUND: "0đ",
};

/** Chuẩn hóa chuỗi ký hiệu đầu vào nhập từ Tab 6. */
export function parseSequenceInput(rawText) {
  return typeof rawText === "string" ? rawText.split(/[\s,;]+/).map((t) => t.trim().toUpperCase()).filter(Boolean) : [];
}

/** Sắp xếp các trạng thái theo đường elip theo chiều kim đồng hồ, bắt đầu từ góc trên bên trái. */
export function computeNodePositions(states, width = 620, height = 380) {
  const pos = {}, n = states.length;
  if (!n) return pos;
  const cx = width / 2, cy = height / 2;
  if (n === 1) return { [states[0]]: { x: cx, y: cy, index: 0 } };
  const rx = Math.max(80, cx - 76), ry = Math.max(60, cy - 66);
  for (let i = 0; i < n; i++) {
    const a = -Math.PI * 0.75 + (2 * Math.PI * i) / n;
    pos[states[i]] = { x: Number((cx + rx * Math.cos(a)).toFixed(2)), y: Number((cy + ry * Math.sin(a)).toFixed(2)), index: i };
  }
  return pos;
}

/** Tính tọa độ vòng lặp tự thân sao cho mũi tên nằm ngoài vòng tròn đỉnh và nhãn nằm trong viewBox. */
export function computeSelfLoopGeometry(p1, r, width = 620, height = 380) {
  const vx = p1.x - width / 2, vy = p1.y - height / 2, len = Math.hypot(vx, vy) || 1;
  const ux = vx / len, uy = vy / len, base = Math.atan2(uy, ux), sp = 0.45;
  const sX = p1.x + Math.cos(base - sp) * r, sY = p1.y + Math.sin(base - sp) * r;
  const eX = p1.x + Math.cos(base + sp) * (r + 4), eY = p1.y + Math.sin(base + sp) * (r + 4);
  const cX = p1.x + ux * (r + 34), cY = p1.y + uy * (r + 34);
  return {
    sX, sY, cX, cY, eX, eY,
    labelX: Math.min(width - 65, Math.max(65, 0.25 * sX + 0.5 * cX + 0.25 * eX)),
    labelY: Math.min(height - 10, Math.max(16, 0.25 * sY + 0.5 * cY + 0.25 * eY - 6)),
  };
}

/** Lọc danh sách cung cần hiển thị theo chế độ gọn, theo ký hiệu hoặc toàn bộ. */
export function filterGraphEdges(tableData, mode = "compact", symbolFilter = "", lastStep = null) {
  if (!Array.isArray(tableData?.rows)) return [];
  const all = [];
  for (const row of tableData.rows) {
    for (const [symbol, cell] of Object.entries(row.cells || {})) {
      const code = cell?.output?.code || "";
      all.push({
        from: row.state, to: cell.next_state, symbol, code,
        label: `${symbol} / ${SHORT_LABELS[code] || code}`,
        isLast: Boolean(lastStep && lastStep.prev_state === row.state && lastStep.symbol === symbol),
      });
    }
  }
  if (mode === "all") return all;
  if (mode === "by_symbol") return all.filter((e) => !symbolFilter || e.symbol === symbolFilter);

  const seen = new Set();
  return all.filter((e) => {
    const keep = e.isLast || (e.from === tableData.current_state && e.to !== e.from) || (e.symbol.startsWith("COIN_") && e.code === "COIN_ACCEPTED");
    const k = `${e.from}|${e.symbol}`;
    return keep && !seen.has(k) && seen.add(k);
  });
}

function svgEl(tag, attrs = {}, text = null) {
  const node = document.createElementNS(SVG_NS, tag);
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, String(v));
  if (text !== null) node.textContent = text;
  return node;
}

/** Vẽ đồ thị trạng thái Mealy Machine lên phần tử SVG được truyền vào. */
export function renderStateGraph(svgElement, tableData, lastStep = null, options = {}) {
  if (!svgElement || !Array.isArray(tableData?.states)) return;
  const W = 620, H = 380, mode = options.mode || "compact", states = tableData.states;
  svgElement.setAttribute("viewBox", `0 0 ${W} ${H}`);

  const pos = computeNodePositions(states, W, H);
  const edges = filterGraphEdges(tableData, mode, options.symbolFilter || "", lastStep);
  const r = states.length > 13 ? 16 : 21;

  const defs = svgEl("defs");
  for (const [id, fill] of [["arrow-default", "#94a3b8"], ["arrow-last", "#ea580c"], ["arrow-start", "#0284c7"]]) {
    const m = svgEl("marker", { id, viewBox: "0 0 10 10", refX: "8", refY: "5", markerWidth: "6", markerHeight: "6", orient: "auto-start-reverse" });
    m.appendChild(svgEl("path", { d: "M 0 1.5 L 9 5 L 0 8.5 z", fill }));
    defs.appendChild(m);
  }
  const children = [defs];

  const startPos = pos[tableData.initial_state];
  if (startPos) {
    const sx = Math.max(10, startPos.x - r - 28), sy = Math.max(14, startPos.y - r - 12);
    const dx = startPos.x - sx, dy = startPos.y - sy, len = Math.hypot(dx, dy) || 1;
    children.push(
      svgEl("line", { x1: sx, y1: sy, x2: startPos.x - (dx / len) * (r + 3), y2: startPos.y - (dy / len) * (r + 3), stroke: "#0284c7", "stroke-width": "2", "marker-end": "url(#arrow-start)" }),
      svgEl("text", { x: sx - 4, y: sy - 4, class: "svg-start-label" }, "start")
    );
  }

  const pairGroups = new Map();
  for (const e of edges) {
    const k = `${e.from}->${e.to}`;
    if (!pairGroups.has(k)) pairGroups.set(k, []);
    pairGroups.get(k).push(e);
  }

  for (const e of [...edges].sort((a, b) => Number(a.isLast) - Number(b.isLast))) {
    const p1 = pos[e.from], p2 = pos[e.to];
    if (!p1 || !p2) continue;

    let d, lx, ly;
    if (e.from === e.to) {
      const g = computeSelfLoopGeometry(p1, r, W, H);
      d = `M ${g.sX.toFixed(1)} ${g.sY.toFixed(1)} Q ${g.cX.toFixed(1)} ${g.cY.toFixed(1)} ${g.eX.toFixed(1)} ${g.eY.toFixed(1)}`;
      lx = g.labelX; ly = g.labelY;
    } else {
      const idx = (pairGroups.get(`${e.from}->${e.to}`) || [e]).indexOf(e);
      const dx = p2.x - p1.x, dy = p2.y - p1.y, dist = Math.hypot(dx, dy) || 1;
      const ux = dx / dist, uy = dy / dist, off = 18 + idx * 14;
      const mx = (p1.x + p2.x) / 2 - uy * off, my = (p1.y + p2.y) / 2 + ux * off;
      const sx = p1.x + ux * r, sy = p1.y + uy * r, ex = p2.x - ux * (r + 4), ey = p2.y - uy * (r + 4);
      d = `M ${sx.toFixed(1)} ${sy.toFixed(1)} Q ${mx.toFixed(1)} ${my.toFixed(1)} ${ex.toFixed(1)} ${ey.toFixed(1)}`;
      lx = (sx + 2 * mx + ex) / 4; ly = (sy + 2 * my + ey) / 4 - 4;
    }

    children.push(svgEl("path", {
      d, fill: "none", stroke: e.isLast ? "#ea580c" : "#94a3b8",
      "stroke-width": e.isLast ? "2.6" : "1.2",
      opacity: e.isLast ? "1" : mode === "all" ? "0.4" : "0.75",
      "marker-end": e.isLast ? "url(#arrow-last)" : "url(#arrow-default)",
    }));
    if (e.isLast || mode === "by_symbol") {
      children.push(svgEl("text", { x: lx.toFixed(1), y: ly.toFixed(1), "text-anchor": "middle", class: e.isLast ? "svg-edge-label active" : "svg-edge-label" }, e.label));
    }
  }

  for (const s of states) {
    const p = pos[s], cur = s === tableData.current_state, start = s === tableData.initial_state;
    const g = svgEl("g", { class: cur ? "svg-node current" : "svg-node" });
    g.appendChild(svgEl("circle", { cx: p.x, cy: p.y, r, fill: cur ? "#2563eb" : "#fff", stroke: cur ? "#1d4ed8" : start ? "#0284c7" : "#475569", "stroke-width": cur ? "3" : "2" }));
    g.appendChild(svgEl("text", { x: p.x, y: p.y + 4, "text-anchor": "middle", fill: cur ? "#fff" : "#0f172a", class: "svg-node-text" }, s));
    children.push(g);
  }
  svgElement.replaceChildren(...children);
}
