# Vending Machine Mealy Automaton Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a cleanly separated Python/FastAPI Mealy Machine backend and Vanilla HTML/CSS/JS + SVG 7-tab web frontend demonstrating a Vending Machine automaton with property-based invariant verification.

**Architecture:** `project/backend/` houses a pure 6-tuple `MealyMachine` engine (`mealy.py`), a `VendingMachine` domain layer that dynamically builds $(\delta, \lambda)$ from config and stock (`vending.py`), and a FastAPI JSON REST API (`api.py`). `project/frontend/` is a standalone static web app (`index.html`, `styles.css`, `api.js`, `graph.js`, `app.js`) served on a separate port with a 2-column split layout pinning Tab 5 (SVG state graph + execution log) beside Tabs 2, 6, and 7.

**Tech Stack:** Python 3.14 (`fastapi`, `uvicorn`, `pydantic`, `pytest`), Vanilla ES Modules (`HTML5`, `CSS3`, `JS`, `SVG`), Node v26 (`node --test` for pure JS helper tests).

**Spec:** `docs/superpowers/specs/2026-12-13-vending-machine-mealy-design.md`

## Global Constraints

- Strict backend/frontend separation (`project/backend/` vs `project/frontend/`), runnable as two independent processes (`uvicorn` on `127.0.0.1:8000` with CORS `*`, static server on `127.0.0.1:5500`).
- Minimal, readable code with zero new PyPI/npm dependencies and zero frontend build step.
- Pure Python `MealyMachine` in `project/backend/mealy.py` must have zero FastAPI/HTTP/UI imports.
- All UI labels, Vietnamese messages, guide text (Tab 1: brief intro & software usage guide only, no DFA/Moore comparison), and Tab 7 scenario descriptions are in Vietnamese.
- Type B excess money rule: `BUY_p` when `stock > 0` and `balance >= price` sets `balance = balance - price` (keeps change in balance); returning remaining money to `0k` uses `REFUND`.
- Excess coin above `max_balance` is rejected (`delta = b`, `rejected_coin = d`, never truncated/lost).

## Review Focus

1. **Empty or invalid `symbols` in `POST /api/run-sequence`:** `run_sequence([])` must succeed cleanly (`steps == []`, `all_accepted_operations == True`), while any sequence containing an unknown symbol (e.g. `["COIN_10K", "BOGUS"]` even with `reset_first=True`) must reject with `ValueError` / HTTP `400` *before* resetting or mutating `balance`, `stock`, `revenue`, or `log` — pinned in Tasks 1, 2, 3.
2. **Invalid Tab 3 configuration boundaries:** Disabling all products (`enabled=[]`), setting `max_balance` below any product's `price`, non-`5000` multiples, or negative stock must fail with `ValueError` / HTTP `400`/`422` and zero mutation — pinned in Tasks 2, 3.
3. **Mid-session `POST /api/restock` boundaries and recovery:** Negative `amount`, non-integer `amount`, or unknown `code` must fail without mutation; restocking an out-of-stock product while `balance > 0` must preserve `balance` and immediately flip `BUY_p` from `OUT_OF_STOCK` back to `DISPENSE`/`INSUFFICIENT_FUNDS` — pinned in Tasks 2, 3.
4. **Mid-sequence stock exhaustion & `dry_run` fidelity:** `run_sequence(["COIN_20K", "COIN_20K", "BUY_COFFEE", "BUY_COFFEE"])` when `COFFEE.stock == 1` must dispense once and output `OUT_OF_STOCK` on the second `BUY_COFFEE` (in both `dry_run=False` and `dry_run=True`), and `dry_run=True` with `reset_first=True` must not mutate the live machine — pinned in Tasks 2, 3.
5. **Frontend XSS safety & dynamic graph geometry across `20k..100k`:** User-editable product names from Tab 3 must render via `textContent` (never raw HTML interpolation), and `graph.js` must compute valid non-overlapping node positions and self-loop arcs for any $|Q| \in [5, 21]$ — pinned in Tasks 4, 5.

---

### Task 1: Pure Mealy Machine Engine (`project/backend/mealy.py`)

**Files:**
- Create: `project/pytest.ini`
- Create: `project/backend/__init__.py`
- Create: `project/backend/mealy.py`
- Create: `project/backend/tests/__init__.py`
- Create: `project/backend/tests/test_mealy.py`

**Interfaces:**
- Produces in `backend.mealy`:
  - `MealyOutput(code: str, message: str, dispensed_product: str | None = None, refunded_amount: int = 0, rejected_coin: int = 0, missing_amount: int = 0, remaining_balance: int = 0)` (`@dataclass(frozen=True)`, method `to_dict(self) -> dict[str, Any]`)
  - `StepResult(prev_state: str, symbol: str, next_state: str, output: MealyOutput)` (`@dataclass(frozen=True)`, method `to_dict(self) -> dict[str, Any]`)
  - `MealyMachine(states: list[str], input_alphabet: list[str], output_alphabet: set[str], transitions: dict[tuple[str, str], str], outputs: dict[tuple[str, str], MealyOutput], initial_state: str)`
    - `.step(self, symbol: str) -> StepResult`
    - `.simulate(self, symbols: list[str], start_state: str | None = None) -> list[StepResult]`
    - `.reset(self, state: str | None = None) -> str`
    - `.transition_table(self) -> list[dict[str, Any]]`

