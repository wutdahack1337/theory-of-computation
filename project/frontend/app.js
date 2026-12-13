/**
 * Bộ điều khiển giao diện 7 tab cho Máy bán hàng tự động (Mealy Machine).
 */

import {
  fetchScenarios,
  fetchState,
  fetchTable,
  postClearLog,
  postLoadScenario,
  postReset,
  postRestock,
  postRunSequence,
  postStep,
  putConfig,
} from "./api.js";
import { parseSequenceInput, renderStateGraph } from "./graph.js";

const ACCEPTED_CODES = new Set(["COIN_ACCEPTED", "DISPENSE", "REFUNDED"]);

const OUTPUT_SHORT_NAMES = {
  COIN_ACCEPTED: "Nhận xu",
  MAX_BALANCE_EXCEEDED: "Vượt trần",
  DISPENSE: "Nhả hàng",
  INSUFFICIENT_FUNDS: "Thiếu tiền",
  OUT_OF_STOCK: "Hết hàng",
  REFUNDED: "Hoàn tiền",
  NO_BALANCE_TO_REFUND: "Số dư 0đ",
};

/**
 * Phân loại mã đầu ra lambda thành lớp CSS badge.
 */
export function classifyOutputCode(code) {
  if (code === "DISPENSE") return "ok";
  if (code === "COIN_ACCEPTED" || code === "REFUNDED") return "info";
  if (code === "INSUFFICIENT_FUNDS" || code === "NO_BALANCE_TO_REFUND") return "warn";
  return "error";
}

/**
 * Định dạng số tiền VND (ví dụ 15000 -> "15.000đ").
 */
export function formatVnd(amount) {
  const n = Math.trunc(Number(amount) || 0);
  const sign = n < 0 ? "-" : "";
  const absStr = String(Math.abs(n)).replace(/\B(?=(\d{3})+(?!\d))/g, ".");
  return `${sign}${absStr}đ`;
}

function parseStrictInt(raw, label) {
  if (raw === null || raw === undefined || typeof raw === "boolean") {
    throw new Error(`Giá trị ${label} phải là số nguyên hợp lệ.`);
  }
  if (typeof raw === "string" && raw.trim() === "") {
    throw new Error(`${label} không được để trống.`);
  }
  const num = Number(raw);
  if (!Number.isFinite(num) || !Number.isInteger(num)) {
    throw new Error(`${label} phải là số nguyên (không nhập số thập phân).`);
  }
  return num;
}

/**
 * Chuẩn hóa dữ liệu form Tab 3 thành payload JSON cho PUT /api/config.
 */
export function buildConfigPayload(formState) {
  return {
    max_balance: parseStrictInt(formState.max_balance, "Hạn mức tối đa"),
    denominations: (formState.denominations || []).map((d) => parseStrictInt(d, "Mệnh giá")),
    products: (formState.products || []).map((p) => {
      const name = String(p.name ?? "").trim();
      return {
        code: String(p.code).trim().toUpperCase(),
        name,
        price: parseStrictInt(p.price, `Giá của ${name || p.code}`),
        stock: parseStrictInt(p.stock, `Tồn kho của ${name || p.code}`),
        enabled: Boolean(p.enabled),
      };
    }),
  };
}

/**
 * Tính thời gian trễ (ms) cho mỗi bước tự động chạy từ tốc độ gốc 2000ms.
 */
export function computeStepDelayMs(speed = 1) {
  const factor = Number(speed);
  if (!Number.isFinite(factor) || factor <= 0) return 2000;
  return Math.round(2000 / factor);
}

/**
 * Thống kê kết quả chuỗi bước chạy cho Tab 5.
 */
export function summarizeSequenceSteps(steps) {
  let accepted = 0;
  for (const step of steps) {
    if (ACCEPTED_CODES.has(step?.output?.code)) {
      accepted += 1;
    }
  }
  return {
    total: steps.length,
    accepted,
    warnings: steps.length - accepted,
  };
}

// =====================================================================
// Trạng thái & DOM helpers (chỉ chạy trong trình duyệt)
// =====================================================================

const ui = {
  activeTab: "1",
  state: null,
  table: null,
  scenarios: [],
  tableGroupFilter: "all",
  graphMode: "compact",
  graphSymbolFilter: "",
  tab6: { queue: [], index: 0, steps: [] },
  tab7: {
    selectedId: "",
    loadedId: "",
    index: 0,
    speed: 1,
    playing: false,
    timerId: null,
  },
};

