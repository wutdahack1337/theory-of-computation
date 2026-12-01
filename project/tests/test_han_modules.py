"""
Unit tests kiểm thử toàn bộ phần phân công của Hân:
1. TrafficLightController (DFA 4 pha, đếm lùi, khẩn cấp, bảng chuyển δ, log)
2. VendingMachineController (DFA 0k..50k, nạp coin, mua hàng, trả tiền thừa, giới hạn 50k)
3. Smoke test khởi tạo & điều hướng toàn bộ 8 màn hình Tkinter (bao gồm Màn 2, Màn 3, Màn 6)
"""

import os
import sys
import unittest

PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_DIR not in sys.path:
    sys.path.insert(0, PROJECT_DIR)

from project.src.controller import TrafficLightController, VendingMachineController


class TestTrafficLightController(unittest.TestCase):
    def test_full_four_phase_cycle(self):
        tl = TrafficLightController()
        self.assertEqual(tl.current_state, "NS_GREEN")
        self.assertEqual(tl.time_left, 15)

        expected_cycle = [
            ("NS_GREEN", "NS_YELLOW", 3),
            ("NS_YELLOW", "EW_GREEN", 15),
            ("EW_GREEN", "EW_YELLOW", 3),
            ("EW_YELLOW", "NS_GREEN", 15),
        ]
        for prev_exp, next_exp, dur_exp in expected_cycle:
            changed, new_st = tl.trigger_input("TIMEOUT")
            self.assertTrue(changed)
            self.assertEqual(new_st, next_exp)
            self.assertEqual(tl.time_left, dur_exp)
            # Đảm bảo log ghi đúng prev_state -> next_state
            last_entry = tl.log[-1]
            self.assertEqual(last_entry["prev_state"], prev_exp)
            self.assertEqual(last_entry["next_state"], next_exp)
            self.assertEqual(last_entry["input_event"], "TIMEOUT")

    def test_tick_second_auto_transition(self):
        tl = TrafficLightController()
        # 14 lần tick vẫn ở NS_GREEN (time_left = 1)
        for _ in range(14):
            changed, st = tl.tick_second()
            self.assertFalse(changed)
            self.assertEqual(st, "NS_GREEN")
        self.assertEqual(tl.time_left, 1)

        # Tick thứ 15 kích hoạt TIMEOUT -> NS_YELLOW
        changed, st = tl.tick_second()
        self.assertTrue(changed)
        self.assertEqual(st, "NS_YELLOW")
        self.assertEqual(tl.time_left, 3)

    def test_emergency_mode_and_recovery(self):
        tl = TrafficLightController()
        tl.manual_step()  # -> NS_YELLOW
        self.assertEqual(tl.current_state, "NS_YELLOW")

        # Kích hoạt khẩn cấp
        changed, st = tl.toggle_emergency()
        self.assertTrue(changed)
        self.assertEqual(st, "EMERGENCY_ALL_RED")
        self.assertTrue(tl.is_emergency)

        # Kiểm tra tất cả đèn đều Đỏ
        sig = tl.get_light_signals()
        self.assertTrue(sig["NS"]["red"] and sig["EW"]["red"])
        self.assertFalse(sig["NS"]["green"] or sig["EW"]["green"])

        # tick_second không làm thay đổi trạng thái trong chế độ khẩn cấp
        changed, st = tl.tick_second()
        self.assertFalse(changed)
        self.assertEqual(st, "EMERGENCY_ALL_RED")

        # Manual step khi đang khẩn cấp phải tắt cờ is_emergency và quay về NS_GREEN
        changed, st = tl.manual_step()
        self.assertTrue(changed)
        self.assertEqual(st, "NS_GREEN")
        self.assertFalse(tl.is_emergency)

    def test_transition_table_completeness(self):
        tl = TrafficLightController()
        table = tl.get_transition_table()
        self.assertEqual(len(table), 5)
        for row in table:
            for sym in tl.INPUT_ORDER:
                self.assertIn(row["transitions"][sym], tl.states)