- [ ] **Step 1: Create package markers and `project/pytest.ini`**

Create empty `project/backend/__init__.py` and `project/backend/tests/__init__.py`. Write `project/pytest.ini`:
```ini
[pytest]
pythonpath = .
testpaths = backend/tests
```

- [ ] **Step 2: Write the failing unit & property tests in `project/backend/tests/test_mealy.py`**

Include these exact tests:
```python
import random
import pytest
from backend.mealy import MealyMachine, MealyOutput, StepResult


def _make_sample_mealy() -> MealyMachine:
    states = ["0k", "5k", "10k"]
    alphabet = ["COIN_5K", "BUY_5K", "REFUND"]
    output_alphabet = {"ACCEPTED", "DISPENSE", "INSUFFICIENT", "REFUNDED", "NOOP"}
    transitions = {
        ("0k", "COIN_5K"): "5k", ("0k", "BUY_5K"): "0k", ("0k", "REFUND"): "0k",
        ("5k", "COIN_5K"): "10k", ("5k", "BUY_5K"): "0k", ("5k", "REFUND"): "0k",
        ("10k", "COIN_5K"): "10k", ("10k", "BUY_5K"): "5k", ("10k", "REFUND"): "0k",
    }
    outputs = {
        ("0k", "COIN_5K"): MealyOutput("ACCEPTED", "+5k"),
        ("0k", "BUY_5K"): MealyOutput("INSUFFICIENT", "Thieu 5k", missing_amount=5000),
        ("0k", "REFUND"): MealyOutput("NOOP", "0k"),
        ("5k", "COIN_5K"): MealyOutput("ACCEPTED", "+5k"),
        ("5k", "BUY_5K"): MealyOutput("DISPENSE", "Nha hang", dispensed_product="WATER", remaining_balance=0),
        ("5k", "REFUND"): MealyOutput("REFUNDED", "Hoan 5k", refunded_amount=5000),
        ("10k", "COIN_5K"): MealyOutput("NOOP", "Max", rejected_coin=5000),
        ("10k", "BUY_5K"): MealyOutput("DISPENSE", "Nha hang", dispensed_product="WATER", remaining_balance=5000),
        ("10k", "REFUND"): MealyOutput("REFUNDED", "Hoan 10k", refunded_amount=10000),
    }
    return MealyMachine(states, alphabet, output_alphabet, transitions, outputs, "0k")


def test_mealy_validates_totality_closure_and_initial_state():
    m = _make_sample_mealy()
    bad_transitions = dict(m.transitions)
    del bad_transitions[("10k", "REFUND")]
    with pytest.raises(ValueError):
        MealyMachine(m.states, m.input_alphabet, m.output_alphabet, bad_transitions, m.outputs, "0k")

    bad_target = dict(m.transitions, **{("0k", "REFUND"): "99k"})
    with pytest.raises(ValueError):
        MealyMachine(m.states, m.input_alphabet, m.output_alphabet, bad_target, m.outputs, "0k")

    bad_output = dict(m.outputs, **{("0k", "REFUND"): MealyOutput("UNKNOWN", "bad")})
    with pytest.raises(ValueError):
        MealyMachine(m.states, m.input_alphabet, m.output_alphabet, m.transitions, bad_output, "0k")

    with pytest.raises(ValueError):
        MealyMachine(m.states, m.input_alphabet, m.output_alphabet, m.transitions, m.outputs, "99k")


def test_mealy_step_reset_and_invalid_symbol_no_mutation():
    m = _make_sample_mealy()
    res = m.step("COIN_5K")
    assert isinstance(res, StepResult)
    assert res.prev_state == "0k" and res.next_state == "5k"
    assert m.current_state == "5k"

    with pytest.raises(ValueError):
        m.step("INVALID")
    assert m.current_state == "5k"

    assert m.reset() == "0k"
    assert m.current_state == "0k"


def test_mealy_simulate_is_pure_and_rejects_bad_sequence_upfront():
    m = _make_sample_mealy()
    m.step("COIN_5K")
    assert m.simulate([]) == []
    trace = m.simulate(["COIN_5K", "BUY_5K"], start_state="0k")
    assert [r.next_state for r in trace] == ["5k", "0k"]
    assert m.current_state == "5k"

    with pytest.raises(ValueError):
        m.simulate(["COIN_5K", "BAD_SYM"])
    assert m.current_state == "5k"


def test_mealy_property_totality_closure_and_table_equivalence():
    rng = random.Random(42)
    for trial in range(30):
        n_states = rng.randint(2, 6)
        n_syms = rng.randint(2, 5)
        states = [f"q{i}" for i in range(n_states)]
        alphabet = [f"s{j}" for j in range(n_syms)]
        out_alpha = {"A", "B", "C"}
        trans = {(q, s): rng.choice(states) for q in states for s in alphabet}
        outs = {(q, s): MealyOutput(rng.choice(sorted(out_alpha)), f"{q}-{s}") for q in states for s in alphabet}
        m = MealyMachine(states, alphabet, out_alpha, trans, outs, states[0])
        for _ in range(40):
            sym = rng.choice(alphabet)
            table_before = {row["state"]: row["cells"] for row in m.transition_table()}
            q_before = m.current_state
            step_res = m.step(sym)
            cell = table_before[q_before][sym]
            assert step_res.next_state == cell["next_state"]
            assert step_res.output.code == cell["output"]["code"]
            assert m.current_state in states
```

