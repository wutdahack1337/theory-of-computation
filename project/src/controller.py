"""
Controller - Chứa bộ điều khiển Finite Automata cho phần phân công của Hân:
1. TrafficLightController: Bộ điều khiển đèn giao thông 4 pha + chế độ khẩn cấp dựa trên DFA.
2. VendingMachineController: Bộ điều khiển máy bán hàng tự động dựa trên DFA.
"""

from typing import Any, Dict, List, Optional, Tuple
from .fa_engine import DFA


class TrafficLightController:
    """Điều khiển hệ thống đèn giao thông 4 pha tại ngã tư bằng DFA.

    Các trạng thái Q:
    - NS_GREEN: Bắc - Nam đèn Xanh (15s), Đông - Tây đèn Đỏ
    - NS_YELLOW: Bắc - Nam đèn Vàng (3s), Đông - Tây đèn Đỏ
    - EW_GREEN: Đông - Tây đèn Xanh (15s), Bắc - Nam đèn Đỏ
    - EW_YELLOW: Đông - Tây đèn Vàng (3s), Bắc - Nam đèn Đỏ
    - EMERGENCY_ALL_RED: Chế độ khẩn cấp (Ưu tiên xe cứu thương / sự cố)

    Bảng chữ cái đầu vào Σ:
    - 'TIMEOUT': Hết thời gian đếm lùi của pha hiện tại
    - 'MANUAL_NEXT': Chuyển pha thủ công (Step mode)
    - 'EMERGENCY_ON': Kích hoạt còi ưu tiên cứu thương
    - 'EMERGENCY_OFF': Tắt chế độ ưu tiên, phục hồi về NS_GREEN
    - 'RESET': Khởi động lại hệ thống về q0 = NS_GREEN
    """

    STATE_ORDER = [
        "NS_GREEN",
        "NS_YELLOW",
        "EW_GREEN",
        "EW_YELLOW",
        "EMERGENCY_ALL_RED",
    ]

    INPUT_ORDER = [
        "TIMEOUT",
        "MANUAL_NEXT",
        "EMERGENCY_ON",
        "EMERGENCY_OFF",
        "RESET",
    ]

    DURATIONS = {
        "NS_GREEN": 15,
        "NS_YELLOW": 3,
        "EW_GREEN": 15,
        "EW_YELLOW": 3,
        "EMERGENCY_ALL_RED": 0,
    }

    def __init__(self):
        self.states = set(self.STATE_ORDER)
        self.alphabet = set(self.INPUT_ORDER)
        self.start_state = "NS_GREEN"
        self.accept_states = {"NS_GREEN", "EW_GREEN"}

        self.transition_function: Dict[Tuple[str, str], str] = {
            # Chu kỳ chính 4 pha (TIMEOUT / MANUAL_NEXT)
            ("NS_GREEN", "TIMEOUT"): "NS_YELLOW",
            ("NS_GREEN", "MANUAL_NEXT"): "NS_YELLOW",
            ("NS_YELLOW", "TIMEOUT"): "EW_GREEN",
            ("NS_YELLOW", "MANUAL_NEXT"): "EW_GREEN",
            ("EW_GREEN", "TIMEOUT"): "EW_YELLOW",
            ("EW_GREEN", "MANUAL_NEXT"): "EW_YELLOW",
            ("EW_YELLOW", "TIMEOUT"): "NS_GREEN",
            ("EW_YELLOW", "MANUAL_NEXT"): "NS_GREEN",
            # Sự kiện khẩn cấp (EMERGENCY_ON / EMERGENCY_OFF)
            ("NS_GREEN", "EMERGENCY_ON"): "EMERGENCY_ALL_RED",
            ("NS_YELLOW", "EMERGENCY_ON"): "EMERGENCY_ALL_RED",
            ("EW_GREEN", "EMERGENCY_ON"): "EMERGENCY_ALL_RED",
            ("EW_YELLOW", "EMERGENCY_ON"): "EMERGENCY_ALL_RED",
            ("EMERGENCY_ALL_RED", "EMERGENCY_ON"): "EMERGENCY_ALL_RED",
            ("EMERGENCY_ALL_RED", "EMERGENCY_OFF"): "NS_GREEN",
            ("EMERGENCY_ALL_RED", "TIMEOUT"): "EMERGENCY_ALL_RED",
            ("EMERGENCY_ALL_RED", "MANUAL_NEXT"): "NS_GREEN",
            # EMERGENCY_OFF ở các trạng thái thường -> giữ nguyên (self-loop)
            ("NS_GREEN", "EMERGENCY_OFF"): "NS_GREEN",
            ("NS_YELLOW", "EMERGENCY_OFF"): "NS_YELLOW",
            ("EW_GREEN", "EMERGENCY_OFF"): "EW_GREEN",
            ("EW_YELLOW", "EMERGENCY_OFF"): "EW_YELLOW",
            # RESET từ mọi trạng thái về q0 = NS_GREEN
            ("NS_GREEN", "RESET"): "NS_GREEN",
            ("NS_YELLOW", "RESET"): "NS_GREEN",
            ("EW_GREEN", "RESET"): "NS_GREEN",
            ("EW_YELLOW", "RESET"): "NS_GREEN",
            ("EMERGENCY_ALL_RED", "RESET"): "NS_GREEN",
        }

        self.dfa = DFA(
            states=self.states,
            alphabet=self.alphabet,
            transition_function=self.transition_function,
            start_state=self.start_state,
            accept_states=self.accept_states,
            name="TrafficLight_DFA",
        )

        self.current_state = self.start_state
        self.time_left = self.DURATIONS[self.current_state]
        self.is_emergency = False
        self.last_transition: Optional[Tuple[str, str, str]] = None
        self.log: List[Dict[str, Any]] = []
        self._record_log("NONE", "INIT", self.current_state, "Khởi động hệ thống đèn giao thông")

    def _record_log(self, prev_state: str, input_event: str, next_state: str, note: str = ""):
        self.log.append({
            "step": len(self.log) + 1,
            "prev_state": prev_state,
            "input_event": input_event,
            "next_state": next_state,
            "time_left": self.time_left,
            "note": note,
        })

    def tick_second(self) -> Tuple[bool, str]:
        """Đếm lùi 1 giây. Nếu hết giờ, tự động kích hoạt TIMEOUT transition.

        Trả về: (có_chuyển_pha_không, trạng_thái_mới)
        """
        if self.is_emergency or self.current_state == "EMERGENCY_ALL_RED":
            return False, self.current_state

        self.time_left -= 1
        if self.time_left <= 0:
            return self.trigger_input("TIMEOUT")
        return False, self.current_state

    def trigger_input(self, symbol: str) -> Tuple[bool, str]:
        """Kích hoạt tín hiệu đầu vào cho DFA theo hàm chuyển δ(q, σ)."""
        if symbol == "RESET":
            self.reset()
            return True, self.current_state

        prev = self.current_state
        dest = self.transition_function.get((prev, symbol), None)
        if dest is None:
            return False, self.current_state

        # Đồng bộ cờ khẩn cấp theo trạng thái đích
        self.is_emergency = (dest == "EMERGENCY_ALL_RED")

        if dest != prev:
            self.current_state = dest
            self.dfa.step(symbol)
            self.dfa.current_state = dest
            self.time_left = self.DURATIONS.get(dest, 10)
            self.last_transition = (prev, symbol, dest)
            self._record_log(prev, symbol, dest, f"δ({prev}, {symbol}) = {dest}")
            return True, dest

        # Self-loop hợp lệ (ví dụ TIMEOUT khi đang khẩn cấp)
        if symbol in ("TIMEOUT", "EMERGENCY_ON", "EMERGENCY_OFF"):
            self.dfa.step(symbol)
            self.dfa.current_state = dest
            self.last_transition = (prev, symbol, dest)
            self._record_log(prev, symbol, dest, f"Giữ nguyên trạng thái {dest} (self-loop)")
        return False, self.current_state

    def toggle_emergency(self) -> Tuple[bool, str]:
        """Bật/tắt chế độ ưu tiên xe cứu thương."""
        if not self.is_emergency:
            return self.trigger_input("EMERGENCY_ON")
        else:
            return self.trigger_input("EMERGENCY_OFF")

    def manual_step(self) -> Tuple[bool, str]:
        """Chuyển pha ngay lập tức (Manual Step)."""
        return self.trigger_input("MANUAL_NEXT")

    def reset(self):
        """Khởi động lại toàn bộ chu kỳ về trạng thái khởi đầu NS_GREEN."""
        prev = self.current_state
        self.current_state = self.start_state
        self.dfa.reset()
        self.time_left = self.DURATIONS[self.current_state]
        self.is_emergency = False
        self.last_transition = (prev, "RESET", self.current_state)
        self._record_log(prev, "RESET", self.current_state, "Reset hệ thống về pha khởi đầu NS_GREEN")

    def clear_log(self):
        """Xóa nhật ký chuyển trạng thái."""
        self.log = []

    def get_next_expected_input(self) -> Tuple[str, str]:
        """Trả về (input tiếp theo dự kiến, trạng thái kế tiếp)."""
        if self.current_state == "EMERGENCY_ALL_RED":
            return "EMERGENCY_OFF", "NS_GREEN"
        nxt = self.transition_function.get((self.current_state, "TIMEOUT"), self.current_state)
        return "TIMEOUT", nxt

    def get_transition_table(self) -> List[Dict[str, Any]]:
        """Trả về bảng hàm chuyển δ(q, σ) theo thứ tự chuẩn để hiển thị UI."""
        rows = []
        for st in self.STATE_ORDER:
            row = {
                "state": st,
                "is_start": st == self.start_state,
                "is_accept": st in self.accept_states,
                "transitions": {
                    sym: self.transition_function.get((st, sym), "—")
                    for sym in self.INPUT_ORDER
                },
            }
            rows.append(row)
        return rows

    def get_light_signals(self) -> Dict[str, Dict[str, bool]]:
        """Trả về tín hiệu đèn (True/False) cho cả 2 hướng: Bắc-Nam (NS) và Đông-Tây (EW)."""
        st = self.current_state
        if st == "NS_GREEN":
            return {
                "NS": {"red": False, "yellow": False, "green": True},
                "EW": {"red": True, "yellow": False, "green": False},
            }
        elif st == "NS_YELLOW":
            return {
                "NS": {"red": False, "yellow": True, "green": False},
                "EW": {"red": True, "yellow": False, "green": False},
            }
        elif st == "EW_GREEN":
            return {
                "NS": {"red": True, "yellow": False, "green": False},
                "EW": {"red": False, "yellow": False, "green": True},
            }
        elif st == "EW_YELLOW":
            return {
                "NS": {"red": True, "yellow": False, "green": False},
                "EW": {"red": False, "yellow": True, "green": False},
            }
        else:  # EMERGENCY_ALL_RED
            return {
                "NS": {"red": True, "yellow": False, "green": False},
                "EW": {"red": True, "yellow": False, "green": False},
            }


