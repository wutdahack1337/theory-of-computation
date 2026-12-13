"""Domain Máy bán hàng tự động vận hành trên nền tảng Mealy Machine."""

from __future__ import annotations

import copy
from dataclasses import dataclass
from typing import Any

from backend.mealy import MealyMachine, MealyOutput

STEP_UNIT = 10000
ALLOWED_DENOMINATIONS = (10000, 20000, 50000)
MIN_MAX_BALANCE = 20000
MAX_MAX_BALANCE = 100000
DEFAULT_MAX_BALANCE = 50000

OUTPUT_ALPHABET = {
    "COIN_ACCEPTED",
    "MAX_BALANCE_EXCEEDED",
    "DISPENSE",
    "INSUFFICIENT_FUNDS",
    "OUT_OF_STOCK",
    "REFUNDED",
    "NO_BALANCE_TO_REFUND",
}
ACCEPTED_OUTPUT_CODES = {"COIN_ACCEPTED", "DISPENSE", "REFUNDED"}


def _fmt_vnd(amount: int) -> str:
    return f"{amount:,}".replace(",", ".") + "đ"


def _state_label(balance: int) -> str:
    return f"{balance // 1000}k"


@dataclass
class ProductConfig:
    """Cấu hình một mặt hàng trong máy bán nước."""

    code: str
    name: str
    price: int
    stock: int
    enabled: bool = True

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "name": self.name,
            "price": self.price,
            "stock": self.stock,
            "enabled": self.enabled,
        }


@dataclass
class MachineConfig:
    """Cấu hình tổng thể của máy bán hàng tự động."""

    max_balance: int
    denominations: list[int]
    products: list[ProductConfig]

    def to_dict(self) -> dict[str, Any]:
        return {
            "max_balance": self.max_balance,
            "denominations": list(self.denominations),
            "products": [p.to_dict() for p in self.products],
        }


@dataclass(frozen=True)
class ScenarioPreset:
    """Kịch bản kiểm thử dựng sẵn cho Tab 7."""

    id: str
    title: str
    description: str
    stock_overrides: dict[str, int]
    symbols: list[str]
    expected_highlight: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "stock_overrides": dict(self.stock_overrides),
            "symbols": list(self.symbols),
            "expected_highlight": self.expected_highlight,
        }


def default_machine_config() -> MachineConfig:
    """Trả về cấu hình chuẩn mặc định của máy bán hàng."""
    return MachineConfig(
        max_balance=DEFAULT_MAX_BALANCE,
        denominations=[10000, 20000],
        products=[
            ProductConfig("AQUAFINA", "Nước suối Aquafina", 10000, 5, True),
            ProductConfig("COCA", "Coca-Cola Zero", 10000, 5, True),
            ProductConfig("REDBULL", "Red Bull", 30000, 3, True),
            ProductConfig("COFFEE", "Cà phê sữa", 20000, 2, True),
        ],
    )