- [ ] **Step 3: Run pytest to verify tests fail**

Run from `project/`: `python -m pytest backend/tests/test_mealy.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'backend.mealy'`.

- [ ] **Step 4: Implement `project/backend/mealy.py`**

Implement `MealyOutput`, `StepResult`, and `MealyMachine` matching the Interfaces block:
- Use `@dataclass(frozen=True)` for `MealyOutput` and `StepResult`, using `dataclasses.asdict` in `to_dict()`.
- In `MealyMachine.__init__`, validate non-empty unique `states`, non-empty unique `input_alphabet`, `initial_state in states`, and completeness/closure across `itertools.product(states, input_alphabet)` (every pair exists in both `transitions` and `outputs`, target in `states_set`, output code in `output_alphabet`). Store `self.current_state = initial_state`.
- In `step`, check `symbol in self._alphabet_set` before reading dicts or mutating `self.current_state`.
- In `simulate`, resolve `state = self.current_state if start_state is None else start_state`, validate `state in self._states_set` and EVERY `sym in self._alphabet_set` before iterating, and return `list[StepResult]` without modifying `self.current_state`.
- In `transition_table`, return list of dicts in `self.states` order: `{"state": q, "is_start": q == self.initial_state, "is_current": q == self.current_state, "cells": {s: {"next_state": ..., "output": ...} for s in self.input_alphabet}}`.

- [ ] **Step 5: Run pytest to verify tests pass**

Run from `project/`: `python -m pytest backend/tests/test_mealy.py -v`
Expected: `4 passed`.

- [ ] **Step 6: Commit Task 1**

```bash
git add project/pytest.ini project/backend/__init__.py project/backend/mealy.py project/backend/tests/__init__.py project/backend/tests/test_mealy.py
git commit -m "feat(backend): add pure 6-tuple MealyMachine engine with totality tests"
```

---

### Task 2: Vending Machine Domain, Dynamic $\delta/\lambda$, Scenarios & Property Invariants (`project/backend/vending.py`)

**Files:**
- Create: `project/backend/vending.py`
- Create: `project/backend/tests/test_vending.py`

**Interfaces:**
- Consumes from `backend.mealy`: `MealyMachine`, `MealyOutput`, `StepResult`
- Produces in `backend.vending`:
  - Constants: `STEP_UNIT = 5000`, `ALLOWED_DENOMINATIONS = (5000, 10000, 20000)`, `MIN_MAX_BALANCE = 20000`, `MAX_MAX_BALANCE = 100000`, `DEFAULT_MAX_BALANCE = 50000`
  - `ProductConfig(code: str, name: str, price: int, stock: int, enabled: bool = True)` (`.to_dict() -> dict[str, Any]`)
  - `MachineConfig(max_balance: int, denominations: list[int], products: list[ProductConfig])` (`.to_dict() -> dict[str, Any]`)
  - `ScenarioPreset(id: str, title: str, description: str, stock_overrides: dict[str, int], symbols: list[str], expected_highlight: str)` (`.to_dict() -> dict[str, Any]`)
  - `default_machine_config() -> MachineConfig`
  - `VendingMachine(config: MachineConfig | None = None)`
    - `.step(self, symbol: str) -> dict[str, Any]`
    - `.run_sequence(self, symbols: list[str], reset_first: bool = True, dry_run: bool = False) -> dict[str, Any]`
      - Returns `{"steps": list[dict], "final_state": str, "final_balance": int, "all_accepted_operations": bool, "summary": dict[str, Any], "state": dict[str, Any]}`
      - `all_accepted_operations` is `True` iff all executed step output codes are in `{"COIN_ACCEPTED", "DISPENSE", "REFUNDED"}`.
    - `.reset(self, factory_reset: bool = False) -> dict[str, Any]`
    - `.clear_log(self) -> dict[str, Any]`
    - `.update_config(self, new_config: MachineConfig) -> dict[str, Any]`
    - `.restock(self, code: str, amount: int) -> dict[str, Any]`
    - `.list_scenarios(self) -> list[dict[str, Any]]`
    - `.load_scenario(self, scenario_id: str) -> dict[str, Any]` (returns `{"state": dict[str, Any], "scenario": dict[str, Any]}`)
    - `.get_state(self) -> dict[str, Any]` returning `{current_state, balance, max_balance, denominations, products, accounting: {total_inserted, revenue, total_refunded, total_rejected}, last_step, log, automaton_meta: {num_states, num_inputs, states, alphabet, initial_state}, stock_tracking: {code: {baseline, restocked, sold, current}}}`
    - `.get_table(self) -> dict[str, Any]` returning `{states: list[str], alphabet: list[str], initial_state: str, current_state: str, rows: list[dict]}` (where `rows` comes from `self.mealy.transition_table()`)