function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v === null || v === undefined || v === false) continue;
    if (k === "className") {
      node.className = String(v);
    } else if (k.startsWith("on") && typeof v === "function") {
      node.addEventListener(k.slice(2).toLowerCase(), v);
    } else if (v === true) {
      node.setAttribute(k, "");
    } else {
      node.setAttribute(k, String(v));
    }
  }
  for (const child of children) {
    if (child === null || child === undefined) continue;
    if (typeof child === "string" || typeof child === "number") {
      node.appendChild(document.createTextNode(String(child)));
    } else {
      node.appendChild(child);
    }
  }
  return node;
}

function showError(msg) {
  const box = document.getElementById("global-error");
  if (!box) return;
  if (!msg) {
    box.classList.add("hidden");
    box.textContent = "";
  } else {
    box.textContent = msg;
    box.classList.remove("hidden");
  }
}

function setBackendStatus(online) {
  const pill = document.getElementById("backend-status");
  if (!pill) return;
  pill.textContent = online ? "Backend: Đã kết nối" : "Backend: Mất kết nối";
  pill.className = `status-pill ${online ? "online" : "offline"}`;
}

async function syncFromBackend() {
  try {
    const [stateData, tableData] = await Promise.all([fetchState(), fetchTable()]);
    ui.state = stateData;
    ui.table = tableData;
    setBackendStatus(true);
    showError("");
    renderAll();
  } catch (err) {
    setBackendStatus(false);
    showError(`Không thể kết nối backend: ${err.message}`);
  }
}

async function runAction(fn) {
  try {
    showError("");
    await fn();
    await syncFromBackend();
  } catch (err) {
    showError(err.message);
  }
}

function setActiveTab(tabId) {
  if (String(tabId) !== "7") {
    stopScenarioAutoplay(false);
  }
  ui.activeTab = String(tabId);
  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.tab === ui.activeTab);
  });
  document.querySelectorAll(".tab-panel").forEach((panel) => {
    panel.classList.toggle("active", panel.id === `tab-${ui.activeTab}`);
  });

  const ws = document.getElementById("workspace");
  const panel5 = document.getElementById("panel-5");
  const isSplit = ui.activeTab === "2" || ui.activeTab === "6" || ui.activeTab === "7";

  ws.classList.toggle("split-layout", isSplit);
  ws.classList.remove("full-panel-5");
  panel5.classList.toggle("hidden", !isSplit);

  renderPanel5();
}

function renderHeader() {
  const pill = document.getElementById("header-state-pill");
  if (!pill || !ui.state) return;
  pill.textContent = `q = ${ui.state.current_state} | Số dư: ${formatVnd(ui.state.balance)}`;
}

// =====================================================================
// Tab 1: Giới thiệu ngắn gọn & hướng dẫn sử dụng
// =====================================================================
function renderTab1() {
  const container = document.getElementById("tab-1");
  if (!container) return;

  const intro = el(
    "div",
    { className: "card" },
    el("h2", {}, "1. Giới thiệu & Hướng dẫn sử dụng"),
    el(
      "p",
      {},
      "Ứng dụng mô phỏng Máy bán hàng tự động bằng mô hình Mealy Machine M = (Q, Σ, Ω, δ, λ, q₀) với kiến trúc tách biệt hoàn toàn giữa Backend (Python/FastAPI) và Frontend (Web App)."
    ),
    el(
      "ul",
      {},
      el("li", {}, "Tập trạng thái Q: các mức số dư hiện có trong máy (mặc định 0k, 10k, ..., 50k; q₀ = 0k)."),
      el("li", {}, "Bảng chữ cái vào Σ: các thao tác nạp tiền (COIN_10K, COIN_20K), mua hàng (BUY_*) và hoàn tiền (REFUND)."),
      el("li", {}, "Hàm chuyển δ(q, σ) và hàm xuất λ(q, σ): phụ thuộc đồng thời vào số dư hiện tại, giá món và tồn kho.")
    )
  );

  const guide = el(
    "div",
    { className: "card" },
    el("h3", {}, "Hướng dẫn sử dụng"),
    el(
      "ol",
      {},
      el("li", {}, "Tab 2 — Máy bán hàng: nạp xu, chọn mua nước (tiền thừa được giữ lại trong số dư để mua tiếp hoặc bấm REFUND để lấy lại)."),
      el("li", {}, "Tab 3 — Cấu hình: chỉnh hạn mức tối đa, mệnh giá nhận, giá/tồn kho/bật-tắt sản phẩm hoặc nạp thêm hàng."),
      el("li", {}, "Tab 4 — Bảng chuyển trạng thái: quan sát toàn bộ ma trận δ(q, σ) và đầu ra λ(q, σ), tô sáng hàng và ô vừa chạy."),
      el("li", {}, "Tab 5 — Kiểm thử chuỗi: nhập chuỗi đầu vào bất kỳ để chạy toàn bộ hoặc đi từng bước."),
      el("li", {}, "Tab 6 — Kịch bản mẫu: chạy nhanh các tình huống tiêu biểu (đủ tiền, dư tiền, thiếu tiền, hết hàng, vượt trần).")
    ),
    el(
      "p",
      { className: "notice-banner", style: "margin-top: 10px; margin-bottom: 0;" },
      "Đồ thị trạng thái & Nhật ký bước chạy luôn hiển thị song song bên cạnh ở các tab Máy bán hàng, Kiểm thử chuỗi và Kịch bản mẫu."
    )
  );

  container.replaceChildren(intro, guide);
}

