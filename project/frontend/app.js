/** Bộ điều khiển giao diện Máy bán hàng tự động (Mealy Machine). */

import {
  fetchScenarios, fetchState, fetchTable, postClearLog, postLoadScenario,
  postReset, postRestock, postRunSequence, postStep, putConfig,
} from "./api.js";
import { parseSequenceInput, renderStateGraph } from "./graph.js";

const ACCEPTED_CODES = new Set(["COIN_ACCEPTED", "DISPENSE", "REFUNDED"]);
const OUTPUT_SHORT_NAMES = {
  COIN_ACCEPTED: "Nhận xu", MAX_BALANCE_EXCEEDED: "Vượt trần", DISPENSE: "Nhả hàng",
  INSUFFICIENT_FUNDS: "Thiếu tiền", OUT_OF_STOCK: "Hết hàng", REFUNDED: "Hoàn tiền", NO_BALANCE_TO_REFUND: "Số dư 0đ",
};

/** Phân loại mã đầu ra lambda thành lớp CSS badge. */
export const classifyOutputCode = (code) =>
  code === "DISPENSE" ? "ok" : code === "COIN_ACCEPTED" || code === "REFUNDED" ? "info" : code === "INSUFFICIENT_FUNDS" || code === "NO_BALANCE_TO_REFUND" ? "warn" : "error";

/** Định dạng số tiền VND (ví dụ 15000 -> "15.000đ"). */
export function formatVnd(amount) {
  const n = Math.trunc(Number(amount) || 0);
  return `${n < 0 ? "-" : ""}${String(Math.abs(n)).replace(/\B(?=(\d{3})+(?!\d))/g, ".")}đ`;
}

function parseStrictInt(raw, label) {
  if (raw === null || raw === undefined || typeof raw === "boolean") throw new Error(`Giá trị ${label} phải là số nguyên hợp lệ.`);
  if (typeof raw === "string" && raw.trim() === "") throw new Error(`${label} không được để trống.`);
  const num = Number(raw);
  if (!Number.isFinite(num) || !Number.isInteger(num)) throw new Error(`${label} phải là số nguyên (không nhập số thập phân).`);
  return num;
}

/** Chuẩn hóa dữ liệu form Tab 3 thành payload JSON cho PUT /api/config. */
export function buildConfigPayload(formState) {
  return {
    max_balance: parseStrictInt(formState.max_balance, "Hạn mức tối đa"),
    denominations: (formState.denominations || []).map((d) => parseStrictInt(d, "Mệnh giá")),
    products: (formState.products || []).map((p) => {
      const name = String(p.name ?? "").trim();
      return {
        code: String(p.code).trim().toUpperCase(), name,
        price: parseStrictInt(p.price, `Giá của ${name || p.code}`),
        stock: parseStrictInt(p.stock, `Tồn kho của ${name || p.code}`),
        enabled: Boolean(p.enabled),
      };
    }),
  };
}

/** Tính thời gian trễ (ms) cho mỗi bước tự động chạy từ tốc độ gốc 2000ms. */
export function computeStepDelayMs(speed = 1) {
  const factor = Number(speed);
  return !Number.isFinite(factor) || factor <= 0 ? 2000 : Math.round(2000 / factor);
}

/** Thống kê kết quả chuỗi bước chạy. */
export function summarizeSequenceSteps(steps) {
  const accepted = steps.filter((s) => ACCEPTED_CODES.has(s?.output?.code)).length;
  return { total: steps.length, accepted, warnings: steps.length - accepted };
}

const ui = {
  activeTab: "1", state: null, table: null, scenarios: [],
  tableGroupFilter: "all", graphMode: "compact", graphSymbolFilter: "",
  tab6: { queue: [], index: 0, rawLoaded: "", baseResetFirst: true, speed: 1, playing: false, timerId: null },
  tab7: { selectedId: "", loadedId: "", index: 0, speed: 1, playing: false, timerId: null },
};