- [ ] **Step 1: Write failing tests in `project/backend/tests/test_vending.py`**

Cover every scenario, counterexample, Review Focus #1–4, and the 250-sequence property invariant fuzzer:
- `test_type_b_excess_money_keeps_remainder_and_refunds`: `COIN_20K -> BUY_REDBULL -> REFUND`, asserting intermediate balance `5000` (`"5k"`), `dispensed_product == "REDBULL"`, `refunded_amount == 5000`, final state `"0k"`.
- `test_max_balance_overflow_rejects_coin_without_losing_money`: `COIN_20K`, `COIN_20K`, `COIN_20K` (at `40k`, third coin yields `MAX_BALANCE_EXCEEDED`, `rejected_coin == 20000`, `balance == 40000`, `total_inserted == 60000`, `total_rejected == 20000`).
- `test_mid_sequence_stock_exhaustion_and_dry_run_isolation`: set `COFFEE` stock to `1` via `update_config`; run `COIN_20K, COIN_20K, BUY_COFFEE, BUY_COFFEE` first with `dry_run=True` (asserting step 3 `DISPENSE`, step 4 `OUT_OF_STOCK`, and live machine still at `0k` with `COFFEE.stock == 1`), then with `dry_run=False` (asserting live `COFFEE.stock == 0`, `table["rows"]` now has `OUT_OF_STOCK` across all states for `BUY_COFFEE`).
- `test_run_sequence_empty_and_invalid_symbol_no_mutation`: start at `10k` (`COIN_10K`); verify `run_sequence([], reset_first=False)` returns `steps == []`, `all_accepted_operations is True`, `balance == 10000`; verify `run_sequence(["COIN_5K", "BOGUS"], reset_first=True)` raises `ValueError` and leaves `balance == 10000`, `log` length unchanged.
- `test_update_config_validation_rejects_bad_configs_without_mutation`: test `enabled=[]` (all products disabled), `max_balance=15000`, `max_balance=12000` (not multiple of 5000), `max_balance=20000` when a configured product has `price=25000` (exceeding `max_balance`), `denominations=[]`, `denominations=[1000]`, `stock=-1`, blank product name -> all raise `ValueError` leaving config, balance, stock untouched.
- `test_restock_validation_and_recovery_while_balance_positive`: drain `AQUAFINA` stock to `0` while keeping `balance == 5000`; assert `restock("AQUAFINA", -1)` and `restock("UNKNOWN", 2)` raise `ValueError` without mutating; then `restock("AQUAFINA", 3)` preserves `balance == 5000` and flips `get_table()` `("5k", "BUY_AQUAFINA")` back to `DISPENSE -> 0k`; test `restock("ALL", 2)`.
- `test_all_seven_scenarios_load_and_run_cleanly`: modify Tab 3 config first (custom prices/denominations), then iterate `list_scenarios()` (`len == 7`), call `load_scenario(sc["id"])` and `run_sequence(sc["symbols"], reset_first=False)`; verify standard config restored (`max_balance == 50000`), `out_of_stock` scenario outputs `OUT_OF_STOCK`, `excess_money` reaches `5k` then `REFUND -> 0k`, `over_max` outputs `MAX_BALANCE_EXCEEDED`, `insufficient` outputs `INSUFFICIENT_FUNDS`.
- `test_property_fuzz_all_invariants_across_250_sequences`: seeded `random.Random(20261213)`, 250 sequences of up to 50 mixed operations (`step` on `alphabet`, `restock`, `reset`, `update_config` with valid random configs, `load_scenario`, `clear_log`), checking **after every single step**:
  1. `total_inserted == balance + revenue + total_refunded + total_rejected`
  2. For every product `p`: `baseline_stock[p] + restocked[p] == p.stock + sold_count[p]` and `p.stock >= 0`
  3. `mealy.current_state == f"{balance // 1000}k"` and `0 <= balance <= max_balance` and `balance % 5000 == 0`
  4. For every product `p` with `enabled=True`: `p.stock == 0` iff every state row in `get_table()` has `BUY_{p.code}` output `OUT_OF_STOCK`
  5. Table-execution equivalence: snapshot `table_before[q][sym]` matches `step(sym)` `(next_state, output.code)`.

- [ ] **Step 2: Run pytest to verify failure**

Run from `project/`: `python -m pytest backend/tests/test_vending.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'backend.vending'`.