// =====================================================================
// Tab 2: UI máy bán hàng có thể tương tác
// =====================================================================
function renderTab2() {
  const container = document.getElementById("tab-2");
  if (!container || !ui.state) return;

  const st = ui.state;
  const lastMsg = st.last_step
    ? st.last_step.output.message
    : "Chào mừng! Vui lòng nạp xu hoặc chọn sản phẩm.";
  const lastCode = st.last_step ? st.last_step.output.code : "INFO";

  const lcd = el(
    "div",
    { className: "vending-lcd" },
    el(
      "div",
      { className: "lcd-top" },
      el("span", {}, `TRẠNG THÁI: ${st.current_state}`),
      el("span", {}, `SỐ DƯ: ${formatVnd(st.balance)} / ${formatVnd(st.max_balance)}`)
    ),
    el("div", {}, `λ(q, σ): [${lastCode}] ${lastMsg}`)
  );

  const coinButtons = st.denominations.map((d) =>
    el(
      "button",
      {
        type: "button",
        className: "btn btn-primary",
        onClick: () => runAction(() => postStep(`COIN_${d / 1000}K`)),
      },
      `+ Nạp ${d / 1000}k`
    )
  );
  coinButtons.push(
    el(
      "button",
      {
        type: "button",
        className: "btn btn-warning",
        onClick: () => runAction(() => postStep("REFUND")),
      },
      "Hoàn tiền (REFUND)"
    )
  );

  const productCards = st.products.map((p) => {
    const out = p.stock === 0;
    const cardCls = `product-card${out ? " out-of-stock" : ""}`;
    const statusBadge = !p.enabled
      ? el("span", { className: "badge warn" }, "Đang tắt")
      : out
        ? el("span", { className: "badge error" }, "HẾT HÀNG")
        : el("span", { className: "badge ok" }, `Còn ${p.stock}`);

    return el(
      "div",
      { className: cardCls },
      el("strong", {}, p.name),
      el("div", { className: "product-price" }, formatVnd(p.price)),
      el("div", {}, statusBadge),
      el(
        "button",
        {
          type: "button",
          className: "btn btn-small btn-primary",
          disabled: !p.enabled,
          onClick: () => runAction(() => postStep(`BUY_${p.code}`)),
        },
        p.enabled ? `Mua (${p.code})` : "Ngưng bán"
      )
    );
  });

  let dispenserText = "Chưa có vật phẩm hoặc tiền hoàn trả ở khay nhận.";
  if (st.last_step) {
    const out = st.last_step.output;
    if (out.code === "DISPENSE") {
      dispenserText = `Đã nhận sản phẩm: ${out.dispensed_product}. Số dư giữ lại trong máy: ${formatVnd(out.remaining_balance)}.`;
    } else if (out.code === "REFUNDED") {
      dispenserText = `Khay tiền thối đã trả: ${formatVnd(out.refunded_amount)}.`;
    } else if (out.code === "MAX_BALANCE_EXCEEDED") {
      dispenserText = `Khay trả lại tờ vượt trần: ${formatVnd(out.rejected_coin)}.`;
    } else {
      dispenserText = out.message;
    }
  }

  const acc = st.accounting;
  const stats = el(
    "div",
    { className: "stats-row" },
    el("div", { className: "stat-tile" }, "Tổng đã nạp", el("strong", {}, formatVnd(acc.total_inserted))),
    el("div", { className: "stat-tile" }, "Doanh thu", el("strong", {}, formatVnd(acc.revenue))),
    el("div", { className: "stat-tile" }, "Đã hoàn lại", el("strong", {}, formatVnd(acc.total_refunded))),
    el("div", { className: "stat-tile" }, "Trả vượt trần", el("strong", {}, formatVnd(acc.total_rejected)))
  );

  const card = el(
    "div",
    { className: "card" },
    el("div", { className: "card-header" }, el("h2", {}, "2. Máy bán hàng tương tác")),
    lcd,
    el("div", { className: "coin-row" }, ...coinButtons),
    el("div", { className: "products-grid" }, ...productCards),
    el("div", { className: "dispenser-box" }, el("strong", {}, "Khay nhận hàng & tiền trả: "), dispenserText),
    stats
  );

  container.replaceChildren(card);
}