const $ = (id) => document.getElementById(id);
function h(tag, attrs = {}, ...kids) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v === null || v === undefined || v === false) continue;
    if (k === "className") node.className = String(v);
    else if (k.startsWith("on") && typeof v === "function") node.addEventListener(k.slice(2).toLowerCase(), v);
    else node.setAttribute(k, v === true ? "" : String(v));
  }
  for (const kid of kids) {
    if (kid !== null && kid !== undefined) node.appendChild(typeof kid === "object" ? kid : document.createTextNode(String(kid)));
  }
  return node;
}
const div = (className, ...kids) => h("div", className ? { className } : {}, ...kids);
const btn = (cls, label, onClick, extra = {}) => h("button", { type: "button", className: `btn ${cls}`, onClick, ...extra }, label);
const card = (title, right, ...body) => div("card", div("card-header", h("h2", {}, title), right), ...body);
const badge = (code, label) => h("span", { className: `badge ${classifyOutputCode(code)}` }, label || OUTPUT_SHORT_NAMES[code] || code);

function showError(msg) {
  const box = $("global-error");
  if (box) { box.textContent = msg || ""; box.classList.toggle("hidden", !msg); }
}

function setBackendStatus(online) {
  const pill = $("backend-status");
  if (pill) {
    pill.textContent = online ? "Backend: Đã kết nối" : "Backend: Mất kết nối";
    pill.className = `status-pill ${online ? "online" : "offline"}`;
  }
}