- [ ] **Step 3: Implement `project/backend/vending.py`**

Follow Spec Section 6.2 & 6.3 cleanly:
- Keep `_build_mealy` pure in terms of reading current `config` and `stock` to populate `(Q, Σ, Ω, δ, λ, q0)` and construct `MealyMachine`.
- Track `self._baseline_config` (last saved Tab 3 config or factory default), `self._active_products` (dict by `code`), `self._baseline_stock`, `self._restocked`, `self._sold_count`, `self.balance`, and accounting counters (`total_inserted`, `revenue`, `total_refunded`, `total_rejected`).
- In `run_sequence`:
  - If `dry_run`: clone with `copy.deepcopy(self)`, run `clone.run_sequence(symbols, reset_first=reset_first, dry_run=False)`, and return result.
  - Otherwise: validate all `symbols` against `self.mealy.input_alphabet` FIRST before calling `self.reset()` or `self.step()`.
- Include all 7 preset scenarios with clear Vietnamese titles/descriptions matching Spec Section 8 Tab 7:
  1. `exact_purchase`: `["COIN_10K", "BUY_COCA"]`
  2. `excess_money`: `["COIN_20K", "BUY_REDBULL", "REFUND"]`
  3. `multi_purchase`: `["COIN_20K", "BUY_COCA", "BUY_AQUAFINA", "REFUND"]`
  4. `insufficient_funds`: `["COIN_5K", "BUY_COFFEE"]`
  5. `out_of_stock`: `stock_overrides={"COCA": 0}`, `["COIN_10K", "BUY_COCA", "REFUND"]`
  6. `over_max_balance`: `["COIN_20K", "COIN_20K", "COIN_20K"]`
  7. `refund_cases`: `["REFUND", "COIN_5K", "REFUND"]`
- Expose `get_state()` returning exact keys specified in Spec Section 7 (`current_state`, `balance`, `max_balance`, `denominations`, `products`, `accounting`, `last_step`, `log`, `automaton_meta`, plus `stock_tracking` dict `{code: {"baseline", "restocked", "sold", "current"}}` so property tests and debugging can verify Stock Conservation directly).

- [ ] **Step 4: Run pytest to verify Task 2 passes**

Run from `project/`: `python -m pytest backend/tests/test_vending.py -v`
Expected: `8 passed` (all unit, scenario, Review Focus, and 250-run property fuzz tests pass).

- [ ] **Step 5: Commit Task 2**

```bash
git add project/backend/vending.py project/backend/tests/test_vending.py
git commit -m "feat(backend): add VendingMachine Mealy domain, scenarios, and property tests"
```

---

### Task 3: FastAPI REST API (`project/backend/api.py`)

**Files:**
- Create: `project/backend/api.py`
- Create: `project/backend/tests/test_api.py`

**Interfaces:**
- Consumes from `backend.vending`: `VendingMachine`, `MachineConfig`, `ProductConfig`
- Produces in `backend.api`:
  - `create_app(machine: VendingMachine | None = None) -> FastAPI`
  - `app: FastAPI`
  - Endpoints:
    - `GET /api/state` -> `dict`
    - `POST /api/step` (`{"symbol": str}`) -> `{"step_result": dict, "state": dict}` (`400` on invalid symbol)
    - `POST /api/run-sequence` (`{"symbols": list[str], "reset_first": bool = True, "dry_run": bool = False}`) -> `dict` (`400` on invalid symbol)
    - `POST /api/reset` (`{"factory_reset": bool = False}`) -> `dict` (full `state`)
    - `POST /api/clear-log` -> `dict` (full `state`)
    - `GET /api/table` -> `dict`
    - `PUT /api/config` (`{"max_balance": int, "denominations": list[int], "products": list[ProductConfigPayload]}`) -> `dict` (full `state`, `400`/`422` on validation error)
    - `POST /api/restock` (`{"code": str, "amount": int}`) -> `dict` (full `state`, `400`/`422` on validation error)
    - `GET /api/scenarios` -> `{"scenarios": list[dict]}`
    - `POST /api/scenarios/{scenario_id}/load` -> `{"state": dict, "scenario": dict}` (`404` on unknown scenario id)

- [ ] **Step 1: Write failing API tests in `project/backend/tests/test_api.py`**

Using `fastapi.testclient.TestClient`, test:
- `test_api_state_step_table_and_cors`: `GET /api/state`, `POST /api/step` with `Origin: http://127.0.0.1:5500` checking `access-control-allow-origin`, `GET /api/table`, and `400` on unknown symbol without mutating state.
- `test_api_run_sequence_dry_run_empty_and_invalid`: `POST /api/run-sequence` with `dry_run=True` + mid-sequence stock=1 exhaustion, empty `[]`, and invalid symbol `["COIN_10K", "BAD"]` returning `400` with no live state mutation.
- `test_api_reset_vs_clear_log`: buy item -> `POST /api/clear-log` preserves `balance`, `revenue`, `stock` while clearing `log`; `POST /api/reset` (`factory_reset=False`) resets to `0k` & configured stock; `factory_reset=True` restores factory config.
- `test_api_config_validation_and_restock`: `PUT /api/config` with invalid `max_balance` or all disabled products returns `400`/`422` without mutation; valid `PUT /api/config` updates baseline and resets to `0k`; `POST /api/restock` with `-1` or unknown code returns `400`/`422`; valid `POST /api/restock` preserves `balance > 0`.
- `test_api_scenarios_list_and_load`: `GET /api/scenarios` returns 7 presets; `POST /api/scenarios/out_of_stock/load` resets custom config to factory default + `COCA.stock == 0`; unknown scenario id returns `404`.