// =====================================================================
// Tab 3: Cấu hình & quản lý máy
// =====================================================================
function renderTab3() {
  const container = document.getElementById("tab-3");
  if (!container || !ui.state) return;

  const st = ui.state;
  const errorBanner = el("div", { id: "tab3-error", className: "alert-error hidden" });

  const maxBalanceInput = el("input", {
    type: "number",
    min: "20000",
    max: "100000",
    step: "10000",
    value: String(st.max_balance),
  });

  const denomBoxes = [10000, 20000, 50000].map((d) => {
    const cb = el("input", {
      type: "checkbox",
      value: String(d),
      checked: st.denominations.includes(d),
    });
    return {
      denom: d,
      checkbox: cb,
      label: el("label", { style: "margin-right: 12px;" }, cb, ` ${d / 1000}k`),
    };
  });

  const productInputs = st.products.map((p) => {
    const nameIn = el("input", { type: "text", value: p.name });
    const priceIn = el("input", { type: "number", min: "10000", step: "10000", value: String(p.price), style: "width:90px" });
    const stockIn = el("input", { type: "number", min: "0", step: "1", value: String(p.stock), style: "width:70px" });
    const enabledIn = el("input", { type: "checkbox", checked: p.enabled });
    const plusBtn = el(
      "button",
      {
        type: "button",
        className: "btn btn-small btn-secondary",
        onClick: () => runAction(() => postRestock(p.code, 5)),
      },
      "+5 kho"
    );

    const row = el(
      "tr",
      {},
      el("td", {}, el("strong", {}, p.code)),
      el("td", {}, nameIn),
      el("td", {}, priceIn),
      el("td", {}, stockIn),
      el("td", {}, enabledIn),
      el("td", {}, plusBtn)
    );
    return { code: p.code, nameIn, priceIn, stockIn, enabledIn, row };
  });

  const saveBtn = el(
    "button",
    {
      type: "button",
      className: "btn btn-primary",
      onClick: async () => {
        showError("");
        errorBanner.classList.add("hidden");
        try {
          const payload = buildConfigPayload({
            max_balance: maxBalanceInput.value,
            denominations: denomBoxes.filter((b) => b.checkbox.checked).map((b) => b.denom),
            products: productInputs.map((item) => ({
              code: item.code,
              name: item.nameIn.value,
              price: item.priceIn.value,
              stock: item.stockIn.value,
              enabled: item.enabledIn.checked,
            })),
          });
          await putConfig(payload);
          await syncFromBackend();
        } catch (err) {
          errorBanner.textContent = err.message;
          errorBanner.classList.remove("hidden");
        }
      },
    },
    "Lưu cấu hình (sinh lại δ, λ)"
  );

  const restockAllBtn = el(
    "button",
    {
      type: "button",
      className: "btn btn-secondary",
      onClick: () => runAction(() => postRestock("ALL", 5)),
    },
    "Nạp đầy kho (+5 tất cả)"
  );

  const factoryBtn = el(
    "button",
    {
      type: "button",
      className: "btn btn-warning",
      onClick: () => runAction(() => postReset(true)),
    },
    "Khôi phục mặc định"
  );

  const meta = st.automaton_meta;
  const card = el(
    "div",
    { className: "card" },
    el("div", { className: "card-header" }, el("h2", {}, "3. Cấu hình")),
    el(
      "p",
      { className: "notice-banner" },
      `Automat hiện tại: |Q| = ${meta.num_states} trạng thái, |Σ| = ${meta.num_inputs} đầu vào, tổng số chuyển trạng thái |Q × Σ| = ${meta.num_states * meta.num_inputs}. Lưu cấu hình mới sẽ đưa phiên về 0k và tái sinh Mealy Machine.`
    ),
    errorBanner,
    el(
      "div",
      { style: "margin-bottom: 12px; display: flex; flex-wrap: wrap; gap: 16px; align-items: center;" },
      el("label", {}, "Hạn mức tối đa (bội 10.000đ): ", maxBalanceInput),
      el("div", {}, el("strong", {}, "Mệnh giá nhận: "), ...denomBoxes.map((b) => b.label))
    ),
    el(
      "div",
      { className: "table-scroll", style: "margin-bottom: 12px;" },
      el(
        "table",
        { className: "data-table" },
        el(
          "thead",
          {},
          el(
            "tr",
            {},
            el("th", {}, "Mã"),
            el("th", {}, "Tên sản phẩm"),
            el("th", {}, "Giá (đ)"),
            el("th", {}, "Tồn kho"),
            el("th", {}, "Đang bán"),
            el("th", {}, "Nạp nhanh")
          )
        ),
        el("tbody", {}, ...productInputs.map((item) => item.row))
      )
    ),
    el("div", { className: "coin-row" }, saveBtn, restockAllBtn, factoryBtn)
  );

  container.replaceChildren(card);
}

