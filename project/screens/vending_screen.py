"""
Màn 6: Máy bán hàng tự động (Vending Machine DFA).
[PHẦN PHÂN CÔNG CỦA HÂN - THEO PLAN.MD]

- Giao diện tủ bán nước tương tác (Aquafina 5k, Coca 10k, Red Bull 15k, Cà phê 20k).
- Nạp tiền mệnh giá 5.000đ, 10.000đ, 20.000đ; tùy chọn tự động trả tiền thừa hoặc hoàn tiền thủ công.
- Animation khay ra hàng và khay trả tiền thừa (phân tích mệnh giá 20k/10k/5k).
- Sơ đồ đồ thị trạng thái DFA trực quan (0k → 50k) & Nhật ký chuyển trạng thái chi tiết.
"""

import tkinter as tk
from tkinter import ttk
from typing import Dict, List, Optional
from src.controller import VendingMachineController


class VendingScreen(ttk.Frame):
    """Màn 6: Máy bán hàng tự động dựa trên DFA (VendingMachineController)."""

    def __init__(self, parent, controller, shared_vm: Optional[VendingMachineController] = None):
        super().__init__(parent)
        self.controller = controller
        self.vm = shared_vm if shared_vm else VendingMachineController()

        self.auto_refund_var = tk.BooleanVar(value=False)
        self.product_widgets: Dict[str, Dict[str, tk.Widget]] = {}

        # Trạng thái animation khay ra hàng & tiền thừa
        self.drop_anim_id = None
        self.drop_progress = 1.0
        self.last_dispensed_product: Optional[Dict] = None
        self.last_change_amount: int = 0
        self.last_change_map: Dict[int, int] = {}
        self.demo_after_ids: List[str] = []

        self._build_ui()
        self.bind("<Map>", lambda _e: self.update_display())
        self.update_display()

    def _build_ui(self):
        # Header
        header = tk.Frame(self, bg="#1e293b", padx=20, pady=12)
        header.pack(fill="x")

        tk.Label(
            header,
            text="MÀN 6: MÁY BÁN HÀNG TỰ ĐỘNG (VENDING DFA)",
            font=("Segoe UI", 12, "bold"),
            fg="#f8fafc",
            bg="#1e293b",
        ).pack(side="left")

        btn_demo = tk.Button(
            header,
            text="⚡ Demo nhanh (10k+20k → Cà phê → Thối 10k)",
            font=("Segoe UI", 8, "bold"),
            bg="#f59e0b",
            fg="#0f172a",
            relief="flat",
            cursor="hand2",
            padx=9,
            pady=4,
            command=self.run_quick_demo,
        )
        btn_demo.pack(side="right")

        # Khung nội dung chính 2 cột
        body = tk.Frame(self, bg="#f8fafc", padx=14, pady=12)
        body.pack(fill="both", expand=True)

        body.columnconfigure(0, weight=3)
        body.columnconfigure(1, weight=2)
        body.rowconfigure(0, weight=1)

        # =====================================================================
        # CỘT TRÁI: TỦ BÁN NƯỚC TƯƠNG TÁC
        # =====================================================================
        cabinet = tk.LabelFrame(
            body,
            text="  TỦ MÁY BÁN HÀNG TỰ ĐỘNG (VENDING TERMINAL)  ",
            font=("Segoe UI", 10, "bold"),
            fg="#0f172a",
            bg="#334155",
            padx=12,
            pady=10,
            relief="solid",
            bd=2,
        )
        cabinet.grid(row=0, column=0, sticky="nsew", padx=(0, 8))

        # 1. Màn hình LED số dư & trạng thái
        led_frame = tk.Frame(cabinet, bg="#0f172a", padx=12, pady=10, relief="sunken", bd=3)
        led_frame.pack(fill="x", pady=(0, 10))

        led_top = tk.Frame(led_frame, bg="#0f172a")
        led_top.pack(fill="x")

        self.lbl_balance = tk.Label(
            led_top,
            text="SỐ DƯ: 0 VND",
            font=("Consolas", 15, "bold"),
            fg="#4ade80",
            bg="#0f172a",
        )
        self.lbl_balance.pack(side="left")

        self.lbl_state_pill = tk.Label(
            led_top,
            text="STATE: 0k",
            font=("Consolas", 11, "bold"),
            fg="#0f172a",
            bg="#fbbf24",
            padx=8,
            pady=2,
        )
        self.lbl_state_pill.pack(side="right")

        self.lbl_led_msg = tk.Label(
            led_frame,
            text="Chào mừng quý khách! Vui lòng nạp tiền (5k / 10k / 20k).",
            font=("Segoe UI", 9),
            fg="#e2e8f0",
            bg="#0f172a",
            anchor="w",
            justify="left",
            wraplength=500,
        )
        self.lbl_led_msg.pack(fill="x", pady=(5, 0))

        # 2. Kệ trưng bày 4 sản phẩm (Grid 2x2)
        shelf_frame = tk.Frame(cabinet, bg="#1e293b", padx=8, pady=8, relief="groove", bd=1)
        shelf_frame.pack(fill="x", pady=(0, 10))

        tk.Label(
            shelf_frame,
            text="KỆ SẢN PHẨM (CHỌN MÓN KHI ĐỦ SỐ DƯ)",
            font=("Segoe UI", 8, "bold"),
            fg="#94a3b8",
            bg="#1e293b",
        ).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 6))

        product_codes = list(self.vm.PRODUCTS.keys())
        for idx, code in enumerate(product_codes):
            info = self.vm.PRODUCTS[code]
            r = 1 + idx // 2
            c = idx % 2
            shelf_frame.columnconfigure(c, weight=1)

            card = tk.Frame(
                shelf_frame,
                bg="#ffffff",
                highlightbackground="#cbd5e1",
                highlightthickness=2,
                padx=10,
                pady=8,
            )
            card.grid(row=r, column=c, sticky="nsew", padx=5, pady=4)

            top_row = tk.Frame(card, bg="#ffffff")
            top_row.pack(fill="x")

            lbl_icon = tk.Label(top_row, text=info["icon"], font=("Segoe UI", 18), bg="#ffffff")
            lbl_icon.pack(side="left", padx=(0, 8))

            info_col = tk.Frame(top_row, bg="#ffffff")
            info_col.pack(side="left", fill="x", expand=True)

            tk.Label(
                info_col,
                text=info["name"],
                font=("Segoe UI", 9, "bold"),
                fg="#0f172a",
                bg="#ffffff",
                anchor="w",
            ).pack(fill="x")

            tk.Label(
                info_col,
                text=f"Giá: {info['price']:,}đ",
                font=("Consolas", 9, "bold"),
                fg=info["color"],
                bg="#ffffff",
                anchor="w",
            ).pack(fill="x")

            bot_row = tk.Frame(card, bg="#ffffff")
            bot_row.pack(fill="x", pady=(6, 0))

            lbl_avail = tk.Label(
                bot_row,
                text="Chưa đủ tiền",
                font=("Segoe UI", 8, "italic"),
                fg="#64748b",
                bg="#ffffff",
            )
            lbl_avail.pack(side="left")

            btn_buy = tk.Button(
                bot_row,
                text=f"Mua ({info['price'] // 1000}k)",
                font=("Segoe UI", 8, "bold"),
                bg="#94a3b8",
                fg="#ffffff",
                relief="flat",
                cursor="hand2",
                padx=10,
                pady=3,
                command=lambda p=code: self._on_buy(p),
            )
            btn_buy.pack(side="right")

            self.product_widgets[code] = {
                "card": card,
                "avail": lbl_avail,
                "btn": btn_buy,
            }

        # 3. Khe nạp tiền (5k / 10k / 20k) & Nút Hoàn tiền / Reset
        coin_box = tk.Frame(cabinet, bg="#1e293b", padx=10, pady=8)
        coin_box.pack(fill="x", pady=(0, 10))

        tk.Label(
            coin_box,
            text="KHE NẠP TIỀN (INPUT ALPHABET: COIN_5K / COIN_10K / COIN_20K)",
            font=("Segoe UI", 8, "bold"),
            fg="#94a3b8",
            bg="#1e293b",
        ).pack(anchor="w", pady=(0, 6))

        coin_row = tk.Frame(coin_box, bg="#1e293b")
        coin_row.pack(fill="x")

        coin_specs = [
            ("+5,000đ", 5000, "#0284c7"),
            ("+10,000đ", 10000, "#2563eb"),
            ("+20,000đ", 20000, "#7c3aed"),
        ]
        for txt, amt, col in coin_specs:
            tk.Button(
                coin_row,
                text=txt,
                font=("Segoe UI", 8, "bold"),
                bg=col,
                fg="#ffffff",
                relief="flat",
                cursor="hand2",
                padx=9,
                pady=5,
                command=lambda a=amt: self._on_insert_money(a),
            ).pack(side="left", padx=(0, 5))

        tk.Button(
            coin_row,
            text="💰 Thối tiền",
            font=("Segoe UI", 8, "bold"),
            bg="#f59e0b",
            fg="#0f172a",
            relief="flat",
            cursor="hand2",
            padx=9,
            pady=5,
            command=self._on_refund,
        ).pack(side="left", padx=(4, 5))

        tk.Button(
            coin_row,
            text="⟲ Reset",
            font=("Segoe UI", 8, "bold"),
            bg="#475569",
            fg="#ffffff",
            relief="flat",
            cursor="hand2",
            padx=8,
            pady=5,
            command=self._on_reset,
        ).pack(side="right")

        opt_row = tk.Frame(coin_box, bg="#1e293b")
        opt_row.pack(fill="x", pady=(5, 0))

        tk.Checkbutton(
            opt_row,
            text="Tự động thối tiền sau khi mua",
            variable=self.auto_refund_var,
            font=("Segoe UI", 8),
            fg="#cbd5e1",
            bg="#1e293b",
            selectcolor="#0f172a",
            activebackground="#1e293b",
            activeforeground="#ffffff",
        ).pack(side="left")

        self.lbl_stats = tk.Label(
            opt_row,
            text="Xuất: 0 món | Thối: 0đ",
            font=("Segoe UI", 8, "bold"),
            fg="#38bdf8",
            bg="#1e293b",
        )
        self.lbl_stats.pack(side="right")

        # 4. Khay nhận hàng & Khay trả tiền thừa (Canvas có animation)
        self.tray_canvas = tk.Canvas(cabinet, bg="#0f172a", height=125, highlightthickness=1, highlightbackground="#475569")
        self.tray_canvas.pack(fill="both", expand=True)
        self.tray_canvas.bind("<Configure>", lambda _e: self._draw_trays())

        # =====================================================================
        # CỘT PHẢI: SƠ ĐỒ DFA & NHẬT KÝ CHUYỂN TRẠNG THÁI
        # =====================================================================
        right_panel = tk.Frame(body, bg="#f8fafc")
        right_panel.grid(row=0, column=1, sticky="nsew")
        right_panel.rowconfigure(0, weight=3)
        right_panel.rowconfigure(1, weight=2)
        right_panel.columnconfigure(0, weight=1)

        # 1. Card sơ đồ trạng thái DFA
        dfa_card = tk.LabelFrame(
            right_panel,
            text="  1. SƠ ĐỒ DFA (STATE = TỔNG TIỀN)  ",
            font=("Segoe UI", 10, "bold"),
            fg="#0f172a",
            bg="#ffffff",
            padx=10,
            pady=8,
            relief="solid",
            bd=1,
        )
        dfa_card.grid(row=0, column=0, sticky="nsew", pady=(0, 8))

        self.dfa_canvas = tk.Canvas(dfa_card, bg="#ffffff", height=205, highlightthickness=0)
        self.dfa_canvas.pack(fill="both", expand=True)
        self.dfa_canvas.bind("<Configure>", lambda _e: self._draw_dfa_graph())

        self.lbl_last_trans = tk.Label(
            dfa_card,
            text="δ gần nhất: INIT → 0k (q₀)",
            font=("Consolas", 8, "bold"),
            fg="#b45309",
            bg="#fffbeb",
            padx=8,
            pady=5,
            relief="groove",
            bd=1,
            anchor="w",
        )
        self.lbl_last_trans.pack(fill="x", pady=(6, 4))

        formal_txt = (
            "M = (Q, Σ, δ, q₀, F) | Q = {0k..50k}, q₀ = 0k\n"
            "F = {5k..50k} (vòng kép: đủ mua ít nhất 1 món)"
        )
        tk.Label(
            dfa_card,
            text=formal_txt,
            font=("Consolas", 7),
            fg="#475569",
            bg="#f8fafc",
            justify="left",
            anchor="w",
            padx=6,
            pady=4,
        ).pack(fill="x")

        # 2. Card Nhật ký chuyển trạng thái
        log_card = tk.LabelFrame(
            right_panel,
            text="  2. NHẬT KÝ CHUYỂN TRẠNG THÁI  ",
            font=("Segoe UI", 10, "bold"),
            fg="#0f172a",
            bg="#ffffff",
            padx=10,
            pady=8,
            relief="solid",
            bd=1,
        )
        log_card.grid(row=1, column=0, sticky="nsew")

        cols = ("step", "from", "input", "to", "detail")
        self.log_tree = ttk.Treeview(log_card, columns=cols, show="headings", height=7)
        self.log_tree.heading("step", text="#")
        self.log_tree.heading("from", text="Từ q")
        self.log_tree.heading("input", text="Input σ")
        self.log_tree.heading("to", text="Đến q'")
        self.log_tree.heading("detail", text="Hành động")

        self.log_tree.column("step", width=32, anchor="center")
        self.log_tree.column("from", width=48, anchor="center")
        self.log_tree.column("input", width=88, anchor="center")
        self.log_tree.column("to", width=48, anchor="center")
        self.log_tree.column("detail", width=160, anchor="w")

        self.log_tree.tag_configure("buy", background="#dcfce7", foreground="#14532d")
        self.log_tree.tag_configure("refund", background="#fef3c7", foreground="#92400e")
        self.log_tree.tag_configure("fail", background="#fee2e2", foreground="#991b1b")

        log_scroll = ttk.Scrollbar(log_card, orient="vertical", command=self.log_tree.yview)
        self.log_tree.configure(yscrollcommand=log_scroll.set)

        self.log_tree.pack(side="left", fill="both", expand=True)
        log_scroll.pack(side="right", fill="y")

    # =========================================================================
    # SỰ KIỆN TƯƠNG TÁC
    # =========================================================================
    def _cancel_demo(self):
        for aid in self.demo_after_ids:
            try:
                self.after_cancel(aid)
            except Exception:
                pass
        self.demo_after_ids = []

    def _on_insert_money(self, amount: int):
        self._cancel_demo()
        self.vm.insert_money(amount)
        self.update_display()

    def _on_buy(self, product_code: str):
        self._cancel_demo()
        ok, _msg, product = self.vm.select_product(product_code)
        if ok and product:
            self.last_dispensed_product = product
            self._start_drop_animation()
            if self.auto_refund_var.get() and self.vm.balance > 0:
                returned, breakdown, _rmsg = self.vm.refund()
                self.last_change_amount = returned
                self.last_change_map = breakdown
        self.update_display()

    def _on_refund(self):
        self._cancel_demo()
        returned, breakdown, _msg = self.vm.refund()
        if returned > 0:
            self.last_change_amount = returned
            self.last_change_map = breakdown
            self._start_drop_animation()
        self.update_display()

    def _on_reset(self):
        self._cancel_demo()
        self.vm.reset()
        self.last_dispensed_product = None
        self.last_change_amount = 0
        self.last_change_map = {}
        self.drop_progress = 1.0
        self.update_display()

    def run_quick_demo(self):
        """Chạy kịch bản mẫu tự động: Reset → Nạp 10k → Nạp 20k → Mua Cà phê (20k) → Thối 10k."""
        self._on_reset()
        steps = [
            (300, lambda: self._demo_step_insert(10000)),
            (1000, lambda: self._demo_step_insert(20000)),
            (1800, lambda: self._demo_step_buy("COFFEE")),
            (2700, lambda: self._demo_step_refund()),
        ]
        for delay, fn in steps:
            aid = self.after(delay, fn)
            self.demo_after_ids.append(aid)

    def _demo_step_insert(self, amount: int):
        self.vm.insert_money(amount)
        self.update_display()

    def _demo_step_buy(self, code: str):
        ok, _msg, product = self.vm.select_product(code)
        if ok and product:
            self.last_dispensed_product = product
            self._start_drop_animation()
        self.update_display()

    def _demo_step_refund(self):
        returned, breakdown, _msg = self.vm.refund()
        if returned > 0:
            self.last_change_amount = returned
            self.last_change_map = breakdown
            self._start_drop_animation()
        self.update_display()

    def _start_drop_animation(self):
        if self.drop_anim_id:
            try:
                self.after_cancel(self.drop_anim_id)
            except Exception:
                pass
        self.drop_progress = 0.0
        self._animate_drop()

    def _animate_drop(self):
        self.drop_progress = min(1.0, self.drop_progress + 0.14)
        self._draw_trays()
        if self.drop_progress < 1.0:
            self.drop_anim_id = self.after(35, self._animate_drop)
        else:
            self.drop_anim_id = None

    # =========================================================================
    # CẬP NHẬT GIAO DIỆN & VẼ CANVAS
    # =========================================================================
    def update_display(self):
        st = self.vm.current_state
        bal = self.vm.balance
        is_acc = self.vm.dfa.in_accept_state()

        self.lbl_balance.config(text=f"SỐ DƯ: {bal:,} VND")
        self.lbl_state_pill.config(
            text=f"STATE: {st}" + (" ★ ACCEPT" if is_acc else ""),
            bg="#4ade80" if is_acc else "#fbbf24",
            fg="#0f172a",
        )
        self.lbl_led_msg.config(text=self.vm.last_message)
        self.lbl_stats.config(
            text=f"Xuất: {len(self.vm.dispensed_items)} món | Thối: {self.vm.change_returned:,}đ"
        )

        # Cập nhật trạng thái từng thẻ sản phẩm
        for code, widgets in self.product_widgets.items():
            price = self.vm.PRODUCTS[code]["price"]
            can_buy = bal >= price
            if can_buy:
                widgets["card"].config(highlightbackground="#10b981", bg="#f0fdf4")
                widgets["avail"].config(text="✓ Đủ tiền", fg="#15803d", bg="#f0fdf4", font=("Segoe UI", 8, "bold"))
                widgets["btn"].config(bg="#10b981", fg="#ffffff")
            else:
                need = price - bal
                widgets["card"].config(highlightbackground="#cbd5e1", bg="#ffffff")
                widgets["avail"].config(text=f"Cần thêm {need // 1000}k", fg="#64748b", bg="#ffffff", font=("Segoe UI", 8, "italic"))
                widgets["btn"].config(bg="#94a3b8", fg="#ffffff")

        # Cập nhật nhãn hàm chuyển gần nhất
        if self.vm.last_transition:
            p_st, ev, n_st = self.vm.last_transition
            self.lbl_last_trans.config(text=f"Hàm chuyển gần nhất: δ({p_st}, {ev}) = {n_st}")
        else:
            self.lbl_last_trans.config(text="Hàm chuyển gần nhất: INIT → 0k (q₀)")

        # Cập nhật Treeview Log
        for item in self.log_tree.get_children():
            self.log_tree.delete(item)

        for entry in self.vm.log:
            ev = entry.get("input_event", "")
            act = entry.get("action", "")
            tags = ()
            if "không đủ" in act.lower():
                tags = ("fail",)
            elif ev.startswith("BUY_"):
                tags = ("buy",)
            elif ev == "REFUND":
                tags = ("refund",)

            self.log_tree.insert(
                "",
                "end",
                values=(
                    entry.get("step", ""),
                    entry.get("prev_state", ""),
                    ev,
                    entry.get("next_state", ""),
                    act,
                ),
                tags=tags,
            )

        children = self.log_tree.get_children()
        if children:
            self.log_tree.see(children[-1])

        self._draw_trays()
        self._draw_dfa_graph()

    def _draw_trays(self):
        c = self.tray_canvas
        c.delete("all")
        w = c.winfo_width()
        h = c.winfo_height()
        if w < 50:
            w = 540
        if h < 50:
            h = 118

        mid = w * 0.56
        pad = 10

        # Khay trái: KHAY NHẬN HÀNG (DISPENSE CHUTE)
        c.create_rectangle(pad, pad, mid - 6, h - pad, fill="#1e293b", outline="#38bdf8", width=2)
        c.create_text((pad + mid - 6) / 2, pad + 11, text="KHAY NHẬN NƯỚC (DISPENSE CHUTE)", fill="#38bdf8", font=("Segoe UI", 8, "bold"))

        if self.last_dispensed_product:
            p = self.last_dispensed_product
            tray_cx = (pad + mid - 6) / 2
            y_start = pad + 26
            y_end = h - pad - 34
            curr_y = y_start + (y_end - y_start) * self.drop_progress

            c.create_rectangle(tray_cx - 88, curr_y - 14, tray_cx + 88, curr_y + 14, fill="#0f172a", outline="#10b981", width=2)
            c.create_text(
                tray_cx,
                curr_y,
                text=f"{p['icon']} {p['name']}",
                fill="#4ade80",
                font=("Segoe UI", 9, "bold"),
            )
            recent = ", ".join(self.vm.dispensed_items[-2:])
            c.create_text(
                tray_cx,
                h - pad - 10,
                text=f"Đã mua ({len(self.vm.dispensed_items)}): {recent}",
                fill="#94a3b8",
                font=("Segoe UI", 7),
            )
        else:
            c.create_text((pad + mid - 6) / 2, h / 2 + 6, text="(Chưa có sản phẩm nào được xuất)", fill="#64748b", font=("Segoe UI", 8, "italic"))

        # Khay phải: KHAY TRẢ TIỀN THỪA (CHANGE TRAY)
        c.create_rectangle(mid + 6, pad, w - pad, h - pad, fill="#1e293b", outline="#fbbf24", width=2)
        cx_r = (mid + 6 + w - pad) / 2
        c.create_text(cx_r, pad + 11, text="KHAY TIỀN THỪA (CHANGE)", fill="#fbbf24", font=("Segoe UI", 8, "bold"))

        if self.last_change_amount > 0 and self.last_change_map:
            y_coin = pad + 32 + 16 * self.drop_progress
            c.create_text(cx_r, y_coin, text=f"+{self.last_change_amount:,} VND", fill="#fde047", font=("Consolas", 11, "bold"))
            parts = [f"{cnt}×{coin // 1000}k" for coin, cnt in self.last_change_map.items()]
            c.create_text(cx_r, y_coin + 22, text=" | ".join(parts), fill="#fef3c7", font=("Consolas", 8, "bold"))
        else:
            c.create_text(cx_r, h / 2 + 6, text="0 VND", fill="#64748b", font=("Consolas", 10))

    def _draw_dfa_graph(self):
        c = self.dfa_canvas
        c.delete("all")
        w = c.winfo_width()
        h = c.winfo_height()
        if w < 50:
            w = 380
        if h < 50:
            h = 210

        curr = self.vm.current_state
        # 11 trạng thái xếp 2 hàng gọn gàng:
        # Hàng 1 (trái -> phải): 0k, 5k, 10k, 15k, 20k, 25k
        # Hàng 2 (phải -> trái): 30k, 35k, 40k, 45k, 50k
        top_states = ["0k", "5k", "10k", "15k", "20k", "25k"]
        bot_states = ["30k", "35k", "40k", "45k", "50k"]

        margin_x = 44
        y1 = h * 0.32
        y2 = h * 0.74
        step_x = (w - margin_x - 28) / 5
        r = min(18, step_x * 0.34)

        coords: Dict[str, tuple] = {}
        for i, st in enumerate(top_states):
            coords[st] = (margin_x + i * step_x, y1)
        for i, st in enumerate(bot_states):
            # Đi ngược từ phải sang trái để thành đường chữ U liên tục từ 25k xuống 30k
            coords[st] = (margin_x + (5 - i) * step_x, y2)

        # Mũi tên start q0 -> 0k
        x0, y0 = coords["0k"]
        c.create_line(6, y0, x0 - r - 2, y0, arrow="last", fill="#0f172a", width=2)
        c.create_text(13, y0 - 13, text="q₀", font=("Segoe UI", 8, "bold"), fill="#0f172a")

        # Vẽ chuỗi cạnh cơ sở +5k dọc theo đường đi 0k -> 5k -> ... -> 50k
        ordered = top_states + bot_states
        for i in range(len(ordered) - 1):
            s1, s2 = ordered[i], ordered[i + 1]
            x1, yy1 = coords[s1]
            x2, yy2 = coords[s2]
            if yy1 == yy2:
                # Cùng hàng
                if x2 > x1:
                    c.create_line(x1 + r, yy1, x2 - r, yy2, arrow="last", fill="#cbd5e1", width=1.5)
                else:
                    c.create_line(x1 - r, yy1, x2 + r, yy2, arrow="last", fill="#cbd5e1", width=1.5)
            else:
                # Nối dọc từ 25k xuống 30k
                c.create_line(x1, yy1 + r, x2, yy2 - r, arrow="last", fill="#cbd5e1", width=1.5)

        # Highlight cạnh chuyển trạng thái gần nhất (nếu có và khác self-loop)
        if self.vm.last_transition:
            src, ev, dst = self.vm.last_transition
            if src in coords and dst in coords and src != dst:
                sx, sy = coords[src]
                dx, dy = coords[dst]
                edge_col = "#10b981" if ev.startswith("BUY_") else ("#f59e0b" if ev == "REFUND" else "#2563eb")
                # Đường cong nhẹ tránh chồng lên các node trung gian
                mx = (sx + dx) / 2
                my = (sy + dy) / 2
                curve_y = my - 28 if (sy == dy == y1) else (my + 28 if (sy == dy == y2) else my)
                c.create_line(sx, sy, mx, curve_y, dx, dy, smooth=True, arrow="last", fill=edge_col, width=2.5)
                c.create_text(mx, curve_y - 8 if curve_y <= my else curve_y + 8, text=ev, font=("Consolas", 7, "bold"), fill=edge_col)

        # Vẽ các node trạng thái
        for st in ordered:
            nx, ny = coords[st]
            is_active = (st == curr)
            is_accept = (st in self.vm.accept_states)

            fill_c = "#fef3c7" if is_active else ("#f0fdf4" if is_accept else "#ffffff")
            border_c = "#d97706" if is_active else ("#16a34a" if is_accept else "#64748b")

            if is_active:
                c.create_oval(nx - r - 5, ny - r - 5, nx + r + 5, ny + r + 5, outline="#f59e0b", width=3)

            c.create_oval(nx - r, ny - r, nx + r, ny + r, fill=fill_c, outline=border_c, width=2.5 if is_active else 1.5)
            if is_accept:
                c.create_oval(nx - r + 3, ny - r + 3, nx + r - 3, ny + r - 3, outline=border_c, width=1)

            c.create_text(nx, ny, text=st, font=("Consolas", 8, "bold"), fill="#0f172a")