- [ ] **Step 2: Run pytest to verify failure**

Run from `project/`: `python -m pytest backend/tests/test_api.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'backend.api'`.

- [ ] **Step 3: Implement `project/backend/api.py`**

- Define Pydantic `BaseModel` schemas for request bodies (`StepRequest`, `RunSequenceRequest`, `ResetRequest`, `ProductConfigPayload`, `ConfigUpdateRequest`, `RestockRequest`).
- Add `CORSMiddleware(allow_origins=["*"], allow_credentials=False, allow_methods=["*"], allow_headers=["*"])`.
- Catch `ValueError` in domain calls and raise `HTTPException(status_code=400, detail=str(exc))` and `KeyError` in scenario lookup to `HTTPException(status_code=404, detail=str(exc))`.

- [ ] **Step 4: Run full backend test suite**

Run from `project/`: `python -m pytest -v`
Expected: All tests across `test_mealy.py`, `test_vending.py`, and `test_api.py` PASS.

- [ ] **Step 5: Commit Task 3**

```bash
git add project/backend/api.py project/backend/tests/test_api.py
git commit -m "feat(backend): add FastAPI REST endpoints with CORS and integration tests"
```

---

### Task 4: Frontend Shell, API Client & SVG State Graph (`project/frontend/`)

**Files:**
- Create: `project/frontend/index.html`
- Create: `project/frontend/styles.css`
- Create: `project/frontend/api.js`
- Create: `project/frontend/graph.js`
- Create: `project/frontend/tests/test_graph.mjs`

**Interfaces:**
- `api.js` exports: `API_BASE`, `fetchState()`, `postStep(symbol)`, `postRunSequence(symbols, resetFirst, dryRun)`, `postReset(factoryReset)`, `postClearLog()`, `fetchTable()`, `putConfig(config)`, `postRestock(code, amount)`, `fetchScenarios()`, `postLoadScenario(scenarioId)`
- `graph.js` exports:
  - `computeNodePositions(states: string[], width: number, height: number) -> Record<string, {x: number, y: number, index: number}>`
  - `filterGraphEdges(tableData: {states: string[], alphabet: string[], initial_state: string, current_state: string, rows: Array<object>}, mode: "compact" | "by_symbol" | "all", symbolFilter: string, lastStep: object | null) -> Array<{from: string, to: string, symbol: string, code: string, label: string, isLast: boolean}>`
  - `parseSequenceInput(rawText: string) -> string[]`
  - `renderStateGraph(svgElement: SVGSVGElement, tableData: object, lastStep: object | null, options: {mode: string, symbolFilter: string}) -> void`

- [ ] **Step 1: Write failing Node tests in `project/frontend/tests/test_graph.mjs`**

Using Node's built-in `node:test` and `node:assert/strict`:
- `test_computeNodePositions_handles_5_11_and_21_states`: check coordinates sit within `[30, width-30] × [30, height-30]` and minimum pairwise Euclidean distance `>= 36` pixels so nodes never overlap across `20k..100k`.
- `test_filterGraphEdges_compact_by_symbol_and_all`: verify `"compact"` includes `lastStep` edge (including self-loops like `(10k, BUY_COCA) -> 10k`), outgoing edges from `current_state`, and deduplicates cleanly; `"by_symbol"` shows only matching `symbolFilter`; `"all"` returns `len(states) * len(alphabet)` edges.
- `test_parseSequenceInput_formats_and_empty`: verifies `"coin_10k, buy_coca\n refund "` -> `["COIN_10K", "BUY_COCA", "REFUND"]`, and `"   \n , "` -> `[]`.

- [ ] **Step 2: Run Node test to verify failure**

Run from `project/`: `node --test frontend/tests/test_graph.mjs`
Expected: FAIL because `graph.js` does not exist yet.

- [ ] **Step 3: Create `project/frontend/api.js` and `project/frontend/graph.js`**

- `api.js`: compute `API_BASE = window.__API_BASE__ || \`http://${window.location.hostname || "127.0.0.1"}:8000\`` (guarding `typeof window !== "undefined"`), implement shared `request(path, options)` helper that throws `Error(detail)` on `!res.ok`.
- `graph.js`: implement `computeNodePositions` (elliptical clockwise layout starting top-left for `0k`), `filterGraphEdges`, `parseSequenceInput`, and `renderStateGraph` using `document.createElementNS("http://www.w3.org/2000/svg", ...)` only (no `innerHTML` with dynamic data; draws curved quadratic Bézier paths for forward/back edges, loop arcs above/outside nodes for self-loops `from === to`, arrowhead `<marker>`, `start →` marker on `initial_state`, highlights `current_state` circle and `lastStep` edge with `σ / λ` pill).