// =====================================================================
// Tab 4: Bảng chuyển trạng thái
// =====================================================================
function renderTab4() {
  const container = document.getElementById("tab-4");
  if (!container || !ui.table || !ui.state) return;

  const tbl = ui.table;
  const lastStep = ui.state.last_step;
  const filteredAlphabet = tbl.alphabet.filter((sym) => {
    if (ui.tableGroupFilter === "coin") return sym.startsWith("COIN_");
    if (ui.tableGroupFilter === "buy") return sym.startsWith("BUY_");
    if (ui.tableGroupFilter === "refund") return sym === "REFUND";
    return true;
  });

  const filterSelect = el(
    "select",
    {
      value: ui.tableGroupFilter,
      onChange: (e) => {
        ui.tableGroupFilter = e.target.value;
        renderTab4();
      },
    },
    el("option", { value: "all", selected: ui.tableGroupFilter === "all" }, "Tất cả ký hiệu Σ"),
    el("option", { value: "coin", selected: ui.tableGroupFilter === "coin" }, "Chỉ nhóm Nạp xu"),
    el("option", { value: "buy", selected: ui.tableGroupFilter === "buy" }, "Chỉ nhóm Mua hàng"),
    el("option", { value: "refund", selected: ui.tableGroupFilter === "refund" }, "Chỉ Hoàn tiền")
  );

  const headRow = el(
    "tr",
    {},
    el("th", {}, "Trạng thái q"),
    ...filteredAlphabet.map((sym) => el("th", {}, sym))
  );

  const bodyRows = tbl.rows.map((row) => {
    const labelPrefix = row.is_start ? "→ " : "";
    const stateCell = el("td", {}, el("strong", {}, `${labelPrefix}${row.state}`));
    const cells = filteredAlphabet.map((sym) => {
      const c = row.cells[sym];
      const code = c.output.code;
      const isLastCell =
        lastStep && lastStep.prev_state === row.state && lastStep.symbol === sym;
      const shortOut = OUTPUT_SHORT_NAMES[code] || code;
      return el(
        "td",
        { className: isLastCell ? "active-cell" : "" },
        el("div", {}, `→ ${c.next_state}`),
        el("span", { className: `badge ${classifyOutputCode(code)}` }, shortOut)
      );
    });
    return el("tr", { className: row.is_current ? "active-row" : "" }, stateCell, ...cells);
  });

  const card = el(
    "div",
    { className: "card" },
    el(
      "div",
      { className: "card-header" },
      el("h2", {}, "4. Bảng chuyển trạng thái δ(q, σ) & đầu ra λ(q, σ)"),
      el("div", { className: "graph-controls" }, el("span", {}, "Lọc cột:"), filterSelect)
    ),
    el(
      "div",
      { className: "table-scroll", style: "max-height: 520px;" },
      el(
        "table",
        { className: "data-table" },
        el("thead", {}, headRow),
        el("tbody", {}, ...bodyRows)
      )
    )
  );

  container.replaceChildren(card);
}

// =====================================================================
// Panel 5: Đồ thị trạng thái SVG & Nhật ký bước chạy
// =====================================================================
function renderPanel5() {
  if (!ui.state || !ui.table) return;

  const svg = document.getElementById("state-graph-svg");
  const modeSel = document.getElementById("graph-mode");
  const symSel = document.getElementById("graph-symbol-filter");

  if (symSel) {
    const alphabet = ui.table.alphabet || [];
    if (!alphabet.includes(ui.graphSymbolFilter)) {
      ui.graphSymbolFilter = alphabet[0] || "";
    }
    symSel.replaceChildren(
      ...alphabet.map((s) =>
        el("option", { value: s, selected: s === ui.graphSymbolFilter }, s)
      )
    );
    symSel.classList.toggle("hidden", ui.graphMode !== "by_symbol");
  }

  if (modeSel) {
    modeSel.value = ui.graphMode;
  }

  renderStateGraph(svg, ui.table, ui.state.last_step, {
    mode: ui.graphMode,
    symbolFilter: ui.graphSymbolFilter,
  });

  const logTbody = document.getElementById("log-tbody");
  if (logTbody) {
    const rows = (ui.state.log || []).map((entry) =>
      el(
        "tr",
        {},
        el("td", {}, entry.step),
        el("td", {}, entry.prev_state),
        el("td", {}, el("strong", {}, entry.symbol)),
        el("td", {}, entry.next_state),
        el(
          "td",
          {},
          el(
            "span",
            { className: `badge ${classifyOutputCode(entry.output.code)}` },
            OUTPUT_SHORT_NAMES[entry.output.code] || entry.output.code
          )
        ),
        el("td", {}, entry.output.message)
      )
    );
    logTbody.replaceChildren(...rows);
  }
}

