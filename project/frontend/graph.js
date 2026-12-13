/**
 * Tiện ích xử lý đồ thị trạng thái Mealy Machine và render SVG thuần.
 */

const SVG_NS = "http://www.w3.org/2000/svg";

const SHORT_OUTPUT_LABELS = {
  COIN_ACCEPTED: "Nhận xu",
  MAX_BALANCE_EXCEEDED: "Vượt trần",
  DISPENSE: "Nhả hàng",
  INSUFFICIENT_FUNDS: "Thiếu tiền",
  OUT_OF_STOCK: "Hết hàng",
  REFUNDED: "Hoàn tiền",
  NO_BALANCE_TO_REFUND: "0đ",
};

/**
 * Chuẩn hóa chuỗi ký hiệu đầu vào nhập từ Tab 6.
 */
export function parseSequenceInput(rawText) {
  if (!rawText || typeof rawText !== "string") {
    return [];
  }
  return rawText
    .split(/[\s,;]+/)
    .map((token) => token.trim().toUpperCase())
    .filter(Boolean);
}

/**
 * Sắp xếp các trạng thái theo đường elip theo chiều kim đồng hồ, bắt đầu từ góc trên bên trái.
 */
export function computeNodePositions(states, width = 620, height = 380) {
  const positions = {};
  const count = states.length;
  if (count === 0) return positions;

  const cx = width / 2;
  const cy = height / 2;
  const rx = Math.max(80, width / 2 - 76);
  const ry = Math.max(60, height / 2 - 66);

  if (count === 1) {
    positions[states[0]] = { x: cx, y: cy, index: 0 };
    return positions;
  }

  for (let i = 0; i < count; i++) {
    const angle = -Math.PI * 0.75 + (2 * Math.PI * i) / count;
    positions[states[i]] = {
      x: Number((cx + rx * Math.cos(angle)).toFixed(2)),
      y: Number((cy + ry * Math.sin(angle)).toFixed(2)),
      index: i,
    };
  }
  return positions;
}

/**
 * Tính tọa độ vòng lặp tự thân sao cho mũi tên nằm ngoài vòng tròn đỉnh và nhãn không bị cắt khỏi viewBox.
 */
export function computeSelfLoopGeometry(p1, nodeRadius, width = 620, height = 380) {
  const vx = p1.x - width / 2;
  const vy = p1.y - height / 2;
  const vLen = Math.hypot(vx, vy) || 1;
  const ux = vx / vLen;
  const uy = vy / vLen;
  const baseAngle = Math.atan2(uy, ux);
  const spread = 0.45;

  const sX = p1.x + Math.cos(baseAngle - spread) * nodeRadius;
  const sY = p1.y + Math.sin(baseAngle - spread) * nodeRadius;
  const eX = p1.x + Math.cos(baseAngle + spread) * (nodeRadius + 4);
  const eY = p1.y + Math.sin(baseAngle + spread) * (nodeRadius + 4);
  const cX = p1.x + ux * (nodeRadius + 34);
  const cY = p1.y + uy * (nodeRadius + 34);

  const apexX = 0.25 * sX + 0.5 * cX + 0.25 * eX;
  const apexY = 0.25 * sY + 0.5 * cY + 0.25 * eY;
  const labelX = Math.min(width - 65, Math.max(65, apexX));
  const labelY = Math.min(height - 10, Math.max(16, apexY - 6));

  return { sX, sY, cX, cY, eX, eY, labelX, labelY };
}

/**
 * Lọc danh sách cung cần hiển thị theo chế độ gọn, theo ký hiệu hoặc toàn bộ.
 */
