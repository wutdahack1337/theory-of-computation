import random
import pytest

from backend.vending import (
    DEFAULT_MAX_BALANCE,
    MachineConfig,
    ProductConfig,
    VendingMachine,
    default_machine_config,
)


def _assert_all_invariants(
    vm: VendingMachine,
    expected_balance: int | None = None,
    expected_stocks: dict[str, int] | None = None,
) -> None:
    """Kiểm tra toàn bộ các bất biến trên trạng thái hiện tại của máy."""
    state = vm.get_state()
    table = vm.get_table()
    balance = state["balance"]
    max_balance = state["max_balance"]

    assert "accounting" not in state
    assert "stock_tracking" not in state

    # 1. Bảo toàn tiền (đối chiếu với bộ theo dõi độc lập nếu có)
    if expected_balance is not None:
        assert balance == expected_balance

    # 2. Bảo toàn tồn kho
    for prod in state["products"]:
        assert prod["stock"] >= 0
        if expected_stocks is not None:
            assert prod["stock"] == expected_stocks[prod["code"]]

    # 3. Đồng bộ trạng thái Mealy và số dư (State-Balance Sync)
    assert state["current_state"] == f"{balance // 1000}k"
    assert 0 <= balance <= max_balance
    assert balance % 10000 == 0
    assert table["current_state"] == state["current_state"]

    # 4. Đồng bộ tồn kho bằng 0 với hàm chuyển OUT_OF_STOCK
    for prod in state["products"]:
        if not prod["enabled"]:
            continue
        buy_sym = f"BUY_{prod['code']}"
        codes_for_buy = {row["cells"][buy_sym]["output"]["code"] for row in table["rows"]}
        if prod["stock"] == 0:
            assert codes_for_buy == {"OUT_OF_STOCK"}
        else:
            assert "OUT_OF_STOCK" not in codes_for_buy


def test_type_b_excess_money_keeps_remainder_and_refunds():
    vm = VendingMachine()
    r1 = vm.step("COIN_20K")
    assert r1["next_state"] == "20k"
    assert r1["output"]["code"] == "COIN_ACCEPTED"

    r2 = vm.step("BUY_AQUAFINA")
    assert r2["next_state"] == "10k"
    assert r2["output"]["code"] == "DISPENSE"
    assert r2["output"]["dispensed_product"] == "AQUAFINA"
    assert r2["output"]["remaining_balance"] == 10000
    assert vm.get_state()["balance"] == 10000

    r3 = vm.step("REFUND")
    assert r3["next_state"] == "0k"
    assert r3["output"]["code"] == "REFUNDED"
    assert r3["output"]["refunded_amount"] == 10000
    assert vm.get_state()["balance"] == 0
    _assert_all_invariants(vm)


def test_max_balance_overflow_rejects_coin_without_losing_money():
    vm = VendingMachine()
    vm.step("COIN_20K")
    vm.step("COIN_20K")
    r3 = vm.step("COIN_20K")
    assert r3["prev_state"] == "40k"
    assert r3["next_state"] == "40k"
    assert r3["output"]["code"] == "MAX_BALANCE_EXCEEDED"
    assert r3["output"]["rejected_coin"] == 20000

    st = vm.get_state()
    assert st["balance"] == 40000
    _assert_all_invariants(vm, expected_balance=40000)


def test_mid_sequence_stock_exhaustion_and_dry_run_isolation():
    vm = VendingMachine()
    cfg = default_machine_config()
    cfg.products = [
        ProductConfig(p.code, p.name, p.price, 1 if p.code == "COFFEE" else p.stock, p.enabled)
        for p in cfg.products
    ]
    vm.update_config(cfg)

    seq = ["COIN_20K", "COIN_20K", "BUY_COFFEE", "BUY_COFFEE"]
    dry = vm.run_sequence(seq, reset_first=True, dry_run=True)
    assert dry["steps"][2]["output"]["code"] == "DISPENSE"
    assert dry["steps"][3]["output"]["code"] == "OUT_OF_STOCK"
    assert dry["final_state"] == "20k"
    assert dry["all_accepted_operations"] is False

    # Máy thật không bị thay đổi sau dry_run
    live_before = vm.get_state()
    assert live_before["current_state"] == "0k"
    coffee_before = next(p for p in live_before["products"] if p["code"] == "COFFEE")
    assert coffee_before["stock"] == 1

    # Chạy thật trên máy
    live = vm.run_sequence(seq, reset_first=True, dry_run=False)
    assert live["steps"][2]["output"]["code"] == "DISPENSE"
    assert live["steps"][3]["output"]["code"] == "OUT_OF_STOCK"
    coffee_after = next(p for p in live["state"]["products"] if p["code"] == "COFFEE")
    assert coffee_after["stock"] == 0

    table = vm.get_table()
    assert all(row["cells"]["BUY_COFFEE"]["output"]["code"] == "OUT_OF_STOCK" for row in table["rows"])
    _assert_all_invariants(vm)