// =====================================================================
// Tab 6: Kiểm thử chuỗi đầu vào
// =====================================================================
function renderSequenceTraceTable(steps) {
  if (!steps.length) {
    return el("p", { style: "color: var(--muted);" }, "Chưa có bước chạy nào.");
  }
  const summary = summarizeSequenceSteps(steps);
  const rows = steps.map((s, idx) =>
    el(
      "tr",
      {},
      el("td", {}, idx + 1),
      el("td", {}, s.prev_state),
      el("td", {}, el("strong", {}, s.symbol)),
      el("td", {}, s.next_state),
      el("td", {}, el("span", { className: `badge ${classifyOutputCode(s.output.code)}` }, s.output.code)),
      el("td", {}, s.output.message)
    )
  );
  return el(
    "div",
    {},
    el(
      "p",
      { className: "notice-banner" },
      `Tổng: ${summary.total} bước — Thành công: ${summary.accepted}, Cảnh báo/Từ chối: ${summary.warnings}.`
    ),
    el(
      "div",
      { className: "table-scroll" },
      el(
        "table",
        { className: "data-table" },
        el(
          "thead",
          {},
          el("tr", {}, el("th", {}, "#"), el("th", {}, "q trước"), el("th", {}, "Input"), el("th", {}, "q sau"), el("th", {}, "Output λ"), el("th", {}, "Thông báo"))
        ),
        el("tbody", {}, ...rows)
      )
    )
  );
}

function renderTab6() {
  const container = document.getElementById("tab-6");
  if (!container || !ui.state) return;

  const seqInput = el("textarea", {
    id: "tab6-seq-input",
    rows: "2",
    style: "width: 100%;",
    placeholder: "Ví dụ: COIN_20K, BUY_AQUAFINA, REFUND",
  });
  seqInput.value = ui.tab6.rawText ?? "COIN_20K, BUY_AQUAFINA, REFUND";
  seqInput.addEventListener("input", () => {
    ui.tab6.rawText = seqInput.value;
  });

  const resetCheck = el("input", {
    type: "checkbox",
    checked: ui.tab6.resetFirst ?? true,
  });
  resetCheck.addEventListener("change", () => {
    ui.tab6.resetFirst = resetCheck.checked;
  });

  const chips = (ui.state.automaton_meta.alphabet || []).map((sym) =>
    el(
      "button",
      {
        type: "button",
        className: "chip-btn",
        onClick: () => {
          const cur = seqInput.value.trim();
          seqInput.value = cur ? `${cur}, ${sym}` : sym;
          ui.tab6.rawText = seqInput.value;
        },
      },
      `+ ${sym}`
    )
  );

  const runAllBtn = el(
    "button",
    {
      type: "button",
      className: "btn btn-primary",
      onClick: () =>
        runAction(async () => {
          const symbols = parseSequenceInput(seqInput.value);
          const res = await postRunSequence(symbols, resetCheck.checked, false);
          ui.tab6.queue = [];
          ui.tab6.index = 0;
          ui.tab6.steps = res.steps;
        }),
    },
    "Chạy toàn bộ"
  );

  const loadStepperBtn = el(
    "button",
    {
      type: "button",
      className: "btn btn-secondary",
      onClick: () =>
        runAction(async () => {
          const symbols = parseSequenceInput(seqInput.value);
          if (resetCheck.checked) {
            await postReset(false);
          }
          ui.tab6.queue = symbols;
          ui.tab6.index = 0;
          ui.tab6.steps = [];
        }),
    },
    "Nạp chạy từng bước"
  );

  const hasNext = ui.tab6.index < ui.tab6.queue.length;
  const nextLabel = hasNext
    ? `Bước tiếp theo (${ui.tab6.index + 1}/${ui.tab6.queue.length}: ${ui.tab6.queue[ui.tab6.index]})`
    : "Bước tiếp theo";

  const stepBtn = el(
    "button",
    {
      type: "button",
      className: "btn btn-warning",
      disabled: !hasNext,
      onClick: () =>
        runAction(async () => {
          const sym = ui.tab6.queue[ui.tab6.index];
          const res = await postStep(sym);
          ui.tab6.steps.push(res.step_result);
          ui.tab6.index += 1;
        }),
    },
    nextLabel
  );

  const card = el(
    "div",
    { className: "card" },
    el("div", { className: "card-header" }, el("h2", {}, "5. Kiểm thử chuỗi đầu vào")),
    seqInput,
    el("div", { className: "chips-wrap" }, ...chips),
    el("label", { style: "display:block; margin-bottom:10px;" }, resetCheck, " Reset máy về 0k trước khi chạy"),
    el("div", { className: "coin-row" }, runAllBtn, loadStepperBtn, stepBtn),
    renderSequenceTraceTable(ui.tab6.steps)
  );

  container.replaceChildren(card);
}