export function filterGraphEdges(tableData, mode = "compact", symbolFilter = "", lastStep = null) {
  if (!tableData || !Array.isArray(tableData.rows)) {
    return [];
  }

  const allEdges = [];
  for (const row of tableData.rows) {
    const from = row.state;
    const cells = row.cells || {};
    for (const [symbol, cell] of Object.entries(cells)) {
      const code = cell?.output?.code || "";
      const shortOut = SHORT_OUTPUT_LABELS[code] || code;
      const isLast = Boolean(
        lastStep && lastStep.prev_state === from && lastStep.symbol === symbol
      );
      allEdges.push({
        from,
        to: cell.next_state,
        symbol,
        code,
        label: `${symbol} / ${shortOut}`,
        isLast,
      });
    }
  }

  if (mode === "all") {
    return allEdges;
  }

  if (mode === "by_symbol") {
    return allEdges.filter((edge) => !symbolFilter || edge.symbol === symbolFilter);
  }

  // Chế độ gọn: cung xuất phát từ trạng thái hiện tại, xương sống nạp xu tiến và cung vừa đi qua
  const selected = [];
  const seen = new Set();
  const addEdge = (edge) => {
    const key = `${edge.from}|${edge.symbol}`;
    if (!seen.has(key)) {
      seen.add(key);
      selected.push(edge);
    }
  };

  for (const edge of allEdges) {
    const isFromCurrent = edge.from === tableData.current_state && edge.to !== edge.from;
    const isCoinBackbone = edge.symbol.startsWith("COIN_") && edge.code === "COIN_ACCEPTED";
    if (edge.isLast || isFromCurrent || isCoinBackbone) {
      addEdge(edge);
    }
  }
  return selected;
}

function svgEl(tag, attrs = {}, text = null) {
  const node = document.createElementNS(SVG_NS, tag);
  for (const [k, v] of Object.entries(attrs)) {
    node.setAttribute(k, String(v));
  }
  if (text !== null) {
    node.textContent = text;
  }
  return node;
}

function createArrowMarker(id, color) {
  const marker = svgEl("marker", {
    id,
    viewBox: "0 0 10 10",
    refX: "8",
    refY: "5",
    markerWidth: "6",
    markerHeight: "6",
    orient: "auto-start-reverse",
  });
  marker.appendChild(svgEl("path", { d: "M 0 1.5 L 9 5 L 0 8.5 z", fill: color }));
  return marker;
}

/**
 * Vẽ đồ thị trạng thái Mealy Machine lên phần tử SVG được truyền vào.
 */