- [ ] **Step 4: Run Node test to verify pure graph helpers pass**

Run from `project/`: `node --test frontend/tests/test_graph.mjs`
Expected: `3 passed`.

- [ ] **Step 5: Create `project/frontend/index.html` and `project/frontend/styles.css`**

- `index.html`:
  - Top header with app title (`Máy Bán Hàng Tự Động — Mealy Machine`), connection status badge, current state/balance pill (`q = 0k | 0đ`), and global `Reset máy` button.
  - 7 tab buttons (`data-tab="1"` .. `"7"`).
  - Main workspace `#workspace` containing `#tab-stage` (panels `tab-1`..`tab-7`) and `#panel-5` (SVG graph container, edge density selector, symbol filter dropdown, scrollable execution log table, `Xóa log` button). CSS toggles `.split-layout` when active tab is `2`, `6`, or `7` and `.full-panel-5` when active tab is `5`.
  - Include `<script type="module" src="./app.js"></script>`.
- `styles.css`: Clean responsive 2-column grid for split layout, distinct styling for vending machine LCD/dispenser/product cards, color-coded transition table output badges (`DISPENSE`, `COIN_ACCEPTED`, `INSUFFICIENT_FUNDS`, `OUT_OF_STOCK`, `MAX_BALANCE_EXCEEDED`, `REFUNDED`, `NO_BALANCE_TO_REFUND`), and SVG state node/edge highlight styles.

- [ ] **Step 6: Commit Task 4**

```bash
git add project/frontend/index.html project/frontend/styles.css project/frontend/api.js project/frontend/graph.js project/frontend/tests/test_graph.mjs
git commit -m "feat(frontend): add shell layout, API client, and SVG state graph renderer"
```

---

### Task 5: Frontend 7-Tab Controller (`project/frontend/app.js`), Documentation & E2E Verification

**Files:**
- Create: `project/frontend/app.js`
- Create: `project/frontend/tests/test_app_helpers.mjs`
- Create: `project/README.md`

**Interfaces:**
- Consumes from `./api.js`: all 10 API client functions
- Consumes from `./graph.js`: `parseSequenceInput`, `renderStateGraph`
- Exports from `project/frontend/app.js` (testable without DOM):
  - `classifyOutputCode(code: string) -> "ok" | "info" | "warn" | "error"` (`DISPENSE` -> `"ok"`, `COIN_ACCEPTED`/`REFUNDED` -> `"info"`, `INSUFFICIENT_FUNDS`/`NO_BALANCE_TO_REFUND` -> `"warn"`, `OUT_OF_STOCK`/`MAX_BALANCE_EXCEEDED` -> `"error"`)
  - `formatVnd(amount: number) -> string` (e.g., `15000` -> `"15.000đ"`, `0` -> `"0đ"`)
  - `buildConfigPayload(formState: {max_balance: number|string, denominations: Array<number|string>, products: Array<{code, name, price, stock, enabled}>}) -> {max_balance: number, denominations: number[], products: Array<{code: string, name: string, price: number, stock: number, enabled: boolean}>}`
  - `summarizeSequenceSteps(steps: Array<{output: {code: string}}>) -> {total: number, accepted: number, warnings: number}` (counts `COIN_ACCEPTED`/`DISPENSE`/`REFUNDED` as `accepted`, others as `warnings`)

- [ ] **Step 1: Write failing Node tests in `project/frontend/tests/test_app_helpers.mjs`**

```js
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { classifyOutputCode, formatVnd, buildConfigPayload, summarizeSequenceSteps } from "../app.js";

test("frontend modules avoid innerHTML for XSS-safe DOM rendering", () => {
  for (const path of ["frontend/app.js", "frontend/graph.js"]) {
    assert.equal(fs.readFileSync(path, "utf8").includes("innerHTML"), false);
  }
});

test("classifyOutputCode and formatVnd", () => {
  assert.equal(classifyOutputCode("DISPENSE"), "ok");
  assert.equal(classifyOutputCode("COIN_ACCEPTED"), "info");
  assert.equal(classifyOutputCode("INSUFFICIENT_FUNDS"), "warn");
  assert.equal(classifyOutputCode("OUT_OF_STOCK"), "error");
  assert.equal(formatVnd(0), "0đ");
  assert.equal(formatVnd(15000), "15.000đ");
});

test("buildConfigPayload and summarizeSequenceSteps", () => {
  const payload = buildConfigPayload({
    max_balance: "50000",
    denominations: ["5000", 10000],
    products: [{ code: "COCA", name: " Coca ", price: "10000", stock: "3", enabled: true }],
  });
  assert.deepEqual(payload, {
    max_balance: 50000,
    denominations: [5000, 10000],
    products: [{ code: "COCA", name: "Coca", price: 10000, stock: 3, enabled: true }],
  });
  assert.deepEqual(
    summarizeSequenceSteps([
      { output: { code: "COIN_ACCEPTED" } },
      { output: { code: "OUT_OF_STOCK" } },
      { output: { code: "DISPENSE" } },
    ]),
    { total: 3, accepted: 2, warnings: 1 }
  );
});
```

