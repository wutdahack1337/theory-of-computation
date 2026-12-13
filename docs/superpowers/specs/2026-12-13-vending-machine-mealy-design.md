# Design Specification: Vending Machine Mealy Automaton Web App

**Date:** 2026-12-13  
**Project:** CT121 Theory of Computation Group Project (`project/`)  
**Status:** Draft — pending builder check & user approval

---

## 1. Intent & Why

Build a focused, easy-to-defend web application demonstrating a **Finite Automaton (specifically a Mealy Machine)** through an interactive **Vending Machine**.

In CT121, students learn finite automata primarily as language acceptors (DFA/NFA without explicit step-by-step output). Real-world reactive systems like vending machines need immediate action/output on every transition (accepting coins, dispensing a drink, reporting insufficient funds or out-of-stock, refunding balance), where outputs depend on **both the current state and the input symbol**. Modeling the backend explicitly as a **Mealy Machine** $M = (Q, \Sigma, \Omega, \delta, \lambda, q_0)$ makes the theoretical foundation transparent during oral defense with the lecturer.

The group previously deleted an oversized 4-app Tkinter monolith (`683bc81`) to restart with a single domain (Vending Machine) and strict **frontend/backend separation**.

---

## 2. Goals, Non-Goals, Anti-Goals

### Goals
- **Strict separation of backend and frontend:** `project/backend/` (Python + FastAPI) exposes JSON APIs; `project/frontend/` (static HTML/CSS/JS) consumes them via `fetch()`. Both run independently.
- **Minimal code complexity:** Every file must be short, readable, and easy for every team member to explain line-by-line. No unnecessary abstractions, frameworks, or build toolchains.
- **Textual & visual fidelity to Mealy Machine theory:** Core `MealyMachine` class lives in pure Python (`mealy.py`) with zero HTTP/UI imports and implements $(Q, \Sigma, \Omega, \delta, \lambda, q_0)$ directly.
- **7 requested tabs/views** covering user guide, interactive machine, configuration/stock management, full transition/output table, live state graph + execution log (docked beside tabs 2, 6, 7 and viewable standalone), input sequence tester, and preset scenarios.
- **Rigorous verification:** Identify implicit invariants, prove them or handle counterexamples, and cover invariants + bug regressions with property tests in `pytest`.

### Non-Goals
- Word report (`MAU TRANG BIA.docx`) and presentation slides (explicitly excluded by user; will be handled separately later).
- Persistent database, user authentication, multi-tenant sessions, or production deployment setup.
- Modeling stock count inside the static state tuple $(b, s_1, s_2, \dots)$ (avoids exponential state explosion; stock changes regenerate the Mealy transition/output functions instead).

### Anti-Goals
- Mixing UI rendering or HTML templates into the Python backend (e.g., Jinja2/Streamlit).
- Introducing Node/npm/React/Vite build boilerplate in `frontend/`.
- Silently swallowing excess coins above `MAX_BALANCE` (violates money conservation).
- Hardcoding vending behavior in `if/else` statements detached from $\delta$ and $\lambda$ (the backend must execute through `MealyMachine`).

---

## 3. Global Constraints