// =====================================================================
// Tab 6 (panel #tab-7): Chọn kịch bản có sẵn (dropdown + trình phát)
// =====================================================================
function stopScenarioAutoplay(rerender = true) {
  if (ui.tab7.timerId !== null) {
    clearTimeout(ui.tab7.timerId);
    ui.tab7.timerId = null;
  }
  if (ui.tab7.playing) {
    ui.tab7.playing = false;
    if (rerender) renderTab7();
  }
}

function getSelectedScenario() {
  if (!ui.scenarios.length) return null;
  if (!ui.tab7.selectedId) {
    ui.tab7.selectedId = ui.scenarios[0].id;
  }
  return ui.scenarios.find((s) => s.id === ui.tab7.selectedId) || ui.scenarios[0];
}

async function ensureScenarioLoaded(sc) {
  if (!sc) return;
  if (ui.tab7.loadedId !== sc.id) {
    await postLoadScenario(sc.id);
    ui.tab7.loadedId = sc.id;
    ui.tab7.index = 0;
  }
}

async function stepScenarioForward(sc) {
  if (!sc) return;
  await ensureScenarioLoaded(sc);
  if (ui.tab7.index >= sc.symbols.length) return;
  await postStep(sc.symbols[ui.tab7.index]);
  ui.tab7.index += 1;
}

async function stepScenarioBackward(sc) {
  if (!sc || ui.tab7.index <= 0) return;
  const targetIndex = ui.tab7.index - 1;
  await postLoadScenario(sc.id);
  ui.tab7.loadedId = sc.id;
  if (targetIndex > 0) {
    await postRunSequence(sc.symbols.slice(0, targetIndex), false, false);
  }
  ui.tab7.index = targetIndex;
}

function scheduleNextAutoStep() {
  if (!ui.tab7.playing) return;
  const sc = getSelectedScenario();
  if (!sc || ui.tab7.index >= sc.symbols.length) {
    stopScenarioAutoplay(true);
    return;
  }
  ui.tab7.timerId = setTimeout(async () => {
    ui.tab7.timerId = null;
    if (!ui.tab7.playing) return;
    await runAction(async () => {
      await stepScenarioForward(sc);
      if (ui.tab7.index >= sc.symbols.length) {
        ui.tab7.playing = false;
      }
    });
    if (ui.tab7.playing) {
      scheduleNextAutoStep();
    }
  }, computeStepDelayMs(ui.tab7.speed));
}