def test_run_sequence_empty_and_invalid_symbol_no_mutation():
    vm = VendingMachine()
    vm.step("COIN_10K")
    log_len_before = len(vm.get_state()["log"])

    empty_res = vm.run_sequence([], reset_first=False)
    assert empty_res["steps"] == []
    assert empty_res["all_accepted_operations"] is True
    assert empty_res["final_balance"] == 10000
    assert vm.get_state()["balance"] == 10000

    with pytest.raises(ValueError):
        vm.run_sequence(["COIN_10K", "BOGUS"], reset_first=True)

    st = vm.get_state()
    assert st["balance"] == 10000
    assert st["current_state"] == "10k"
    assert len(st["log"]) == log_len_before
    _assert_all_invariants(vm)


def test_update_config_validation_rejects_bad_configs_without_mutation():
    vm = VendingMachine()
    vm.step("COIN_10K")
    snapshot_before = vm.get_state()

    base = default_machine_config()
    bad_configs = [
        # Tắt toàn bộ sản phẩm
        MachineConfig(50000, [10000, 20000], [ProductConfig(p.code, p.name, p.price, p.stock, False) for p in base.products]),
        # max_balance quá nhỏ hoặc không chia hết 10000
        MachineConfig(10000, [10000], base.products),
        MachineConfig(35000, [10000], base.products),
        # Có sản phẩm giá vượt max_balance
        MachineConfig(20000, [10000], [ProductConfig("COFFEE", "Cà phê sữa", 30000, 2, True)]),
        # Mệnh giá rỗng hoặc ngoài danh sách cho phép (kể cả 5k đã bỏ)
        MachineConfig(50000, [], base.products),
        MachineConfig(50000, [5000, 10000], base.products),
        # Tồn kho âm hoặc tên rỗng
        MachineConfig(50000, [10000], [ProductConfig("AQUAFINA", "Nước suối", 10000, -1, True)]),
        MachineConfig(50000, [10000], [ProductConfig("AQUAFINA", "   ", 10000, 1, True)]),
    ]

    for bad in bad_configs:
        with pytest.raises(ValueError):
            vm.update_config(bad)
        assert vm.get_state() == snapshot_before


def test_enable_50k_denomination_in_config():
    vm = VendingMachine()
    base = default_machine_config()
    cfg = MachineConfig(50000, [10000, 20000, 50000], base.products)
    st = vm.update_config(cfg)
    assert st["denominations"] == [10000, 20000, 50000]
    assert "COIN_50K" in st["automaton_meta"]["alphabet"]

    r1 = vm.step("COIN_50K")
    assert r1["next_state"] == "50k"
    assert r1["output"]["code"] == "COIN_ACCEPTED"

    r2 = vm.step("COIN_50K")
    assert r2["next_state"] == "50k"
    assert r2["output"]["code"] == "MAX_BALANCE_EXCEEDED"
    assert r2["output"]["rejected_coin"] == 50000
    _assert_all_invariants(vm)


def test_restock_validation_and_recovery_while_balance_positive():
    vm = VendingMachine()
    cfg = default_machine_config()
    cfg.products = [
        ProductConfig(p.code, p.name, p.price, 0 if p.code == "AQUAFINA" else p.stock, p.enabled)
        for p in cfg.products
    ]
    vm.update_config(cfg)
    vm.step("COIN_10K")

    with pytest.raises(ValueError):
        vm.restock("AQUAFINA", -1)
    with pytest.raises(ValueError):
        vm.restock("UNKNOWN", 2)
    assert vm.get_state()["balance"] == 10000

    res = vm.restock("AQUAFINA", 3)
    assert res["balance"] == 10000
    assert res["current_state"] == "10k"
    table = {r["state"]: r["cells"] for r in vm.get_table()["rows"]}
    assert table["10k"]["BUY_AQUAFINA"]["output"]["code"] == "DISPENSE"
    assert table["10k"]["BUY_AQUAFINA"]["next_state"] == "0k"

    res_all = vm.restock("ALL", 2)
    aqua = next(p for p in res_all["products"] if p["code"] == "AQUAFINA")
    assert aqua["stock"] == 5
    _assert_all_invariants(vm)