class VendingMachineController:
    """Điều khiển Máy bán hàng tự động bằng DFA.

    Sản phẩm:
    - AQUAFINA: 5,000đ (5k)
    - COCA: 10,000đ (10k)
    - REDBULL: 15,000đ (15k)
    - COFFEE: 20,000đ (20k)

    Trạng thái Q (Tổng tiền hiện tại trong máy):
    - 0k, 5k, 10k, 15k, 20k, 25k, 30k, 35k, 40k, 45k, 50k
    - q0 = 0k
    - F = {5k, 10k, ..., 50k} (đủ tiền mua ít nhất 1 sản phẩm; từ 20k đủ mua mọi sản phẩm)

    Đầu vào Σ (Alphabet):
    - 'COIN_5K', 'COIN_10K', 'COIN_20K'
    - 'BUY_AQUAFINA', 'BUY_COCA', 'BUY_REDBULL', 'BUY_COFFEE'
    - 'REFUND'
    """

    PRODUCTS = {
        "AQUAFINA": {"name": "Nước suối Aquafina", "price": 5000, "icon": "💧", "color": "#0284c7"},
        "COCA": {"name": "Coca-Cola Sleek", "price": 10000, "icon": "🥤", "color": "#dc2626"},
        "REDBULL": {"name": "Tăng lực Red Bull", "price": 15000, "icon": "⚡", "color": "#d97706"},
        "COFFEE": {"name": "Cà phê Highlands", "price": 20000, "icon": "☕", "color": "#78350f"},
    }

    MAX_BALANCE = 50000

    def __init__(self):
        self.balance = 0
        self.states = [f"{b // 1000}k" for b in range(0, self.MAX_BALANCE + 5000, 5000)]
        self.alphabet = {
            "COIN_5K", "COIN_10K", "COIN_20K",
            "BUY_AQUAFINA", "BUY_COCA", "BUY_REDBULL", "BUY_COFFEE",
            "REFUND",
        }

        # Xây dựng hàm chuyển trạng thái DFA δ: Q × Σ → Q
        self.transition_function: Dict[Tuple[str, str], str] = {}
        for b in range(0, self.MAX_BALANCE + 5000, 5000):
            st = f"{b // 1000}k"
            # Nạp coin (chặn trên tại MAX_BALANCE = 50k)
            self.transition_function[(st, "COIN_5K")] = f"{min(b + 5000, self.MAX_BALANCE) // 1000}k"
            self.transition_function[(st, "COIN_10K")] = f"{min(b + 10000, self.MAX_BALANCE) // 1000}k"
            self.transition_function[(st, "COIN_20K")] = f"{min(b + 20000, self.MAX_BALANCE) // 1000}k"
            self.transition_function[(st, "REFUND")] = "0k"

            # Mua hàng
            for p_code, p_info in self.PRODUCTS.items():
                inp = f"BUY_{p_code}"
                if b >= p_info["price"]:
                    rem = b - p_info["price"]
                    self.transition_function[(st, inp)] = f"{rem // 1000}k"
                else:
                    self.transition_function[(st, inp)] = st

        self.accept_states = {f"{b // 1000}k" for b in range(5000, self.MAX_BALANCE + 5000, 5000)}
        self.dfa = DFA(
            states=set(self.states),
            alphabet=self.alphabet,
            transition_function=self.transition_function,
            start_state="0k",
            accept_states=self.accept_states,
            name="VendingMachine_DFA",
        )

        self.dispensed_items: List[str] = []
        self.change_returned: int = 0
        self.last_change_breakdown: Dict[int, int] = {}
        self.last_transition: Optional[Tuple[str, str, str]] = None
        self.last_message: str = "Chào mừng quý khách! Vui lòng nạp tiền (5k / 10k / 20k)."
        self.log: List[Dict[str, Any]] = []
        self._record_log(0, "INIT", "0k", "Khởi động máy bán hàng tự động")

    def _record_log(self, prev_balance: int, input_event: str, next_state: str, action: str):
        prev_st = f"{prev_balance // 1000}k"
        self.log.append({
            "step": len(self.log) + 1,
            "prev_state": prev_st,
            "prev_balance": prev_balance,
            "input_event": input_event,
            "next_state": next_state,
            "next_balance": int(next_state.replace("k", "")) * 1000,
            "state_label": next_state,
            "action": action,
        })

    @property
    def current_state(self) -> str:
        return f"{self.balance // 1000}k"

    @staticmethod
    def breakdown_change(amount: int) -> Dict[int, int]:
        """Phân tích số tiền thừa thành các mệnh giá 20k, 10k, 5k (tham lam)."""
        rem = amount
        result: Dict[int, int] = {}
        for coin in (20000, 10000, 5000):
            count = rem // coin
            if count > 0:
                result[coin] = count
                rem %= coin
        return result

    def get_affordable_products(self) -> List[str]:
        """Trả về danh sách mã sản phẩm có thể mua với số dư hiện tại."""
        return [
            code for code, info in self.PRODUCTS.items()
            if self.balance >= info["price"]
        ]

    def insert_money(self, amount: int) -> Tuple[bool, str]:
        """Nạp tiền vào máy (5000, 10000, 20000)."""
        coin_event_map = {5000: "COIN_5K", 10000: "COIN_10K", 20000: "COIN_20K"}
        event = coin_event_map.get(amount)
        if not event:
            return False, "Mệnh giá không hợp lệ (chỉ nhận 5k, 10k, 20k)"

        if self.balance + amount > self.MAX_BALANCE:
            msg = (
                f"Không thể nạp +{amount:,}đ: vượt giới hạn tối đa {self.MAX_BALANCE:,}đ! "
                f"Hãy chọn mua hàng hoặc nhấn Hoàn tiền."
            )
            self.last_message = msg
            return False, msg

        prev_balance = self.balance
        prev_st = self.current_state
        next_st = self.transition_function.get((prev_st, event), prev_st)
        self.balance = int(next_st.replace("k", "")) * 1000
        self.dfa.step(event)
        self.dfa.current_state = next_st
        self.last_transition = (prev_st, event, next_st)
        self.last_message = f"Đã nhận +{amount:,} VND. Số dư hiện tại: {self.balance:,} VND (State: {next_st})."
        self._record_log(prev_balance, event, next_st, self.last_message)
        return True, self.last_message

    def select_product(self, product_code: str) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
        """Chọn mua một sản phẩm."""
        if product_code not in self.PRODUCTS:
            return False, "Sản phẩm không tồn tại", None

        product = self.PRODUCTS[product_code]
        event = f"BUY_{product_code}"
        price = product["price"]
        prev_balance = self.balance
        prev_st = self.current_state

        if self.balance < price:
            msg = f"Số dư không đủ! {product['name']} giá {price:,} VND (cần thêm {price - self.balance:,} VND)."
            self.last_message = msg
            self.last_transition = (prev_st, event, prev_st)
            self._record_log(prev_balance, event, prev_st, msg)
            return False, msg, None

        next_st = self.transition_function.get((prev_st, event), prev_st)
        self.balance = int(next_st.replace("k", "")) * 1000
        self.dfa.step(event)
        self.dfa.current_state = next_st
        self.dispensed_items.append(product["name"])
        self.last_transition = (prev_st, event, next_st)
        msg = f"Đã xuất {product['icon']} {product['name']} ({price:,}đ)! Số dư còn lại: {self.balance:,} VND."
        self.last_message = msg
        self._record_log(prev_balance, event, next_st, msg)
        return True, msg, product

    def refund(self) -> Tuple[int, Dict[int, int], str]:
        """Hủy giao dịch và trả lại toàn bộ tiền thừa."""
        if self.balance == 0:
            msg = "Không có tiền thừa để trả lại (đang ở trạng thái 0k)."
            self.last_message = msg
            return 0, {}, msg

        prev_balance = self.balance
        prev_st = self.current_state
        change_breakdown = self.breakdown_change(prev_balance)

        self.balance = 0
        self.dfa.step("REFUND")
        self.dfa.current_state = "0k"
        self.change_returned += prev_balance
        self.last_change_breakdown = change_breakdown
        self.last_transition = (prev_st, "REFUND", "0k")

        parts = [f"{cnt}×{coin // 1000}k" for coin, cnt in change_breakdown.items()]
        msg = f"Đã trả lại {prev_balance:,} VND tiền thừa ({' + '.join(parts)})."
        self.last_message = msg
        self._record_log(prev_balance, "REFUND", "0k", msg)
        return prev_balance, change_breakdown, msg

    def reset(self):
        """Đưa máy bán hàng về trạng thái khởi đầu ban đầu."""
        self.balance = 0
        self.dfa.reset()
        self.dispensed_items = []
        self.change_returned = 0
        self.last_change_breakdown = {}
        self.last_transition = None
        self.last_message = "Đã khởi động lại máy bán hàng. Vui lòng nạp tiền (5k / 10k / 20k)."
        self.log = []
        self._record_log(0, "RESET", "0k", "Reset máy bán hàng về trạng thái 0k")