export function renderStateGraph(svgElement, tableData, lastStep = null, options = {}) {
  if (!svgElement || !tableData || !Array.isArray(tableData.states)) {
    return;
  }

  const width = 620;
  const height = 380;
  svgElement.setAttribute("viewBox", `0 0 ${width} ${height}`);

  const mode = options.mode || "compact";
  const symbolFilter = options.symbolFilter || "";
  const states = tableData.states;
  const positions = computeNodePositions(states, width, height);
  const edges = filterGraphEdges(tableData, mode, symbolFilter, lastStep);
  const nodeRadius = states.length > 13 ? 16 : 21;

  const children = [];
  const defs = svgEl("defs");
  defs.appendChild(createArrowMarker("arrow-default", "#94a3b8"));
  defs.appendChild(createArrowMarker("arrow-last", "#ea580c"));
  defs.appendChild(createArrowMarker("arrow-start", "#0284c7"));
  children.push(defs);

  // Vẽ mũi tên start -> initial_state
  const startPos = positions[tableData.initial_state];
  if (startPos) {
    const sx = Math.max(10, startPos.x - nodeRadius - 28);
    const sy = Math.max(14, startPos.y - nodeRadius - 12);
    const dx = startPos.x - sx;
    const dy = startPos.y - sy;
    const len = Math.hypot(dx, dy) || 1;
    const ex = startPos.x - (dx / len) * (nodeRadius + 3);
    const ey = startPos.y - (dy / len) * (nodeRadius + 3);
    children.push(
      svgEl("line", {
        x1: sx,
        y1: sy,
        x2: ex,
        y2: ey,
        stroke: "#0284c7",
        "stroke-width": "2",
        "marker-end": "url(#arrow-start)",
      })
    );
    children.push(
      svgEl("text", { x: sx - 4, y: sy - 4, class: "svg-start-label" }, "start")
    );
  }

  // Đánh dấu thứ tự song song để tách các cung trùng cặp (from, to)
  const pairGroups = new Map();
  for (const edge of edges) {
    const k = `${edge.from}->${edge.to}`;
    if (!pairGroups.has(k)) pairGroups.set(k, []);
    pairGroups.get(k).push(edge);
  }

  // Sắp xếp để cung vừa chuyển (isLast) vẽ sau cùng nổi bật nhất
  const orderedEdges = [...edges].sort((a, b) => Number(a.isLast) - Number(b.isLast));

  for (const edge of orderedEdges) {
    const p1 = positions[edge.from];
    const p2 = positions[edge.to];
    if (!p1 || !p2) continue;

    const stroke = edge.isLast ? "#ea580c" : "#94a3b8";
    const strokeWidth = edge.isLast ? "2.6" : "1.2";
    const opacity = edge.isLast ? "1" : mode === "all" ? "0.4" : "0.75";
    const marker = edge.isLast ? "url(#arrow-last)" : "url(#arrow-default)";

    if (edge.from === edge.to) {
      const g = computeSelfLoopGeometry(p1, nodeRadius, width, height);

      children.push(
        svgEl("path", {
          d: `M ${g.sX.toFixed(1)} ${g.sY.toFixed(1)} Q ${g.cX.toFixed(1)} ${g.cY.toFixed(1)} ${g.eX.toFixed(1)} ${g.eY.toFixed(1)}`,
          fill: "none",
          stroke,
          "stroke-width": strokeWidth,
          opacity,
          "marker-end": marker,
        })
      );

      if (edge.isLast || mode === "by_symbol") {
        children.push(
          svgEl(
            "text",
            {
              x: g.labelX.toFixed(1),
              y: g.labelY.toFixed(1),
              "text-anchor": "middle",
              class: edge.isLast ? "svg-edge-label active" : "svg-edge-label",
            },
            edge.label
          )
        );
      }
      continue;
    }

    const group = pairGroups.get(`${edge.from}->${edge.to}`) || [edge];
    const idx = group.indexOf(edge);
    const dx = p2.x - p1.x;
    const dy = p2.y - p1.y;
    const dist = Math.hypot(dx, dy) || 1;
    const ux = dx / dist;
    const uy = dy / dist;
    const nx = -uy;
    const ny = ux;

    const curveOffset = 18 + idx * 14;
    const midX = (p1.x + p2.x) / 2 + nx * curveOffset;
    const midY = (p1.y + p2.y) / 2 + ny * curveOffset;

    const sx = p1.x + ux * nodeRadius;
    const sy = p1.y + uy * nodeRadius;
    const ex = p2.x - ux * (nodeRadius + 4);
    const ey = p2.y - uy * (nodeRadius + 4);

    children.push(
      svgEl("path", {
        d: `M ${sx.toFixed(1)} ${sy.toFixed(1)} Q ${midX.toFixed(1)} ${midY.toFixed(1)} ${ex.toFixed(1)} ${ey.toFixed(1)}`,
        fill: "none",
        stroke,
        "stroke-width": strokeWidth,
        opacity,
        "marker-end": marker,
      })
    );

    if (edge.isLast || mode === "by_symbol") {
      const lx = (sx + 2 * midX + ex) / 4;
      const ly = (sy + 2 * midY + ey) / 4;
      children.push(
        svgEl(
          "text",
          {
            x: lx.toFixed(1),
            y: (ly - 4).toFixed(1),
            "text-anchor": "middle",
            class: edge.isLast ? "svg-edge-label active" : "svg-edge-label",
          },
          edge.label
        )
      );
    }
  }

  // Vẽ các đỉnh trạng thái
  for (const state of states) {
    const pos = positions[state];
    const isCurrent = state === tableData.current_state;
    const isStart = state === tableData.initial_state;
    const group = svgEl("g", {
      class: isCurrent ? "svg-node current" : "svg-node",
    });

    group.appendChild(
      svgEl("circle", {
        cx: pos.x,
        cy: pos.y,
        r: nodeRadius,
        fill: isCurrent ? "#2563eb" : "#ffffff",
        stroke: isCurrent ? "#1d4ed8" : isStart ? "#0284c7" : "#475569",
        "stroke-width": isCurrent ? "3" : "2",
      })
    );
    group.appendChild(
      svgEl(
        "text",
        {
          x: pos.x,
          y: pos.y + 4,
          "text-anchor": "middle",
          fill: isCurrent ? "#ffffff" : "#0f172a",
          class: "svg-node-text",
        },
        state
      )
    );
    children.push(group);
  }

  svgElement.replaceChildren(...children);
}