- **Platform & Runtime:** Windows workspace (`Python 3.14` already has `fastapi`, `uvicorn`, `pydantic`, `pytest` installed). Avoid adding external PyPI or npm packages so setup works offline with existing packages.
- **Language:** UI labels, messages, guide, and scenario descriptions in clear **Vietnamese** (matching `AGENTS.md` and `note.md`). Code identifiers and test names may use clean English/snake_case.
- **Architecture:** `project/backend/` and `project/frontend/` must be runnable as two separate processes on separate ports (e.g., `uvicorn` on `127.0.0.1:8000`, static HTTP server on `127.0.0.1:5500`) with CORS enabled.
- **Excess Money Behavior (User Decision — Type B):** When `balance >= price` and a valid product is bought, the machine dispenses the item and **keeps the remaining change in the balance** ($q' = b - \text{price}$). Returning remaining money to `0k` happens explicitly via `REFUND`.
- **Tab 1 Scope (User Decision):** Brief introduction and software usage guide only (no DFA vs Moore comparison table inside Tab 1).

---

## 4. Approaches Considered

1. **Selected — Approach A: Python `FastAPI` JSON Backend + Vanilla `HTML/CSS/JS` Frontend + Lightweight Custom `SVG` Graph**
   - *Backend:* `mealy.py` (generic 6-tuple Mealy engine), `vending.py` (vending domain, config validation, dynamic $\delta/\lambda$ builder, preset scenarios), `api.py` (FastAPI endpoints).
   - *Frontend:* `index.html`, `styles.css`, `api.js`, `graph.js`, `app.js` using plain DOM + SVG.
   - *Trade-off:* Manual DOM rendering instead of reactive framework components, which for 7 simple views results in substantially less code, zero build steps, and zero `node_modules`.
2. **Rejected — Approach B: Python `FastAPI` + `React (Vite)` Frontend**
   - Adds `package.json`, `node_modules`, JSX/bundler complexity, violating "simplest possible code".
3. **Rejected — Approach C: `Node.js (Express)` Backend + Vanilla Frontend**
   - Loses alignment with the course's Python codebase (`practice/`) and installed `fastapi`/`pytest` environment.
4. **Rejected — Monolith Tkinter / Server-Side Templates (Jinja2/Streamlit)**
   - Violates web app + frontend/backend separation.

---

## 5. Architecture & Directory Structure

```text
project/
├── AGENTS.md
├── note.md
├── README.md                  # Run instructions (backend, frontend, pytest)
├── backend/
│   ├── __init__.py
│   ├── mealy.py               # Pure MealyMachine class (Q, Sigma, Omega, delta, lambda, q0)
│   ├── vending.py             # VendingMachine model, dynamic delta/lambda generator, scenarios
│   ├── api.py                 # FastAPI app + Pydantic schemas + CORS
│   └── tests/
│       ├── test_mealy.py      # MealyMachine unit + totality/determinism property tests
│       ├── test_vending.py    # Domain unit tests + invariant/property tests + scenario tests
│       └── test_api.py        # FastAPI TestClient contract & error-handling tests
└── frontend/
    ├── index.html             # App shell: 7 tabs + split layout for Tab 5 panel
    ├── styles.css             # Clean layout, machine panel, table badges, SVG styling
    ├── api.js                 # Typed/clean fetch helpers to backend URL
    ├── graph.js               # SVG state graph renderer + edge/node highlighting
    └── app.js                 # State sync & UI handlers for Tabs 1–7
```

---

## 6. Formal Mealy Machine Model & Invariants

### 6.1 Pure Mealy Engine (`backend/mealy.py`)
A deterministic complete Mealy Machine $M = (Q, \Sigma, \Omega, \delta, \lambda, q_0)$:
- `states: list[str]` ($Q$, ordered for display, e.g. `["0k", "5k", ..., "50k"]`)
- `input_alphabet: list[str]` ($\Sigma$, ordered, e.g. `["COIN_5K", ..., "BUY_AQUAFINA", ..., "REFUND"]`)
- `output_alphabet: set[str]` ($\Omega$, set of output event codes)
- `transitions: dict[tuple[str, str], str]` ($\delta: Q \times \Sigma \to Q$)
- `outputs: dict[tuple[str, str], MealyOutput]` ($\lambda: Q \times \Sigma \to \Omega$, where `MealyOutput` is an immutable dataclass carrying `code`, `message`, and structured metadata like `dispensed_product`, `refunded_amount`, `rejected_coin`, `missing_amount`)
- `initial_state: str` ($q_0 = \text{"0k"}$)
- `current_state: str`

Core methods on `MealyMachine`:
- `__post_init__` / validation: asserts `initial_state in states`, and **totality + closure**: for every `(q, s)` in `Q × Σ`, `(q, s)` exists in both `transitions` and `outputs`, and `transitions[(q, s)] in states`, and `outputs[(q, s)].code in output_alphabet`.
- `step(symbol: str) -> StepResult`: raises `ValueError` if `symbol not in input_alphabet`; otherwise looks up `next_state = transitions[(current_state, symbol)]` and `output = outputs[(current_state, symbol)]`, updates `current_state = next_state`, returns `StepResult(prev_state, symbol, next_state, output)`.
- `simulate(symbols: list[str], start_state: str | None = None) -> list[StepResult]`: pure trace simulation without mutating `self.current_state` (used for dry-run inspection or testing pure Mealy behavior).
- `reset() -> str`: sets `current_state = initial_state`.
- `transition_table() -> list[dict]`: exports structured rows for Tab 4 and graph data for Tab 5.

### 6.2 Vending Machine Domain (`backend/vending.py`)

**Default Configuration:**
- `step_unit = 5000` (5,000đ, fixed currency grid so states are concise and graph stays readable)
- `max_balance = 50000` (configurable: integer multiple of `5000`, `20000 <= max_balance <= 100000`)
- `denominations`: subset of `[5000, 10000, 20000]` (at least 1 enabled; default all 3)
- Default 4 products (code, Vietnamese name, price multiple of `5000`, initial stock $\ge 0$):
  - `AQUAFINA`: "Nước suối Aquafina", `5000`, stock `5`
  - `COCA`: "Coca-Cola", `10000`, stock `5`
  - `REDBULL`: "Red Bull", `15000`, stock `3`
  - `COFFEE`: "Cà phê sữa", `20000`, stock `2`
- Products can be edited (name, price $\in [5000, \text{max\_balance}]$ multiple of `5000`, stock $\ge 0$, enabled flag) or restocked in Tab 3.
  - Note: Disabled products (`enabled=False`) are excluded from $\Sigma$; enabled products with `stock == 0` remain in $\Sigma$ so users can test out-of-stock transitions in Tabs 2, 4, 5, 6, 7.

**State & Symbol Mapping:**
- $Q = \{ \text{f"{b // 1000}k"} \mid b \in \{0, 5000, \dots, \text{max\_balance}\} \}$, $q_0 = \text{"0k"}$.
- $\Sigma = [\text{f"COIN\_{d // 1000}K"} \text{ for } d \in \text{denominations}] + [\text{f"BUY\_{p.code}"} \text{ for } p \in \text{enabled\_products}] + [\text{"REFUND"}]$.
- $\Omega$ codes: `COIN_ACCEPTED`, `MAX_BALANCE_EXCEEDED`, `DISPENSE`, `INSUFFICIENT_FUNDS`, `OUT_OF_STOCK`, `REFUNDED`, `NO_BALANCE_TO_REFUND`.

**Generated Transition & Output Rules for $(\delta, \lambda)$ at state balance $b$:**
1. `COIN_d`:
   - If $b + d \le \text{max\_balance}$: $\delta = b + d$, $\lambda = \text{COIN\_ACCEPTED}$ (`+d`).
   - Else: $\delta = b$, $\lambda = \text{MAX\_BALANCE\_EXCEEDED}$ (coin $d$ returned immediately, `rejected_coin=d`).
2. `BUY_p`:
   - If `p.stock == 0`: $\delta = b$, $\lambda = \text{OUT\_OF\_STOCK}$.
   - Else if $b < p.\text{price}$: $\delta = b$, $\lambda = \text{INSUFFICIENT\_FUNDS}$ (`missing = p.price - b`).
   - Else (Type B — keep remainder): $\delta = b - p.\text{price}$, $\lambda = \text{DISPENSE}$ (`dispensed_product=p.code`, `remaining_balance=b - p.price`).
3. `REFUND`:
   - If $b == 0$: $\delta = 0$, $\lambda = \text{NO\_BALANCE\_TO\_REFUND}$ (`refunded=0`).
   - Else: $\delta = 0$, $\lambda = \text{REFUNDED}$ (`refunded=b`).

**Dynamic Rebuild Rule (Way 1) & Epoch Semantics `[Designer Call]`:**
- Whenever a `DISPENSE` step occurs, `p.stock` decrements by `1`, `sold_count[p]` increments by `1`, and `revenue += p.price`. If `p.stock` transitions from `1` to `0`, `VendingMachine` immediately regenerates the `MealyMachine` $(\delta, \lambda)$ preserving `current_state` so that subsequent `BUY_p` transitions in Tab 4 & Tab 5 reflect `OUT_OF_STOCK`.
- **`PUT /api/config` (Configuration Apply):** Validates all fields first (`max_balance`, `denominations`, product prices/stocks/enabled; on invalid inputs raises `ValueError` and mutates nothing). Saves the updated config as the machine's **configured baseline**, then starts a clean session epoch: sets `balance = 0` (`current_state = "0k"`), zeroes session financial counters (`total_inserted = revenue = total_refunded = total_rejected = 0`), sets `baseline_stock[p] = p.stock`, zeroes `restocked[p] = 0` and `sold_count[p] = 0`, clears `log` to an initial config-applied entry, and rebuilds `MealyMachine`.
- **`POST /api/restock` (Mid-Session Restock):** Adds `amount >= 0` to `p.stock` and `restocked[p]` *without* resetting `balance`, financial counters, or `sold_count`. Regenerates $(\delta, \lambda)$ preserving `current_state` (so out-of-stock products become buyable immediately).
- **`POST /api/reset` (Session Reset vs Factory Reset):**
  - Default session reset (`factory_reset=false`, used by header **Reset máy** and Tab 6 `reset_first`): resets `balance = 0` (`current_state = "0k"`), zeroes financial counters (`total_inserted = revenue = total_refunded = total_rejected = 0`), restores every product's `stock` back to the **last saved Tab 3 configured baseline** (`baseline_stock[p]`), zeroes `restocked[p] = 0` and `sold_count[p] = 0`, clears `log` to `[INIT]`, and rebuilds `MealyMachine`.
  - Factory reset (`factory_reset=true`, used by Tab 3 **Khôi phục mặc định**): restores factory-default configuration (`max_balance = 50000`, `denominations = [5000, 10000, 20000]`, default 4 products & stocks) as the new configured baseline and performs a clean session reset.
- **Tab 5 `Xóa log` button:** Clears only the execution log display/list (`log = []`) without altering `current_state`, `balance`, `stock`, or financial accounting counters.

### 6.3 Implicit Invariants & Counterexamples Found During Design

1. **Coin Overflow / Silent Loss (Counterexample from prior `683bc81` design):**
   - *Prior bug:* `min(b + coin, MAX_BALANCE)` turned `(40k, COIN_20K) -> 50k`, silently losing 10,000đ.
   - *Resolution & Invariant (Money Conservation):* Reject excess coin (`delta = b`, `rejected_coin = coin`). Within every session epoch (between `reset` / `config` / `scenario load` resets), at all times:
     $$\text{total\_inserted} = \text{balance} + \text{revenue} + \text{total\_refunded} + \text{total\_rejected}$$
     (where `total_inserted` increments by `d` on every `COIN_d` input, and `total_rejected` increments by `d` when `MAX_BALANCE_EXCEEDED`).
2. **Stock Exhaustion During Multi-Step Input Sequence (Counterexample for Pure Static Simulation):**
   - *Subtle bug:* If a user inputs `COIN_20K, BUY_COFFEE, BUY_COFFEE` when `COFFEE` starts at `stock=1`, a naive pure `MealyMachine.simulate()` using the initial $\delta$ table would falsely dispense `COFFEE` twice if stock wasn't tracked!
   - *Resolution & Invariant:* Sequence execution in `VendingMachine` MUST execute step-by-step through `VendingMachine.step(symbol)` (which updates `stock` and rebuilds `MealyMachine` when `stock` hits 0) rather than calling static `MealyMachine.simulate()`.
   - *Proof of Stock Conservation `[Designer Call]`:* Because direct stock edits (`PUT /api/config`, `reset`, `load_scenario`) start a clean epoch with `baseline_stock[p] = stock[p]`, `restocked[p] = 0`, `sold_count[p] = 0`, every within-epoch operation either leaves `stock[p]` unchanged, decrements `stock[p]` by 1 while incrementing `sold_count[p]` by 1 (`DISPENSE`), or adds `amount >= 0` to both `stock[p]` and `restocked[p]` (`restock`). Thus at every step within any epoch: $\forall p: \text{stock}[p] \ge 0$ and `baseline_stock[p] + restocked[p] == stock[p] + sold_count[p]`.
3. **Config Change Mid-Balance (Counterexample):**
   - *Subtle bug:* Lowering `max_balance` below `balance` or changing a product price while `balance > 0` could break `balance <= max_balance` or confuse accounting.
   - *Resolution:* `PUT /api/config` always starts a clean session epoch at `"0k"` (`balance = 0`, fresh counters & stock epoch) after validation succeeds.
4. **Totality, Closure, and State-Balance Sync Invariants:**
   - Every `(q, s)` in `Q × Σ` is defined; `delta(q, s) in Q`; `mealy.current_state == f"{balance // 1000}k"`; `0 <= balance <= max_balance`; `balance % 5000 == 0`.
5. **No Mutation on Invalid Input / Invalid Config:**
   - Unknown symbol (either single `step` or anywhere inside `run_sequence`) or invalid config leaves `balance`, `stock`, `revenue`, `current_state`, and `log` completely untouched (validate all symbols against $\Sigma$ before executing `run_sequence`).
6. **Table–Execution Equivalence Invariant:**
   - Before executing `step(s)` from state `q`, the `next_state` and `output.code` returned by `step(s)` ALWAYS equal the entry `(q, s)` currently displayed in `transition_table()`.

---

## 7. Backend REST API Contract (`backend/api.py`)

Single active in-memory `VendingMachine` instance managed by the FastAPI app (CORS enabled for `*` so separated frontend port works cleanly).

- `GET /api/state` → Full snapshot:
  - `current_state`, `balance`, `max_balance`, `denominations`, `products` (code, name, price, stock, enabled), `accounting` (`total_inserted`, `revenue`, `total_refunded`, `total_rejected`), `last_step`, `log` (ordered steps), `automaton_meta` (`num_states`, `num_inputs`, `states`, `alphabet`, `initial_state`).
- `POST /api/step` body `{"symbol": "COIN_10K"}` → Executes 1 step on live machine; returns `{step_result, state}` (400 if unknown symbol).
- `POST /api/run-sequence` body `{"symbols": [...], "reset_first": true, "dry_run": false}`:
  - Validates all symbols against current $\Sigma$ first (returns `400` without mutating state if any symbol is invalid).
  - If `dry_run == true`: clones current machine state/stock (or starts from reset if `reset_first`) to preview the exact trace without mutating the live Tab 2 machine.
  - If `dry_run == false`: runs directly on live machine (optionally resetting first) so Tab 5 graph & log update live.
  - Returns `{steps: [...], final_state, all_accepted_operations: bool, summary, state}`.
  *(Note: We expose `dry_run` flag or always run live when user wants Tab 5 to reflect it; Tab 6 defaults to running live with optional "Reset trước khi chạy" checkbox + step-by-step playback!)*
- `POST /api/reset` body `{"factory_reset": false}` → Starts a clean session epoch at `0k` (zeroes `balance` & financial counters, clears `log` to `[INIT]`, restores stock to current configured baseline or factory defaults if `factory_reset=true`); returns full `state`.
- `POST /api/clear-log` → Clears only `log` without mutating state, balance, stock, or accounting counters (used by Tab 5 `Xóa log`); returns `state`.
- `GET /api/table` → Returns `states`, `alphabet`, `initial_state`, `current_state`, and matrix rows `delta(q, s)` + `lambda(q, s)` for Tab 4 and graph edges for Tab 5.
- `PUT /api/config` → Updates configured baseline (`max_balance`, `denominations`, `products`), validates strictly (422/400 on invalid inputs), starts a fresh session epoch at `0k`, returns updated `state`.
- `POST /api/restock` body `{"code": "ALL" | product_code, "amount": int}` → Adds `amount >= 0` to product stock(s) without resetting `balance` or financial accounting, rebuilds $(\delta, \lambda)$, logs restock, returns `state`.
- `GET /api/scenarios` → Lists preset scenarios for Tab 7 (`id`, `title`, `description`, `stock_overrides`, `symbols`, `expected_highlight`).
- `POST /api/scenarios/{scenario_id}/load` `[Designer Call]` → Loads the **factory-default** machine configuration plus the scenario's `stock_overrides` (e.g., `COCA.stock = 0` for "hết hàng") as a clean session at `0k`, and returns `{state, scenario}` ready for **Chạy toàn bộ** or **Chạy từng bước** in Tab 7 + Tab 5. (Note: Does not silently preserve incompatible custom Tab 3 prices/denominations; Tab 7 shows a clear notice about loading standard configuration.)

---

## 8. Frontend 7-Tab UI (`project/frontend/`)

### Layout & Navigation
- Top header showing app title, live backend connection badge, current Mealy state badge (`q = 0k`, `Số dư: 0đ`), and global **Reset máy** button.
- 7-tab navigation bar:
  1. `1. Hướng dẫn`
  2. `2. Máy bán hàng`
  3. `3. Cấu hình & Quản lý`
  4. `4. Bảng chuyển trạng thái`
  5. `5. Đồ thị & Nhật ký`
  6. `6. Kiểm thử chuỗi`
  7. `7. Kịch bản mẫu`
- **Split-view rule (`AGENTS.md` #5):** Whenever active tab is **2, 6, or 7**, the page renders a two-column split layout:
  - Left column: active tab content (2, 6, or 7).
  - Right column: persistent **Panel 5 (Đồ thị trạng thái SVG + Nhật ký bước chạy)** synchronized automatically after every API call.
  - Clicking **Tab 5** directly shows the SVG state graph and execution log in full width.

### Tab Specifications
- **Tab 1 — Giới thiệu & Hướng dẫn sử dụng:** Concise overview of the Mealy Machine Vending Machine demo + step-by-step usage guide for Tabs 2–7 (no DFA/Moore comparison per user instruction).
- **Tab 2 — UI máy bán hàng tương tác:**
  - Simulated LCD screen showing `Trạng thái hiện tại (q)`, `Số dư`, and last output message $\lambda(q, \sigma)$.
  - Product grid (name, price, remaining stock badge, `HẾT HÀNG` badge when `stock == 0`, buy button sending `BUY_<code>`).
  - Coin slot buttons (`Nạp 5k`, `Nạp 10k`, `Nạp 20k` — dynamically shown based on enabled denominations) + `Hoàn tiền (REFUND)`.
  - Dispenser tray showing last dispensed product and refunded/returned coin notification + accounting summary (`Đã nạp`, `Doanh thu`, `Hoàn/Trả lại`).
- **Tab 3 — Cấu hình & Quản lý máy:**
  - Form to edit `MAX_BALANCE` (step `5,000đ`), accepted coin denominations (`5k`, `10k`, `20k`), and each product's price (`5,000đ` increments), stock quantity, and enabled toggle.
  - Quick buttons: `Lưu cấu hình`, `Nạp đầy kho (+5)`, `Khôi phục mặc định`.
  - Inline validation error display if invalid values submitted.
- **Tab 4 — Bảng chuyển trạng thái:**
  - Matrix with rows = states $q \in Q$ (marking `→ 0k` start state and highlighting active `current_state` row) and columns = inputs $\sigma \in \Sigma$.
  - Each cell displays `→ next_state` and color-coded short output $\lambda(q, \sigma)$ label. Highlights the exact last-triggered cell `(prev_state, symbol)`.
  - Optional column group filter (`Tất cả` / `Nạp xu` / `Mua hàng` / `Hoàn tiền`) to keep wide tables readable.
- **Tab 5 — Đồ thị trạng thái & Nhật ký bước chạy:**
  - **SVG State Graph (`graph.js`):** Arranges states `0k..MAX` cleanly in an ellipse/circular layout with `start → 0k` marker, active state highlighted, and the most recent transition edge highlighted with label `σ / λ`.
  - **Edge Density Toggle (builder-safe readability):** Switch between *Chế độ gọn* (shows edges from `current_state`, last-traversed edge, and coin-up backbone — prevents 88-edge clutter) and *Lọc theo ký hiệu $\sigma$* / *Tất cả cung*.
  - **Execution Log:** Scrollable step table (`#`, `q trước`, `Input σ`, `q sau`, `Output λ`, `Thông báo`), auto-scrolled/highlighted on latest step, with `Xóa log` button (`POST /api/clear-log`, clears log display without altering machine state).
- **Tab 6 — Kiểm thử chuỗi đầu vào:**
  - Text input accepting comma/space-separated symbols (e.g., `COIN_10K, COIN_10K, BUY_REDBULL, REFUND`) plus clickable symbol chips to build a sequence without typing errors.
  - Checkbox `Reset máy về 0k trước khi chạy`.
  - Buttons: `Chạy toàn bộ`, `Nạp vào trình chạy từng bước` + `Bước tiếp theo (Step)` (each click executes one symbol via `/api/step`, updating Panel 5 live!).
  - Trace result table showing each step's `(prev_state, input, next_state, output, status)` and summary count (số bước thành công vs từ chối/cảnh báo).
- **Tab 7 — Kịch bản có sẵn:**
  - Cards for preset scenarios:
    1. *Mua thành công vừa đủ tiền* (`COIN_10K -> BUY_COCA`)
    2. *Mua khi dư tiền (Kiểu B)* (`COIN_20K -> BUY_REDBULL -> REFUND`)
    3. *Mua nhiều món từ 1 lần nạp* (`COIN_20K -> BUY_COCA -> BUY_AQUAFINA -> REFUND`)
    4. *Thiếu tiền* (`COIN_5K -> BUY_COFFEE`)
    5. *Sản phẩm hết hàng* (sets `COCA` stock = 0, runs `COIN_10K -> BUY_COCA -> REFUND`)
    6. *Vượt mức số dư tối đa* (`COIN_20K -> COIN_20K -> COIN_20K`)
    7. *Hoàn tiền lúc 0k & lúc có tiền* (`REFUND -> COIN_5K -> REFUND`)
  - Each scenario offers `Chạy ngay` or `Chạy từng bước` (stepping interactively while watching Panel 5 graph + log). Tab 7 displays a clear note that loading a preset scenario initializes the standard machine configuration (with scenario-specific stock overrides when applicable) so every preset sequence executes reliably.

---

## 9. Verification & Property-Based Testing Strategy

All tests run via `pytest` from `project/backend/tests/` (no extra dependencies required; deterministic + seeded randomized property generators using Python `random.Random` & `itertools.product`):
1. **Mealy Engine Tests (`test_mealy.py`):**
   - Formal invariants: totality, closure ($\delta(q, \sigma) \in Q$), determinism, invalid symbol rejection without mutation, `simulate()` purity.
2. **Vending Machine Property & Invariant Tests (`test_vending.py`):**
   - Randomized fuzz sequences (e.g., 200+ random action sequences up to length 50 including coins, buys, refunds, restocks, resets, and config reloads) asserting ALL invariants hold after *every single step* (and resetting session epoch verification cleanly whenever `reset` / `config` / `load_scenario` starts a new epoch):
     - **Money conservation:** `total_inserted == balance + revenue + total_refunded + total_rejected`
     - **Stock conservation:** `baseline_stock[p] + restocked[p] == stock[p] + sold_count[p]` and `stock[p] >= 0`
     - **State-balance sync:** `current_state == f"{balance // 1000}k"` and `0 <= balance <= max_balance`
     - **Stock-transition sync:** `stock[p] == 0` iff all transitions for `BUY_p` output `OUT_OF_STOCK`
     - **Table-execution equivalence:** `step(s)` matches `transition_table()` entry for `(q, s)`
   - Explicit counterexample/regression tests (every bug fixed during implementation gets a permanent property/regression test in `test_vending.py`).
3. **API Integration Tests (`test_api.py`):**
   - Exercises all endpoints (`/api/state`, `/api/step`, `/api/run-sequence`, `/api/reset`, `/api/table`, `/api/config`, `/api/restock`, `/api/scenarios`) via `fastapi.testclient.TestClient`, including invalid inputs and mid-balance config updates.

---

## 10. Left to the Builder

- Exact CSS color palette, visual polish of the vending machine illustration, and exact SVG arrow curvature geometry.
- Exact wording of Vietnamese UI helper texts and Tab 1 instructions.
- CORS headers configuration details and convenience startup commands in `project/README.md`.