PRESET_SCENARIOS: list[ScenarioPreset] = [
    ScenarioPreset(
        id="exact_purchase",
        title="1. Mua thành công vừa đủ tiền",
        description="Nạp 10.000đ và mua Coca-Cola Zero giá 10.000đ; số dư về 0k.",
        stock_overrides={},
        symbols=["COIN_10K", "BUY_COCA"],
        expected_highlight="Nhả Coca-Cola Zero và kết thúc sạch ở trạng thái 0k.",
    ),
    ScenarioPreset(
        id="excess_money",
        title="2. Mua thành công khi dư tiền",
        description="Nạp 20.000đ, mua Nước suối Aquafina 10.000đ còn dư 10.000đ ở trạng thái 10k, sau đó hoàn tiền.",
        stock_overrides={},
        symbols=["COIN_20K", "BUY_AQUAFINA", "REFUND"],
        expected_highlight="Giữ lại 10k sau khi nhả hàng, bấm REFUND mới trả 10.000đ về 0k.",
    ),
    ScenarioPreset(
        id="multi_purchase",
        title="3. Mua nhiều món liên tiếp từ 1 lần nạp",
        description="Nạp 30.000đ (20k + 10k) rồi mua lần lượt Coca-Cola Zero (10k) và Aquafina (10k), hoàn lại 10k còn thừa.",
        stock_overrides={},
        symbols=["COIN_20K", "COIN_10K", "BUY_COCA", "BUY_AQUAFINA", "REFUND"],
        expected_highlight="Chuyển liên tiếp 0k → 20k → 30k → 20k → 10k → 0k.",
    ),
    ScenarioPreset(
        id="insufficient_funds",
        title="4. Thiếu tiền khi chọn sản phẩm",
        description="Nạp 10.000đ nhưng bấm mua Red Bull giá 30.000đ.",
        stock_overrides={},
        symbols=["COIN_10K", "BUY_REDBULL"],
        expected_highlight="Giữ nguyên trạng thái 10k và báo thiếu 20.000đ.",
    ),
    ScenarioPreset(
        id="out_of_stock",
        title="5. Sản phẩm hết hàng (tồn kho = 0)",
        description="Đặt tồn kho Coca-Cola Zero = 0, nạp 10.000đ, thử mua Coca-Cola Zero rồi hoàn tiền.",
        stock_overrides={"COCA": 0},
        symbols=["COIN_10K", "BUY_COCA", "REFUND"],
        expected_highlight="Hàm chuyển BUY_COCA tự lặp tại 10k với đầu ra Hết hàng (OUT_OF_STOCK).",
    ),
    ScenarioPreset(
        id="over_max_balance",
        title="6. Nạp vượt mức số dư tối đa (50k)",
        description="Nạp liên tiếp ba tờ 20.000đ; tờ thứ 3 vượt trần 50.000đ bị từ chối trả lại.",
        stock_overrides={},
        symbols=["COIN_20K", "COIN_20K", "COIN_20K"],
        expected_highlight="Từ chối tờ 20k thứ 3 tại trạng thái 40k, không làm mất tiền.",
    ),
    ScenarioPreset(
        id="refund_cases",
        title="7. Hoàn tiền lúc 0k và lúc có số dư",
        description="Bấm hoàn tiền khi chưa nạp xu (0k), sau đó nạp 10k rồi hoàn tiền.",
        stock_overrides={},
        symbols=["REFUND", "COIN_10K", "REFUND"],
        expected_highlight="Phân biệt đầu ra NO_BALANCE_TO_REFUND và REFUNDED.",
    ),
]


def _validate_config(config: MachineConfig) -> MachineConfig:
    """Kiểm tra chặt chẽ tính hợp lệ của cấu hình máy bán hàng."""
    if isinstance(config.max_balance, bool) or not isinstance(config.max_balance, int):
        raise ValueError("Hạn mức số dư tối đa phải là số nguyên.")
    if config.max_balance < MIN_MAX_BALANCE or config.max_balance > MAX_MAX_BALANCE:
        raise ValueError(
            f"Hạn mức tối đa phải từ {_fmt_vnd(MIN_MAX_BALANCE)} đến {_fmt_vnd(MAX_MAX_BALANCE)}."
        )
    if config.max_balance % STEP_UNIT != 0:
        raise ValueError(f"Hạn mức tối đa phải là bội số của {_fmt_vnd(STEP_UNIT)}.")

    if not config.denominations or len(set(config.denominations)) != len(config.denominations):
        raise ValueError("Phải chọn ít nhất 1 mệnh giá hợp lệ và không được trùng lặp.")
    for denom in config.denominations:
        if isinstance(denom, bool) or denom not in ALLOWED_DENOMINATIONS:
            raise ValueError(f"Mệnh giá {denom!r} không được hỗ trợ (chỉ nhận 10k, 20k, 50k).")

    if not config.products:
        raise ValueError("Danh sách sản phẩm không được rỗng.")

    seen_codes: set[str] = set()
    clean_products: list[ProductConfig] = []
    enabled_count = 0

    for prod in config.products:
        code = prod.code.strip().upper()
        name = prod.name.strip()
        if not code or code in seen_codes:
            raise ValueError(f"Mã sản phẩm {prod.code!r} không hợp lệ hoặc bị trùng.")
        if not name:
            raise ValueError(f"Tên sản phẩm của mã {code} không được để trống.")
        if isinstance(prod.price, bool) or not isinstance(prod.price, int):
            raise ValueError(f"Giá của {name} phải là số nguyên.")
        if prod.price < STEP_UNIT or prod.price > config.max_balance or prod.price % STEP_UNIT != 0:
            raise ValueError(
                f"Giá của {name} phải từ {_fmt_vnd(STEP_UNIT)} đến {_fmt_vnd(config.max_balance)} "
                f"và là bội số của {_fmt_vnd(STEP_UNIT)}."
            )
        if isinstance(prod.stock, bool) or not isinstance(prod.stock, int) or prod.stock < 0:
            raise ValueError(f"Tồn kho của {name} phải là số nguyên >= 0.")
        seen_codes.add(code)
        if prod.enabled:
            enabled_count += 1
        clean_products.append(ProductConfig(code, name, prod.price, prod.stock, bool(prod.enabled)))

    if enabled_count == 0:
        raise ValueError("Phải bật ít nhất 1 sản phẩm đang kinh doanh.")

    return MachineConfig(
        max_balance=config.max_balance,
        denominations=sorted(config.denominations),
        products=clean_products,
    )