class TestVendingMachineController(unittest.TestCase):
    def test_insert_buy_and_refund_flow(self):
        vm = VendingMachineController()
        self.assertEqual(vm.current_state, "0k")
        self.assertFalse(vm.dfa.in_accept_state())

        # Nạp 10k + 20k = 30k
        ok1, _ = vm.insert_money(10000)
        ok2, _ = vm.insert_money(20000)
        self.assertTrue(ok1 and ok2)
        self.assertEqual(vm.balance, 30000)
        self.assertEqual(vm.current_state, "30k")
        self.assertTrue(vm.dfa.in_accept_state())

        # Kiểm tra log ghi đúng prev_state -> next_state
        self.assertEqual(vm.log[-1]["prev_state"], "10k")
        self.assertEqual(vm.log[-1]["next_state"], "30k")

        # Mua Cà phê (20k) -> còn 10k
        ok_buy, _, prod = vm.select_product("COFFEE")
        self.assertTrue(ok_buy)
        self.assertEqual(prod["price"], 20000)
        self.assertEqual(vm.balance, 10000)
        self.assertEqual(vm.current_state, "10k")
        self.assertEqual(len(vm.dispensed_items), 1)

        # Trả tiền thừa 10k -> về 0k
        returned, breakdown, _ = vm.refund()
        self.assertEqual(returned, 10000)
        self.assertEqual(breakdown, {10000: 1})
        self.assertEqual(vm.balance, 0)
        self.assertEqual(vm.current_state, "0k")

    def test_insufficient_balance_and_max_limit(self):
        vm = VendingMachineController()
        vm.insert_money(5000)

        # Không đủ mua Red Bull (15k)
        ok, _, prod = vm.select_product("REDBULL")
        self.assertFalse(ok)
        self.assertIsNone(prod)
        self.assertEqual(vm.balance, 5000)

        # Nạp lên 45k rồi thử nạp thêm 10k (vượt 50k) -> bị từ chối an toàn
        vm.insert_money(20000)
        vm.insert_money(20000)
        self.assertEqual(vm.balance, 45000)
        ok_over, _ = vm.insert_money(10000)
        self.assertFalse(ok_over)
        self.assertEqual(vm.balance, 45000)

        # Nạp 5k để đạt đúng 50k -> hợp lệ
        ok_exact, _ = vm.insert_money(5000)
        self.assertTrue(ok_exact)
        self.assertEqual(vm.balance, 50000)

    def test_change_breakdown_greedy(self):
        self.assertEqual(VendingMachineController.breakdown_change(35000), {20000: 1, 10000: 1, 5000: 1})
        self.assertEqual(VendingMachineController.breakdown_change(45000), {20000: 2, 5000: 1})
        self.assertEqual(VendingMachineController.breakdown_change(15000), {10000: 1, 5000: 1})

    def test_reset(self):
        vm = VendingMachineController()
        vm.insert_money(20000)
        vm.select_product("COCA")
        vm.reset()
        self.assertEqual(vm.balance, 0)
        self.assertEqual(vm.current_state, "0k")
        self.assertEqual(vm.dispensed_items, [])
        self.assertEqual(vm.change_returned, 0)


class TestHanScreensSmoke(unittest.TestCase):
    def test_all_eight_screens_initialize_and_switch(self):
        from project.src.main import MainApp

        app = MainApp()
        try:
            app.withdraw()
            self.assertEqual(len(app.screens), 8)

            # Duyệt qua tất cả 8 màn hình để chắc chắn không crash
            for idx in range(8):
                app.show_screen(idx)
                app.update_idletasks()

            # Tương tác thử trên Màn 2 (TrafficSimScreen) và Màn 3 (TrafficLogScreen)
            s2 = app.screens[1]
            s3 = app.screens[2]
            s2.step_once()
            s3.refresh_all()
            self.assertEqual(s2.tl.current_state, "NS_YELLOW")
            self.assertEqual(s3.tl.current_state, "NS_YELLOW")

            # Tương tác thử trên Màn 6 (VendingScreen)
            s6 = app.screens[5]
            s6._on_insert_money(20000)
            s6._on_buy("REDBULL")
            self.assertEqual(s6.vm.balance, 5000)
            s6._on_refund()
            self.assertEqual(s6.vm.balance, 0)
        finally:
            app.destroy()


if __name__ == "__main__":
    unittest.main()