def test_all_seven_scenarios_load_and_run_cleanly():
    vm = VendingMachine()
    assert vm.get_state()["automaton_meta"]["states"] == ["0k", "10k", "20k", "30k", "40k", "50k"]
    assert [p["code"] for p in vm.get_state()["products"]] == ["AQUAFINA", "COCA", "COFFEE"]
    custom = MachineConfig(
        max_balance=30000,
        denominations=[10000],
        products=[ProductConfig("AQUAFINA", "Nước lọc", 10000, 1, True)],
    )
    vm.update_config(custom)

    scenarios = vm.list_scenarios()
    assert len(scenarios) == 7

    results_by_id = {}
    for sc in scenarios:
        loaded = vm.load_scenario(sc["id"])
        assert loaded["state"]["max_balance"] == DEFAULT_MAX_BALANCE
        run_res = vm.run_sequence(sc["symbols"], reset_first=False, dry_run=False)
        results_by_id[sc["id"]] = run_res
        _assert_all_invariants(vm)

    assert results_by_id["exact_purchase"]["final_state"] == "0k"
    assert results_by_id["excess_money"]["steps"][1]["next_state"] == "10k"
    assert results_by_id["excess_money"]["final_state"] == "0k"
    assert results_by_id["multi_purchase"]["final_state"] == "0k"
    assert results_by_id["insufficient_funds"]["steps"][1]["output"]["code"] == "INSUFFICIENT_FUNDS"
    assert results_by_id["out_of_stock"]["steps"][1]["output"]["code"] == "OUT_OF_STOCK"
    assert results_by_id["over_max_balance"]["steps"][2]["output"]["code"] == "MAX_BALANCE_EXCEEDED"
    assert results_by_id["refund_cases"]["steps"][0]["output"]["code"] == "NO_BALANCE_TO_REFUND"
    assert results_by_id["refund_cases"]["steps"][2]["output"]["code"] == "REFUNDED"


def test_property_fuzz_all_invariants_across_250_sequences():
    rng = random.Random(20261213)
    vm = VendingMachine()
    scenario_ids = [s["id"] for s in vm.list_scenarios()]

    for _ in range(250):
        vm.reset(factory_reset=True)
        shadow_inserted = 0
        shadow_spent = 0
        shadow_refunded = 0
        shadow_rejected = 0
        shadow_stock = {p["code"]: p["stock"] for p in vm.get_state()["products"]}
        _assert_all_invariants(vm, expected_balance=0, expected_stocks=shadow_stock)

        for _ in range(50):
            op = rng.choices(
                ["step", "restock", "reset", "config", "scenario", "clear_log"],
                weights=[70, 10, 5, 5, 5, 5],
                k=1,
            )[0]

            if op == "step":
                st_before = vm.get_state()
                alphabet = st_before["automaton_meta"]["alphabet"]
                prices = {p["code"]: p["price"] for p in st_before["products"]}
                sym = rng.choice(alphabet)
                q_before = st_before["current_state"]
                table_before = {r["state"]: r["cells"] for r in vm.get_table()["rows"]}
                expected_cell = table_before[q_before][sym]

                step_res = vm.step(sym)
                assert step_res["next_state"] == expected_cell["next_state"]
                assert step_res["output"]["code"] == expected_cell["output"]["code"]

                out_code = step_res["output"]["code"]
                if out_code == "COIN_ACCEPTED":
                    shadow_inserted += int(sym.replace("COIN_", "").replace("K", "")) * 1000
                elif out_code == "MAX_BALANCE_EXCEEDED":
                    denom = step_res["output"]["rejected_coin"]
                    shadow_inserted += denom
                    shadow_rejected += denom
                elif out_code == "DISPENSE":
                    prod_code = step_res["output"]["dispensed_product"]
                    shadow_spent += prices[prod_code]
                    shadow_stock[prod_code] -= 1
                elif out_code == "REFUNDED":
                    shadow_refunded += step_res["output"]["refunded_amount"]
            elif op == "restock":
                prods = vm.get_state()["products"]
                target = rng.choice(["ALL"] + [p["code"] for p in prods])
                amount = rng.randint(0, 4)
                vm.restock(target, amount)
                if target == "ALL":
                    for code in shadow_stock:
                        shadow_stock[code] += amount
                else:
                    shadow_stock[target] += amount
            elif op == "reset":
                vm.reset(factory_reset=rng.choice([False, True]))
                shadow_inserted = shadow_spent = shadow_refunded = shadow_rejected = 0
                shadow_stock = {p["code"]: p["stock"] for p in vm.get_state()["products"]}
            elif op == "config":
                max_b = rng.choice([20000, 30000, 50000, 80000, 100000])
                denoms = rng.sample([10000, 20000, 50000], k=rng.randint(1, 3))
                prods = []
                base_prods = default_machine_config().products
                enabled_mask = [rng.choice([True, False]) for _ in base_prods]
                if not any(enabled_mask):
                    enabled_mask[0] = True
                for p, en in zip(base_prods, enabled_mask):
                    price = rng.randrange(10000, max_b + 1, 10000)
                    prods.append(ProductConfig(p.code, p.name, price, rng.randint(0, 5), en))
                vm.update_config(MachineConfig(max_b, sorted(denoms), prods))
                shadow_inserted = shadow_spent = shadow_refunded = shadow_rejected = 0
                shadow_stock = {p["code"]: p["stock"] for p in vm.get_state()["products"]}
            elif op == "scenario":
                vm.load_scenario(rng.choice(scenario_ids))
                shadow_inserted = shadow_spent = shadow_refunded = shadow_rejected = 0
                shadow_stock = {p["code"]: p["stock"] for p in vm.get_state()["products"]}
            elif op == "clear_log":
                vm.clear_log()

            expected_bal = shadow_inserted - shadow_spent - shadow_refunded - shadow_rejected
            _assert_all_invariants(vm, expected_balance=expected_bal, expected_stocks=shadow_stock)