async function syncFromBackend() {
  try {
    [ui.state, ui.table] = await Promise.all([fetchState(), fetchTable()]);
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
  ui.activeTab = String(tabId);
  if (ui.activeTab !== "6") stopAutoplay(ui.tab6, renderTab6, false);
  if (ui.activeTab !== "7") stopAutoplay(ui.tab7, renderTab7, false);
  document.querySelectorAll(".tab-btn").forEach((b) => b.classList.toggle("active", b.dataset.tab === ui.activeTab));
  document.querySelectorAll(".tab-panel").forEach((p) => p.classList.toggle("active", p.id === `tab-${ui.activeTab}`));
  const isSplit = ["2", "6", "7"].includes(ui.activeTab);
  $("workspace")?.classList.toggle("split-layout", isSplit);
  $("panel-5")?.classList.toggle("hidden", !isSplit);
  renderPanel5();
}

// =====================================================================
// Tab 2: Máy bán hàng tương tác
// =====================================================================
function renderTab2() {
  const box = $("tab-2");
  if (!box || !ui.state) return;
  const st = ui.state, last = st.last_step;
  const out = last?.output;

  const coins = [
    ...st.denominations.map((d) => btn("btn-primary", `+ Nạp ${d / 1000}k`, () => runAction(() => postStep(`COIN_${d / 1000}K`)))),
    btn("btn-warning", "Hoàn tiền (REFUND)", () => runAction(() => postStep("REFUND"))),
  ];

  const cards = st.products.map((p) => {
    const outStock = p.stock === 0;
    const status = !p.enabled ? h("span", { className: "badge warn" }, "Đang tắt") : outStock ? h("span", { className: "badge error" }, "HẾT HÀNG") : h("span", { className: "badge ok" }, `Còn ${p.stock}`);
    return div(`product-card${outStock ? " out-of-stock" : ""}`,
      h("strong", {}, p.name),
      div("product-price", formatVnd(p.price)),
      div("", status),
      btn("btn-small btn-primary", p.enabled ? "Mua" : "Ngưng bán", () => runAction(() => postStep(`BUY_${p.code}`)), { disabled: !p.enabled })
    );
  });

  let tray = "Chưa có vật phẩm hoặc tiền hoàn trả ở khay nhận.";
  if (out) {
    if (out.code === "DISPENSE") tray = `Đã nhận sản phẩm: ${out.dispensed_product}. Số dư giữ lại trong máy: ${formatVnd(out.remaining_balance)}.`;
    else if (out.code === "REFUNDED") tray = `Khay tiền thối đã trả: ${formatVnd(out.refunded_amount)}.`;
    else if (out.code === "MAX_BALANCE_EXCEEDED") tray = `Khay trả lại tờ vượt trần: ${formatVnd(out.rejected_coin)}.`;
    else tray = out.message;
  }

  box.replaceChildren(card("2. Máy bán hàng tương tác", null,
    div("vending-lcd",
      div("lcd-top", h("span", {}, `TRẠNG THÁI: ${st.current_state}`), h("span", {}, `SỐ DƯ: ${formatVnd(st.balance)} / ${formatVnd(st.max_balance)}`)),
      div("", `λ(q, σ): [${out ? out.code : "INFO"}] ${out ? out.message : "Chào mừng! Vui lòng nạp xu hoặc chọn sản phẩm."}`)
    ),
    div("flex-row mb", ...coins),
    div("products-grid", ...cards),
    div("dispenser-box", h("strong", {}, "Khay nhận hàng & tiền trả: "), tray)
  ));
}

// =====================================================================
// Tab 3: Cấu hình & quản lý máy
// =====================================================================
function renderTab3() {
  const box = $("tab-3");
  if (!box || !ui.state) return;
  const st = ui.state;
  const errBanner = h("div", { id: "tab3-error", className: "alert-error hidden" });
  const maxIn = h("input", { type: "number", min: "20000", max: "100000", step: "10000", value: String(st.max_balance) });
  const denoms = [10000, 20000, 50000].map((d) => {
    const cb = h("input", { type: "checkbox", value: String(d), checked: st.denominations.includes(d) });
    return { d, cb, label: h("label", { style: "margin-right:12px" }, cb, ` ${d / 1000}k`) };
  });

  const rows = st.products.map((p) => {
    const nameIn = h("input", { type: "text", value: p.name });
    const priceIn = h("input", { type: "number", min: "10000", step: "10000", value: String(p.price), style: "width:90px" });
    const stockIn = h("input", { type: "number", min: "0", step: "1", value: String(p.stock), style: "width:70px" });
    const enabledIn = h("input", { type: "checkbox", checked: p.enabled });
    const restockBtn = btn("btn-small btn-secondary", "+5 kho", () => runAction(() => postRestock(p.code, 5)));
    return {
      code: p.code, nameIn, priceIn, stockIn, enabledIn,
      tr: h("tr", {}, ...[h("strong", {}, p.code), nameIn, priceIn, stockIn, enabledIn, restockBtn].map((c) => h("td", {}, c))),
    };
  });

  const saveBtn = btn("btn-primary", "Lưu cấu hình (sinh lại δ, λ)", async () => {
    showError("");
    errBanner.classList.add("hidden");
    try {
      await putConfig(buildConfigPayload({
        max_balance: maxIn.value,
        denominations: denoms.filter((x) => x.cb.checked).map((x) => x.d),
        products: rows.map((r) => ({ code: r.code, name: r.nameIn.value, price: r.priceIn.value, stock: r.stockIn.value, enabled: r.enabledIn.checked })),
      }));
      await syncFromBackend();
    } catch (err) {
      errBanner.textContent = err.message;
      errBanner.classList.remove("hidden");
    }
  });

  box.replaceChildren(card("3. Cấu hình", null,
    errBanner,
    div("flex-row mb", h("label", {}, "Hạn mức tối đa (bội 10.000đ): ", maxIn), div("", h("strong", {}, "Mệnh giá nhận: "), ...denoms.map((x) => x.label))),
    div("table-scroll mb", h("table", { className: "data-table" },
      h("thead", {}, h("tr", {}, ...["Mã", "Tên sản phẩm", "Giá (đ)", "Tồn kho", "Đang bán", "Nạp nhanh"].map((t) => h("th", {}, t)))),
      h("tbody", {}, ...rows.map((r) => r.tr))
    )),
    div("flex-row", saveBtn, btn("btn-warning", "Khôi phục mặc định", () => runAction(() => postReset(true))))
  ));
}

// =====================================================================
// Tab 4: Bảng chuyển trạng thái
// =====================================================================
function renderTab4() {
  const box = $("tab-4");
  if (!box || !ui.table || !ui.state) return;
  const tbl = ui.table, last = ui.state.last_step;
  const cols = tbl.alphabet.filter((s) =>
    ui.tableGroupFilter === "coin" ? s.startsWith("COIN_") : ui.tableGroupFilter === "buy" ? s.startsWith("BUY_") : ui.tableGroupFilter === "refund" ? s === "REFUND" : true
  );

  const filterSel = h("select", { value: ui.tableGroupFilter, onChange: (e) => { ui.tableGroupFilter = e.target.value; renderTab4(); } },
    ...[["all", "Tất cả ký hiệu Σ"], ["coin", "Chỉ nhóm Nạp xu"], ["buy", "Chỉ nhóm Mua hàng"], ["refund", "Chỉ Hoàn tiền"]]
      .map(([v, label]) => h("option", { value: v, selected: ui.tableGroupFilter === v }, label))
  );

  const bodyRows = tbl.rows.map((row) => h("tr", { className: row.is_current ? "active-row" : "" },
    h("td", {}, h("strong", {}, `${row.is_start ? "→ " : ""}${row.state}`)),
    ...cols.map((sym) => {
      const c = row.cells[sym], hit = last && last.prev_state === row.state && last.symbol === sym;
      return h("td", { className: hit ? "active-cell" : "" }, div("", `→ ${c.next_state}`), badge(c.output.code));
    })
  ));

  box.replaceChildren(card("4. Bảng chuyển trạng thái δ(q, σ) & đầu ra λ(q, σ)", div("flex-row graph-controls", h("span", {}, "Lọc cột:"), filterSel),
    h("div", { className: "table-scroll", style: "max-height:520px" },
      h("table", { className: "data-table" },
        h("thead", {}, h("tr", {}, h("th", {}, "Trạng thái q"), ...cols.map((s) => h("th", {}, s)))),
        h("tbody", {}, ...bodyRows)
      )
    )
  ));
}

// =====================================================================
// Panel 5: Đồ thị trạng thái SVG & Nhật ký bước chạy
// =====================================================================
function renderPanel5() {
  if (!ui.state || !ui.table) return;
  const modeSel = $("graph-mode"), symSel = $("graph-symbol-filter");
  if (symSel) {
    const alpha = ui.table.alphabet || [];
    if (!alpha.includes(ui.graphSymbolFilter)) ui.graphSymbolFilter = alpha[0] || "";
    symSel.replaceChildren(...alpha.map((s) => h("option", { value: s, selected: s === ui.graphSymbolFilter }, s)));
    symSel.classList.toggle("hidden", ui.graphMode !== "by_symbol");
  }
  if (modeSel) modeSel.value = ui.graphMode;

  renderStateGraph($("state-graph-svg"), ui.table, ui.state.last_step, { mode: ui.graphMode, symbolFilter: ui.graphSymbolFilter });
  $("log-tbody")?.replaceChildren(...(ui.state.log || []).map((e) =>
    h("tr", {}, ...[e.step, e.prev_state, h("strong", {}, e.symbol), e.next_state, badge(e.output.code), e.output.message].map((c) => h("td", {}, c)))
  ));
}

// =====================================================================
// Trình phát chung & Tab 6 / Tab 7
// =====================================================================
function stopAutoplay(player, rerenderFn, rerender = true) {
  if (player.timerId !== null) { clearTimeout(player.timerId); player.timerId = null; }
  if (player.playing) { player.playing = false; if (rerender) rerenderFn(); }
}

function scheduleAutoStep(player, hasMore, stepFn, rerenderFn) {
  if (!player.playing) return;
  if (!hasMore()) return stopAutoplay(player, rerenderFn, true);
  player.timerId = setTimeout(async () => {
    player.timerId = null;
    if (!player.playing) return;
    await runAction(async () => { await stepFn(); if (!hasMore()) player.playing = false; });
    if (player.playing) scheduleAutoStep(player, hasMore, stepFn, rerenderFn);
  }, computeStepDelayMs(player.speed));
}

function buildPlayerUI(player, speedId, symbols, currentIdx, {
  disableBack, disableNext, disableAuto = false, loadFn, resetFn, getSymbols, canBack = () => true, rerender, extraButtons = [], progressStyle = "margin:0 0 12px 0; gap:4px",
}) {
  const stepForward = async () => {
    await loadFn(false);
    const list = getSymbols();
    if (player.index < list.length) await postStep(list[player.index++]);
  };
  const onBack = () => runAction(async () => {
    if (player.index <= 0 || !canBack()) return;
    const target = player.index - 1;
    await resetFn();
    if (target > 0) await postRunSequence(getSymbols().slice(0, target), false, false);
    player.index = target;
  });
  const onAuto = async () => {
    if (player.playing) return stopAutoplay(player, rerender, true);
    await runAction(async () => { await loadFn(player.index >= getSymbols().length); player.playing = true; });
    if (player.playing) scheduleAutoStep(player, () => player.index < getSymbols().length, stepForward, rerender);
  };

  const progress = h("div", { className: "flex-row", style: progressStyle },
    h("strong", { style: "margin-right:6px" }, `Tiến độ (${currentIdx}/${symbols.length}):`),
    ...symbols.map((sym, i) => h("span", { className: `badge ${i < currentIdx ? "ok" : i === currentIdx ? "info" : "warn"}`, style: "margin-right:6px" }, `${i + 1}. ${sym}`))
  );
  const btnNext = btn("btn-primary", "Tiếp theo ⏭", () => runAction(stepForward), { disabled: disableNext });
  const speedSel = h("select", { id: speedId, onChange: (e) => { player.speed = Number(e.target.value); } },
    ...[[0.75, "x0.75 (~2.7s)"], [1, "x1.0 (2.0s)"], [1.25, "x1.25 (~1.6s)"], [1.5, "x1.5 (~1.3s)"]]
      .map(([v, label]) => h("option", { value: String(v), selected: player.speed === v }, label))
  );
  const controls = div("flex-row", ...extraButtons,
    btn("btn-secondary", "⏮ Tua ngược", onBack, { disabled: disableBack }),
    btn(player.playing ? "btn-warning" : "btn-primary", player.playing ? "⏸ Tạm dừng" : "▶ Tự động chạy", onAuto, { disabled: disableAuto }),
    btnNext,
    h("label", { className: "flex-row graph-controls", style: "margin-left:auto" }, "Tốc độ:", speedSel)
  );
  return { progress, btnNext, controls };
}

function renderTab6() {
  const box = $("tab-6");
  if (!box || !ui.state) return;
  const rawVal = ui.tab6.rawText ?? "COIN_20K, BUY_AQUAFINA, REFUND";
  const seqIn = h("textarea", { id: "tab6-seq-input", rows: "2", style: "width:100%", disabled: ui.tab6.playing, placeholder: "Ví dụ: COIN_20K, BUY_AQUAFINA, REFUND" });
  seqIn.value = rawVal;
  const resetChk = h("input", { type: "checkbox", disabled: ui.tab6.playing, checked: ui.tab6.resetFirst ?? true, onChange: (e) => { ui.tab6.resetFirst = e.target.checked; } });
  const isLoaded = ui.tab6.queue.length > 0 && ui.tab6.rawLoaded === rawVal;

  const runAllBtn = btn("btn-secondary", "Chạy toàn bộ", () => runAction(async () => {
    const raw = seqIn.value, symbols = parseSequenceInput(raw);
    await postRunSequence(symbols, resetChk.checked, false);
    Object.assign(ui.tab6, { queue: symbols, rawLoaded: raw, baseResetFirst: resetChk.checked, index: symbols.length });
  }), { disabled: ui.tab6.playing });

  const { progress, btnNext, controls } = buildPlayerUI(ui.tab6, "tab6-speed-select", ui.tab6.queue, ui.tab6.index, {
    disableBack: ui.tab6.playing || ui.tab6.index <= 0 || !ui.tab6.baseResetFirst,
    disableNext: ui.tab6.playing || (isLoaded && ui.tab6.index >= ui.tab6.queue.length),
    extraButtons: [runAllBtn],
    canBack: () => ui.tab6.baseResetFirst,
    resetFn: () => postReset(false),
    getSymbols: () => ui.tab6.queue,
    rerender: renderTab6,
    loadFn: async (force) => {
      const raw = seqIn.value;
      if (force || ui.tab6.rawLoaded !== raw || ui.tab6.queue.length === 0) {
        if (resetChk.checked) await postReset(false);
        Object.assign(ui.tab6, { queue: parseSequenceInput(raw), rawLoaded: raw, baseResetFirst: resetChk.checked, index: 0 });
      }
    },
  });

  const syncNext = () => {
    btnNext.disabled = ui.tab6.playing || (seqIn.value === ui.tab6.rawLoaded && ui.tab6.queue.length > 0 && ui.tab6.index >= ui.tab6.queue.length);
  };
  seqIn.addEventListener("input", () => { ui.tab6.rawText = seqIn.value; syncNext(); });

  const chips = (ui.state.automaton_meta.alphabet || []).map((sym) =>
    h("button", {
      type: "button", className: "chip-btn", disabled: ui.tab6.playing,
      onClick: () => { seqIn.value = seqIn.value.trim() ? `${seqIn.value.trim()}, ${sym}` : sym; ui.tab6.rawText = seqIn.value; syncNext(); },
    }, `+ ${sym}`)
  );

  box.replaceChildren(card("5. Kiểm thử chuỗi đầu vào", null,
    seqIn, div("chips-wrap", ...chips),
    h("label", { style: "display:block; margin-bottom:10px" }, resetChk, " Reset máy về 0k trước khi chạy"),
    ...(isLoaded ? [progress] : []),
    controls
  ));
}

function getSelectedScenario() {
  if (!ui.scenarios.length) return null;
  if (!ui.tab7.selectedId) ui.tab7.selectedId = ui.scenarios[0].id;
  return ui.scenarios.find((s) => s.id === ui.tab7.selectedId) || ui.scenarios[0];
}

function renderTab7() {
  const box = $("tab-7");
  if (!box) return;
  const sc = getSelectedScenario(), idx = sc && ui.tab7.loadedId === sc.id ? ui.tab7.index : 0;

  const sel = h("select", {
    id: "tab7-scenario-select", style: "min-width:260px; flex:1",
    onChange: (e) => {
      stopAutoplay(ui.tab7, renderTab7, false);
      ui.tab7.selectedId = e.target.value;
      ui.tab7.loadedId = "";
      ui.tab7.index = 0;
      return runAction(async () => { await postLoadScenario(ui.tab7.selectedId); ui.tab7.loadedId = ui.tab7.selectedId; ui.tab7.index = 0; });
    },
  }, ...ui.scenarios.map((item) => h("option", { value: item.id, selected: sc && item.id === sc.id }, item.title)));

  const resetScenario = async () => {
    const cur = getSelectedScenario();
    if (!cur) return;
    await postLoadScenario(cur.id);
    ui.tab7.loadedId = cur.id;
  };
  const { progress, controls } = buildPlayerUI(ui.tab7, "tab7-speed-select", sc ? sc.symbols : [], idx, {
    disableBack: !sc || idx === 0 || ui.tab7.playing,
    disableNext: !sc || idx >= (sc ? sc.symbols.length : 0) || ui.tab7.playing,
    disableAuto: !sc,
    progressStyle: "margin:8px 0 0 0; gap:4px",
    resetFn: resetScenario,
    getSymbols: () => getSelectedScenario()?.symbols || [],
    rerender: renderTab7,
    loadFn: async (force) => {
      const cur = getSelectedScenario();
      if (cur && (force || ui.tab7.loadedId !== cur.id)) { await resetScenario(); ui.tab7.index = 0; }
    },
  });

  const info = sc ? [div("scenario-card mb", h("h3", {}, sc.title), div("", sc.description), h("div", { style: "font-size:.84rem; color:var(--muted); margin-top:6px" }, `Kỳ vọng: ${sc.expected_highlight}`), progress)] : [];
  box.replaceChildren(card("6. Chọn kịch bản có sẵn", null,
    div("flex-row mb", h("label", { for: "tab7-scenario-select", style: "font-weight:600" }, "Kịch bản:"), sel),
    ...info, controls
  ));
}

function renderAll() {
  renderTab2(); renderTab3(); renderTab4(); renderTab6(); renderTab7(); renderPanel5();
}

async function initApp() {
  document.querySelectorAll(".tab-btn").forEach((b) => b.addEventListener("click", () => setActiveTab(b.dataset.tab)));
  $("btn-global-reset")?.addEventListener("click", () => runAction(async () => {
    stopAutoplay(ui.tab6, renderTab6, false);
    stopAutoplay(ui.tab7, renderTab7, false);
    await postReset(false);
    Object.assign(ui.tab6, { queue: [], rawLoaded: "", index: 0 });
    Object.assign(ui.tab7, { loadedId: "", index: 0 });
  }));
  $("btn-clear-log")?.addEventListener("click", () => runAction(() => postClearLog()));
  $("graph-mode")?.addEventListener("change", (e) => { ui.graphMode = e.target.value; renderPanel5(); });
  $("graph-symbol-filter")?.addEventListener("change", (e) => { ui.graphSymbolFilter = e.target.value; renderPanel5(); });

  setActiveTab("1");
  try { ui.scenarios = (await fetchScenarios()).scenarios || []; } catch { ui.scenarios = []; }
  await syncFromBackend();
}

if (typeof document !== "undefined") document.addEventListener("DOMContentLoaded", initApp);