class VendingMachine:
    """Quản lý trạng thái máy bán hàng, tồn kho, kế toán và MealyMachine động."""

    def __init__(self, config: MachineConfig | None = None) -> None:
        initial = default_machine_config() if config is None else config
        self._baseline_config = _validate_config(initial)
        self._scenarios = {s.id: s for s in PRESET_SCENARIOS}
        self._init_epoch(self._baseline_config)

    def _init_epoch(self, config: MachineConfig) -> None:
        """Khởi tạo một phiên làm việc sạch từ cấu hình chuẩn đã kiểm tra."""
        self.max_balance = config.max_balance
        self.denominations = list(config.denominations)
        self._products: dict[str, ProductConfig] = {
            p.code: ProductConfig(p.code, p.name, p.price, p.stock, p.enabled)
            for p in config.products
        }
        self._product_order = [p.code for p in config.products]

        self._baseline_stock = {code: p.stock for code, p in self._products.items()}
        self._restocked = {code: 0 for code in self._product_order}
        self._sold_count = {code: 0 for code in self._product_order}

        self.balance = 0
        self.total_inserted = 0
        self.revenue = 0
        self.total_refunded = 0
        self.total_rejected = 0
        self.last_step: dict[str, Any] | None = None
        self.log: list[dict[str, Any]] = []

        self.mealy = self._build_mealy(current_state="0k")

    def _build_mealy(self, current_state: str) -> MealyMachine:
        """Sinh bộ (Q, Sigma, Omega, delta, lambda, q0) từ cấu hình và tồn kho hiện tại."""
        states = [_state_label(b) for b in range(0, self.max_balance + STEP_UNIT, STEP_UNIT)]
        coin_symbols = [f"COIN_{d // 1000}K" for d in self.denominations]
        enabled_products = [self._products[c] for c in self._product_order if self._products[c].enabled]
        buy_symbols = [f"BUY_{p.code}" for p in enabled_products]
        alphabet = coin_symbols + buy_symbols + ["REFUND"]

        transitions: dict[tuple[str, str], str] = {}
        outputs: dict[tuple[str, str], MealyOutput] = {}

        for b in range(0, self.max_balance + STEP_UNIT, STEP_UNIT):
            q = _state_label(b)

            for denom, sym in zip(self.denominations, coin_symbols):
                if b + denom <= self.max_balance:
                    nxt = _state_label(b + denom)
                    transitions[(q, sym)] = nxt
                    outputs[(q, sym)] = MealyOutput(
                        code="COIN_ACCEPTED",
                        message=f"Đã nạp {_fmt_vnd(denom)}. Số dư: {_fmt_vnd(b + denom)}.",
                        remaining_balance=b + denom,
                    )
                else:
                    transitions[(q, sym)] = q
                    outputs[(q, sym)] = MealyOutput(
                        code="MAX_BALANCE_EXCEEDED",
                        message=f"Vượt trần {_fmt_vnd(self.max_balance)} — trả lại tờ {_fmt_vnd(denom)}.",
                        rejected_coin=denom,
                        remaining_balance=b,
                    )

            for prod in enabled_products:
                sym = f"BUY_{prod.code}"
                if prod.stock == 0:
                    transitions[(q, sym)] = q
                    outputs[(q, sym)] = MealyOutput(
                        code="OUT_OF_STOCK",
                        message=f"{prod.name} đã hết hàng.",
                        remaining_balance=b,
                    )
                elif b < prod.price:
                    missing = prod.price - b
                    transitions[(q, sym)] = q
                    outputs[(q, sym)] = MealyOutput(
                        code="INSUFFICIENT_FUNDS",
                        message=f"Không đủ tiền mua {prod.name} (còn thiếu {_fmt_vnd(missing)}).",
                        missing_amount=missing,
                        remaining_balance=b,
                    )
                else:
                    rem = b - prod.price
                    transitions[(q, sym)] = _state_label(rem)
                    outputs[(q, sym)] = MealyOutput(
                        code="DISPENSE",
                        message=f"Đã nhả {prod.name} ({_fmt_vnd(prod.price)}). Số dư còn lại: {_fmt_vnd(rem)}.",
                        dispensed_product=prod.code,
                        remaining_balance=rem,
                    )

            if b == 0:
                transitions[(q, "REFUND")] = "0k"
                outputs[(q, "REFUND")] = MealyOutput(
                    code="NO_BALANCE_TO_REFUND",
                    message="Số dư hiện tại là 0đ, không có tiền để hoàn.",
                    refunded_amount=0,
                    remaining_balance=0,
                )
            else:
                transitions[(q, "REFUND")] = "0k"
                outputs[(q, "REFUND")] = MealyOutput(
                    code="REFUNDED",
                    message=f"Đã hoàn trả {_fmt_vnd(b)}.",
                    refunded_amount=b,
                    remaining_balance=0,
                )

        machine = MealyMachine(
            states=states,
            input_alphabet=alphabet,
            output_alphabet=OUTPUT_ALPHABET,
            transitions=transitions,
            outputs=outputs,
            initial_state="0k",
        )
        machine.reset(current_state)
        return machine

    def step(self, symbol: str) -> dict[str, Any]:
        """Thực thi 1 ký hiệu đầu vào qua MealyMachine và cập nhật kế toán/tồn kho."""
        result = self.mealy.step(symbol)
        out = result.output

        if out.code == "COIN_ACCEPTED":
            denom = int(symbol.replace("COIN_", "").replace("K", "")) * 1000
            self.balance += denom
            self.total_inserted += denom
        elif out.code == "MAX_BALANCE_EXCEEDED":
            self.total_inserted += out.rejected_coin
            self.total_rejected += out.rejected_coin
        elif out.code == "DISPENSE" and out.dispensed_product is not None:
            prod = self._products[out.dispensed_product]
            prod.stock -= 1
            self._sold_count[prod.code] += 1
            self.revenue += prod.price
            self.balance = out.remaining_balance
            if prod.stock == 0:
                self.mealy = self._build_mealy(current_state=self.mealy.current_state)
        elif out.code == "REFUNDED":
            self.total_refunded += out.refunded_amount
            self.balance = 0

        entry = {
            "step": len(self.log) + 1,
            **result.to_dict(),
            "balance_after": self.balance,
        }
        self.log.append(entry)
        self.last_step = entry
        return entry

    def run_sequence(
        self,
        symbols: list[str],
        reset_first: bool = True,
        dry_run: bool = False,
    ) -> dict[str, Any]:
        """Chạy một chuỗi ký hiệu đầu vào (trực tiếp hoặc giả lập dry_run)."""
        if dry_run:
            clone = copy.deepcopy(self)
            return clone.run_sequence(symbols, reset_first=reset_first, dry_run=False)

        valid_alphabet = set(self.mealy.input_alphabet)
        for sym in symbols:
            if sym not in valid_alphabet:
                raise ValueError(f"Ký hiệu đầu vào không hợp lệ trong chuỗi: {sym!r}.")

        if reset_first:
            self.reset(factory_reset=False)

        steps = [self.step(sym) for sym in symbols]
        accepted_count = sum(1 for s in steps if s["output"]["code"] in ACCEPTED_OUTPUT_CODES)
        warning_count = len(steps) - accepted_count

        return {
            "steps": steps,
            "final_state": self.mealy.current_state,
            "final_balance": self.balance,
            "all_accepted_operations": warning_count == 0,
            "summary": {
                "total_steps": len(steps),
                "accepted_steps": accepted_count,
                "warning_steps": warning_count,
            },
            "state": self.get_state(),
        }

    def reset(self, factory_reset: bool = False) -> dict[str, Any]:
        """Đưa máy về phiên sạch tại 0k (theo cấu hình hiện lưu hoặc mặc định gốc)."""
        if factory_reset:
            self._baseline_config = default_machine_config()
        self._init_epoch(self._baseline_config)
        return self.get_state()

    def clear_log(self) -> dict[str, Any]:
        """Xóa nhật ký bước chạy mà không làm thay đổi trạng thái hay số dư."""
        self.log = []
        return self.get_state()

    def update_config(self, new_config: MachineConfig) -> dict[str, Any]:
        """Kiểm tra, lưu cấu hình mới làm baseline và bắt đầu phiên sạch ở 0k."""
        validated = _validate_config(new_config)
        self._baseline_config = validated
        self._init_epoch(validated)
        return self.get_state()

    def restock(self, code: str, amount: int) -> dict[str, Any]:
        """Nạp thêm hàng giữa phiên mà không làm mất số dư hiện tại."""
        if isinstance(amount, bool) or not isinstance(amount, int) or amount < 0:
            raise ValueError("Số lượng nạp thêm phải là số nguyên >= 0.")

        target = code.strip().upper()
        if target == "ALL":
            targets = self._product_order
        elif target in self._products:
            targets = [target]
        else:
            raise ValueError(f"Mã sản phẩm không tồn tại: {code!r}.")

        if amount > 0:
            for item_code in targets:
                self._products[item_code].stock += amount
                self._restocked[item_code] += amount
            self.mealy = self._build_mealy(current_state=self.mealy.current_state)

        return self.get_state()

    def list_scenarios(self) -> list[dict[str, Any]]:
        """Trả về danh sách 7 kịch bản dựng sẵn cho Tab 7."""
        return [s.to_dict() for s in PRESET_SCENARIOS]

    def load_scenario(self, scenario_id: str) -> dict[str, Any]:
        """Nạp cấu hình chuẩn kèm tồn kho kịch bản để chạy minh họa Tab 7."""
        if scenario_id not in self._scenarios:
            raise KeyError(f"Không tìm thấy kịch bản: {scenario_id!r}.")

        scenario = self._scenarios[scenario_id]
        cfg = default_machine_config()
        for prod in cfg.products:
            if prod.code in scenario.stock_overrides:
                prod.stock = scenario.stock_overrides[prod.code]

        self._baseline_config = _validate_config(cfg)
        self._init_epoch(self._baseline_config)
        return {"state": self.get_state(), "scenario": scenario.to_dict()}

    def get_state(self) -> dict[str, Any]:
        """Xuất toàn bộ snapshot trạng thái, sản phẩm, kế toán và nhật ký."""
        return {
            "current_state": self.mealy.current_state,
            "balance": self.balance,
            "max_balance": self.max_balance,
            "denominations": list(self.denominations),
            "products": [self._products[c].to_dict() for c in self._product_order],
            "accounting": {
                "total_inserted": self.total_inserted,
                "revenue": self.revenue,
                "total_refunded": self.total_refunded,
                "total_rejected": self.total_rejected,
            },
            "last_step": copy.deepcopy(self.last_step),
            "log": copy.deepcopy(self.log),
            "automaton_meta": {
                "num_states": len(self.mealy.states),
                "num_inputs": len(self.mealy.input_alphabet),
                "states": list(self.mealy.states),
                "alphabet": list(self.mealy.input_alphabet),
                "initial_state": self.mealy.initial_state,
            },
            "stock_tracking": {
                code: {
                    "baseline": self._baseline_stock[code],
                    "restocked": self._restocked[code],
                    "sold": self._sold_count[code],
                    "current": self._products[code].stock,
                }
                for code in self._product_order
            },
        }

    def get_table(self) -> dict[str, Any]:
        """Xuất bảng chuyển trạng thái delta/lambda phục vụ Tab 4 và đồ thị Tab 5."""
        return {
            "states": list(self.mealy.states),
            "alphabet": list(self.mealy.input_alphabet),
            "initial_state": self.mealy.initial_state,
            "current_state": self.mealy.current_state,
            "rows": self.mealy.transition_table(),
        }