- [ ] **Step 2: Run Node test to verify failure**

Run from `project/`: `node --test frontend/tests/test_app_helpers.mjs`
Expected: FAIL because `app.js` does not exist yet.

- [ ] **Step 3: Implement `project/frontend/app.js`**

Guard DOM bootstrap with `if (typeof document !== "undefined") { document.addEventListener("DOMContentLoaded", initApp); }` so pure helpers import cleanly in Node.
Implement clean rendering & event handlers (using `textContent` / safe DOM constructors for all user-editable strings such as product names — never raw HTML interpolation):
- **Layout manager:** `setActiveTab(tabId)` switches active tab panel (`1..7`), applies split layout on `2`, `6`, `7`, and full-width Panel 5 on `5`.
- **Tab 1:** Brief Vietnamese introduction to the Mealy Machine Vending Machine demo + step-by-step usage guide for Tabs 2–7 (no DFA/Moore comparison).
- **Tab 2:** Interactive vending machine LCD (`q`, `Số dư`, last output message), dynamic denomination coin buttons (`Nạp 5k/10k/20k`), `Hoàn tiền (REFUND)` button, product cards with stock badge & `HẾT HÀNG` badge, dispenser tray + financial counters (`Đã nạp`, `Doanh thu`, `Hoàn lại`, `Từ chối vượt trần`).
- **Tab 3:** Editable form populated from `state` (`max_balance`, denomination checkboxes, product table with name/price/stock/enabled + per-row `+5` restock button or global `Nạp đầy kho (+5)`), `Lưu cấu hình` (`putConfig`), `Khôi phục mặc định` (`postReset(true)`), inline error alert.
- **Tab 4:** Transition table rendered from `GET /api/table`, marking `→ 0k` start state, highlighting `current_state` row and `(last_step.prev_state, last_step.symbol)` cell, plus column group filter (`Tất cả`, `Nạp xu`, `Mua hàng`, `Hoàn tiền`).
- **Panel 5 (shared with Tabs 2, 6, 7 & standalone Tab 5):** Synchronized SVG state graph via `renderStateGraph` + edge filter controls (`Chế độ gọn`, `Lọc theo ký hiệu`, `Tất cả`) + live Execution Log table + `Xóa log` button (`postClearLog`).
- **Tab 6:** Sequence text input + clickable symbol chips from `automaton_meta.alphabet` + `Reset trước khi chạy` checkbox + `Chạy toàn bộ` (`postRunSequence(symbols, resetFirst, false)`) + `Nạp từng bước` / `Bước tiếp theo` (executes 1 symbol per click via `postStep`, optionally calling `postReset(false)` on load) + trace result table & summary.
- **Tab 7:** Clear notice banner explaining that preset scenarios load standard machine configuration; renders 7 scenario cards from `GET /api/scenarios` with `Chạy ngay` (`postLoadScenario` -> `postRunSequence(..., false, false)`) and `Chạy từng bước` (`postLoadScenario` -> loads steps into interactive Tab 7 stepper & highlights Panel 5 live on each step!).

- [ ] **Step 4: Run all automated Python & Node tests**

Run from `project/`:
- `python -m pytest -v` (Expected: all backend unit, property, invariant, and API tests PASS)
- `node --test frontend/tests/test_graph.mjs frontend/tests/test_app_helpers.mjs` (Expected: all frontend helper tests PASS)

- [ ] **Step 5: Write `project/README.md` and run live HTTP end-to-end smoke check**

Create `project/README.md` documenting:
- Directory layout (`backend/` vs `frontend/`)
- Terminal 1 (Backend): `cd project` -> `python -m uvicorn backend.api:app --host 127.0.0.1 --port 8000 --reload`
- Terminal 2 (Frontend): `cd project/frontend` -> `python -m http.server 5500` -> open `http://127.0.0.1:5500`
- Running tests (`python -m pytest -v` and `node --test frontend/tests/*.mjs`)

Smoke-check live servers briefly from `project/` (start `uvicorn backend.api:app --port 8000` + `python -m http.server 5500 --directory frontend`, verify `GET http://127.0.0.1:8000/api/state`, `POST http://127.0.0.1:8000/api/step`, `GET http://127.0.0.1:5500/index.html`, and terminate background servers cleanly).

- [ ] **Step 6: Commit Task 5**

```bash
git add project/frontend/app.js project/frontend/tests/test_app_helpers.mjs project/README.md
git commit -m "feat(frontend): implement 7-tab interactive UI, README, and E2E verification"
```