function renderTab7() {
  const container = document.getElementById("tab-7");
  if (!container) return;

  const sc = getSelectedScenario();
  const notice = el(
    "p",
    { className: "notice-banner" },
    "Lưu ý: Khi chạy kịch bản mẫu, máy tự nạp lại cấu hình chuẩn (tồn kho mặc định hoặc riêng theo kịch bản) và hiển thị kết quả trực tiếp trên Đồ thị & Nhật ký bước chạy bên cạnh."
  );

  const selectEl = el(
    "select",
    {
      id: "tab7-scenario-select",
      style: "min-width: 260px; flex: 1; padding: 6px 8px; border-radius: 6px; border: 1px solid var(--border);",
      onChange: (e) => {
        stopScenarioAutoplay(false);
        ui.tab7.selectedId = e.target.value;
        runAction(async () => {
          await postLoadScenario(ui.tab7.selectedId);
          ui.tab7.loadedId = ui.tab7.selectedId;
          ui.tab7.index = 0;
        });
      },
    },
    ...ui.scenarios.map((item) =>
      el("option", { value: item.id, selected: sc && item.id === sc.id }, item.title)
    )
  );

  const speedSelect = el(
    "select",
    {
      id: "tab7-speed-select",
      onChange: (e) => {
        ui.tab7.speed = Number(e.target.value);
      },
    },
    el("option", { value: "0.75", selected: ui.tab7.speed === 0.75 }, "x0.75 (~2.7s)"),
    el("option", { value: "1", selected: ui.tab7.speed === 1 }, "x1.0 (2.0s)"),
    el("option", { value: "1.25", selected: ui.tab7.speed === 1.25 }, "x1.25 (~1.6s)"),
    el("option", { value: "1.5", selected: ui.tab7.speed === 1.5 }, "x1.5 (~1.3s)")
  );

  const currentIdx = sc && ui.tab7.loadedId === sc.id ? ui.tab7.index : 0;
  const totalSteps = sc ? sc.symbols.length : 0;

  const btnBack = el(
    "button",
    {
      type: "button",
      className: "btn btn-secondary",
      disabled: !sc || currentIdx === 0 || ui.tab7.playing,
      onClick: () => runAction(() => stepScenarioBackward(sc)),
    },
    "⏮ Tua ngược"
  );

  const btnNext = el(
    "button",
    {
      type: "button",
      className: "btn btn-primary",
      disabled: !sc || currentIdx >= totalSteps || ui.tab7.playing,
      onClick: () => runAction(() => stepScenarioForward(sc)),
    },
    "Tiếp theo ⏭"
  );

  const btnAuto = el(
    "button",
    {
      type: "button",
      className: ui.tab7.playing ? "btn btn-warning" : "btn btn-primary",
      disabled: !sc,
      onClick: async () => {
        if (ui.tab7.playing) {
          stopScenarioAutoplay(true);
          return;
        }
        await runAction(async () => {
          if (ui.tab7.loadedId !== sc.id || ui.tab7.index >= sc.symbols.length) {
            await postLoadScenario(sc.id);
            ui.tab7.loadedId = sc.id;
            ui.tab7.index = 0;
          }
          ui.tab7.playing = true;
        });
        if (ui.tab7.playing) {
          scheduleNextAutoStep();
        }
      },
    },
    ui.tab7.playing ? "⏸ Tạm dừng" : "▶ Tự động chạy"
  );

  const btnReload = el(
    "button",
    {
      type: "button",
      className: "btn btn-secondary",
      disabled: !sc,
      onClick: () => {
        stopScenarioAutoplay(false);
        runAction(async () => {
          await postLoadScenario(sc.id);
          ui.tab7.loadedId = sc.id;
          ui.tab7.index = 0;
        });
      },
    },
    "↺ Nạp lại"
  );

  const infoNodes = [];
  if (sc) {
    const chips = sc.symbols.map((sym, idx) => {
      const cls =
        idx < currentIdx ? "badge ok" : idx === currentIdx ? "badge info" : "badge warn";
      return el("span", { className: cls, style: "margin-right: 6px;" }, `${idx + 1}. ${sym}`);
    });
    infoNodes.push(
      el(
        "div",
        { className: "scenario-card", style: "margin-bottom: 12px;" },
        el("h3", {}, sc.title),
        el("div", {}, sc.description),
        el(
          "div",
          { style: "font-size:0.84rem; color: var(--muted); margin-top:6px;" },
          `Kỳ vọng: ${sc.expected_highlight}`
        ),
        el(
          "div",
          { style: "margin-top: 8px; display: flex; flex-wrap: wrap; align-items: center; gap: 4px;" },
          el("strong", { style: "margin-right: 6px;" }, `Tiến độ (${currentIdx}/${totalSteps}):`),
          ...chips
        )
      )
    );
  }

  const mainCard = el(
    "div",
    { className: "card" },
    el("div", { className: "card-header" }, el("h2", {}, "6. Chọn kịch bản có sẵn")),
    notice,
    el(
      "div",
      { style: "display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin-bottom: 12px;" },
      el("label", { for: "tab7-scenario-select", style: "font-weight: 600;" }, "Kịch bản:"),
      selectEl
    ),
    ...infoNodes,
    el(
      "div",
      { className: "coin-row", style: "align-items: center; margin-bottom: 0;" },
      btnBack,
      btnNext,
      btnAuto,
      btnReload,
      el("label", { className: "graph-controls", style: "margin-left: auto;" }, "Tốc độ:", speedSelect)
    )
  );

  container.replaceChildren(mainCard);
}

function renderAll() {
  renderHeader();
  renderTab1();
  renderTab2();
  renderTab3();
  renderTab4();
  renderTab6();
  renderTab7();
  renderPanel5();
}

async function initApp() {
  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => setActiveTab(btn.dataset.tab));
  });

  document.getElementById("btn-global-reset")?.addEventListener("click", () =>
    runAction(async () => {
      stopScenarioAutoplay(false);
      await postReset(false);
      ui.tab6.queue = [];
      ui.tab6.index = 0;
      ui.tab6.steps = [];
      ui.tab7.loadedId = "";
      ui.tab7.index = 0;
    })
  );

  document.getElementById("btn-clear-log")?.addEventListener("click", () =>
    runAction(() => postClearLog())
  );

  document.getElementById("graph-mode")?.addEventListener("change", (e) => {
    ui.graphMode = e.target.value;
    renderPanel5();
  });

  document.getElementById("graph-symbol-filter")?.addEventListener("change", (e) => {
    ui.graphSymbolFilter = e.target.value;
    renderPanel5();
  });

  setActiveTab("1");
  try {
    const scData = await fetchScenarios();
    ui.scenarios = scData.scenarios || [];
  } catch {
    ui.scenarios = [];
  }
  await syncFromBackend();
}

if (typeof document !== "undefined") {
  document.addEventListener("DOMContentLoaded", initApp);
}
