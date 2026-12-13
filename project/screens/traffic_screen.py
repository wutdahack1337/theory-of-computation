"""
Màn 2 & Màn 3: Hệ thống điều khiển Đèn giao thông dựa trên DFA.
[PHẦN PHÂN CÔNG CỦA HÂN - THEO PLAN.MD]

- Màn 2 (TrafficSimScreen): Mô phỏng trực quan ngã tư 4 pha có xe di chuyển + Đồ thị trạng thái DFA động.
- Màn 3 (TrafficLogScreen): Định nghĩa hình thức DFA, bảng hàm chuyển δ(q, σ), Step thủ công & Transition Log.
"""

import math
import tkinter as tk
from tkinter import ttk
from typing import Optional
from src.controller import TrafficLightController


class TrafficSimScreen(ttk.Frame):
    """Màn 2: Mô phỏng đèn giao thông ngã tư 4 pha và đồ thị DFA động."""

    def __init__(self, parent, controller, shared_tl: Optional[TrafficLightController] = None):
        super().__init__(parent)
        self.controller = controller
        self.tl = shared_tl if shared_tl else TrafficLightController()
        self.is_running = False
        self.timer_id = None
        self.anim_id = None
        self.delay_ms = 1000
        self.speed_var = tk.IntVar(value=self.delay_ms)

        # Trạng thái animation xe & đèn nhấp nháy cứu thương
        self.car_ns_pos = 0.15  # tỉ lệ 0..1 theo trục dọc
        self.car_ew_pos = 0.15  # tỉ lệ 0..1 theo trục ngang
        self.ambulance_pos = 0.0
        self.siren_phase = False

        self._build_ui()
        self.bind("<Map>", lambda _e: self.on_show())
        self.update_display()

    def on_show(self):
        """Đồng bộ lại hiển thị khi chuyển từ Màn 3 quay lại Màn 2."""
        self._sync_emergency_btn()
        self.update_display()

    def _build_ui(self):
        # Header bar
        header = tk.Frame(self, bg="#1e293b", padx=20, pady=12)
        header.pack(fill="x")

        tk.Label(
            header,
            text="MÀN 2: ĐÈN GIAO THÔNG & SƠ ĐỒ DFA",
            font=("Segoe UI", 12, "bold"),
            fg="#f8fafc",
            bg="#1e293b",
        ).pack(side="left")

        btn_go_log = tk.Button(
            header,
            text="Màn 3: Bảng δ & Log →",
            font=("Segoe UI", 9, "bold"),
            bg="#3b82f6",
            fg="#ffffff",
            relief="flat",
            cursor="hand2",
            padx=10,
            pady=4,
            command=lambda: self.controller.show_screen(2),
        )
        btn_go_log.pack(side="right")

        # Khung nội dung chính chia 2 cột: Trái (Cột đèn + Ngã tư), Phải (Sơ đồ DFA)
        body = tk.Frame(self, bg="#f8fafc", padx=15, pady=15)
        body.pack(fill="both", expand=True)

        body.columnconfigure(0, weight=1)
        body.columnconfigure(1, weight=1)
        body.rowconfigure(0, weight=1)

        # CỘT TRÁI: Mô phỏng đèn ngã tư
        left_card = tk.LabelFrame(
            body,
            text="  MÔ PHỎNG TRỰC QUAN NGÃ TƯ 4 PHA  ",
            font=("Segoe UI", 10, "bold"),
            fg="#0f172a",
            bg="#ffffff",
            padx=14,
            pady=10,
            relief="solid",
            bd=1,
        )
        left_card.grid(row=0, column=0, sticky="nsew", padx=(0, 8))

        # Canvas vẽ ngã tư và đèn
        self.sim_canvas = tk.Canvas(left_card, bg="#263345", height=300, highlightthickness=0)
        self.sim_canvas.pack(fill="both", expand=True, pady=(0, 10))
        self.sim_canvas.bind("<Configure>", lambda _e: self._draw_intersection())

        # Khung thông tin trạng thái, đếm lùi & input kế tiếp
        status_bar = tk.Frame(left_card, bg="#f1f5f9", padx=10, pady=8, relief="groove", bd=1)
        status_bar.pack(fill="x", pady=(0, 8))

        status_top = tk.Frame(status_bar, bg="#f1f5f9")
        status_top.pack(fill="x")

        self.lbl_status = tk.Label(
            status_top,
            text="Pha 1: Bắc-Nam Xanh",
            font=("Segoe UI", 9, "bold"),
            fg="#0f172a",
            bg="#f1f5f9",
        )
        self.lbl_status.pack(side="left")

        self.lbl_countdown = tk.Label(
            status_top,
            text="15s",
            font=("Segoe UI", 10, "bold"),
            fg="#2563eb",
            bg="#f1f5f9",
        )
        self.lbl_countdown.pack(side="right")

        self.lbl_next_input = tk.Label(
            status_bar,
            text="State: NS_GREEN | Next: TIMEOUT → NS_YELLOW",
            font=("Consolas", 8, "bold"),
            fg="#475569",
            bg="#f1f5f9",
            anchor="w",
        )
        self.lbl_next_input.pack(fill="x", pady=(3, 0))

        # Bộ điều khiển nút bấm
        ctrl_box = tk.Frame(left_card, bg="#ffffff")
        ctrl_box.pack(fill="x")

        self.btn_play = tk.Button(
            ctrl_box,
            text="▶ Play",
            font=("Segoe UI", 8, "bold"),
            bg="#10b981",
            fg="#ffffff",
            relief="flat",
            cursor="hand2",
            padx=10,
            pady=5,
            command=self.toggle_play,
        )
        self.btn_play.pack(side="left", padx=(0, 4))

        self.btn_step = tk.Button(
            ctrl_box,
            text="⏭ Step",
            font=("Segoe UI", 8, "bold"),
            bg="#e2e8f0",
            fg="#0f172a",
            relief="flat",
            cursor="hand2",
            padx=8,
            pady=5,
            command=self.step_once,
        )
        self.btn_step.pack(side="left", padx=(0, 4))

        self.btn_emergency = tk.Button(
            ctrl_box,
            text="🚨 Khẩn cấp",
            font=("Segoe UI", 8, "bold"),
            bg="#ef4444",
            fg="#ffffff",
            relief="flat",
            cursor="hand2",
            padx=8,
            pady=5,
            command=self.toggle_emergency,
        )
        self.btn_emergency.pack(side="left", padx=(0, 4))

        self.btn_reset = tk.Button(
            ctrl_box,
            text="⟲ Reset",
            font=("Segoe UI", 8, "bold"),
            bg="#e2e8f0",
            fg="#0f172a",
            relief="flat",
            cursor="hand2",
            padx=8,
            pady=5,
            command=self.reset_sim,
        )
        self.btn_reset.pack(side="right")

        # Tốc độ (dùng chung 1 self.speed_var)
        speed_box = tk.Frame(left_card, bg="#ffffff")
        speed_box.pack(fill="x", pady=(6, 0))
        tk.Label(speed_box, text="Tốc độ:", font=("Segoe UI", 8, "bold"), bg="#ffffff", fg="#64748b").pack(side="left")

        for label, ms in [("0.5x", 2000), ("1.0x (Chuẩn)", 1000), ("2.0x", 500)]:
            rb = tk.Radiobutton(
                speed_box,
                text=label,
                value=ms,
                font=("Segoe UI", 8),
                bg="#ffffff",
                activebackground="#ffffff",
                variable=self.speed_var,
                command=lambda val=ms: self.set_speed(val),
            )
            rb.pack(side="left", padx=4)

        # CỘT PHẢI: Sơ đồ đồ thị DFA
        right_card = tk.LabelFrame(
            body,
            text="  ĐỒ THỊ TRẠNG THÁI DFA  ",
            font=("Segoe UI", 10, "bold"),
            fg="#0f172a",
            bg="#ffffff",
            padx=12,
            pady=10,
            relief="solid",
            bd=1,
        )
        right_card.grid(row=0, column=1, sticky="nsew", padx=(8, 0))

        self.dfa_canvas = tk.Canvas(right_card, bg="#ffffff", height=320, highlightthickness=0)
        self.dfa_canvas.pack(fill="both", expand=True)
        self.dfa_canvas.bind("<Configure>", lambda _e: self._draw_dfa_graph())

        # Hộp hiển thị chuyển trạng thái vừa xảy ra
        self.lbl_last_trans = tk.Label(
            right_card,
            text="δ gần nhất: INIT → NS_GREEN (q₀)",
            font=("Consolas", 8, "bold"),
            fg="#1d4ed8",
            bg="#eff6ff",
            padx=8,
            pady=5,
            relief="groove",
            bd=1,
            anchor="w",
        )
        self.lbl_last_trans.pack(fill="x", pady=(6, 4))

        legend_box = tk.Frame(right_card, bg="#f8fafc", padx=6, pady=4)
        legend_box.pack(fill="x")
        tk.Label(
            legend_box,
            text="◎ Vòng kép: Accept | → q₀: Start | Nét đứt: EMERGENCY",
            font=("Segoe UI", 8, "italic"),
            fg="#475569",
            bg="#f8fafc",
        ).pack(anchor="w")

    def set_speed(self, ms: int):
        self.delay_ms = ms
        self.speed_var.set(ms)

    def _sync_emergency_btn(self):
        if self.tl.is_emergency or self.tl.current_state == "EMERGENCY_ALL_RED":
            self.btn_emergency.config(text="✔ Tắt khẩn cấp", bg="#475569")
        else:
            self.btn_emergency.config(text="🚨 Khẩn cấp", bg="#ef4444")

    def toggle_play(self):
        if not self.is_running:
            self.is_running = True
            self.btn_play.config(text="⏸ Pause", bg="#f59e0b")
            self._timer_loop()
            self._anim_loop()
        else:
            self.is_running = False
            self.btn_play.config(text="▶ Play", bg="#10b981")
            if self.timer_id:
                self.after_cancel(self.timer_id)
                self.timer_id = None
            if self.anim_id:
                self.after_cancel(self.anim_id)
                self.anim_id = None

    def _timer_loop(self):
        if not self.is_running:
            return
        self.tl.tick_second()
        self._sync_emergency_btn()
        self.update_display()
        self.timer_id = self.after(self.delay_ms, self._timer_loop)

    def _anim_loop(self):
        """Cập nhật vị trí xe mượt mà trên ngã tư theo tín hiệu đèn."""
        if not self.is_running:
            return
        signals = self.tl.get_light_signals()
        step_speed = 0.032 if self.delay_ms == 1000 else (0.018 if self.delay_ms > 1000 else 0.055)

        if self.tl.current_state == "EMERGENCY_ALL_RED":
            self.siren_phase = not self.siren_phase
            self.ambulance_pos = (self.ambulance_pos + step_speed * 1.4) % 1.15
        else:
            self.siren_phase = False
            # Xe hướng Bắc - Nam (chạy khi xanh hoặc đã vượt qua vạch dừng)
            if signals["NS"]["green"] or self.car_ns_pos < 0.20 or self.car_ns_pos > 0.30:
                if not signals["NS"]["red"] or not (0.20 <= self.car_ns_pos <= 0.30):
                    self.car_ns_pos = (self.car_ns_pos + step_speed) % 1.0
            # Xe hướng Đông - Tây
            if signals["EW"]["green"] or self.car_ew_pos < 0.20 or self.car_ew_pos > 0.30:
                if not signals["EW"]["red"] or not (0.20 <= self.car_ew_pos <= 0.30):
                    self.car_ew_pos = (self.car_ew_pos + step_speed) % 1.0

        self._draw_intersection()
        self.anim_id = self.after(80, self._anim_loop)

    def step_once(self):
        if self.is_running:
            self.toggle_play()
        self.tl.manual_step()
        self._sync_emergency_btn()
        self.update_display()

    def toggle_emergency(self):
        self.tl.toggle_emergency()
        self._sync_emergency_btn()
        if self.tl.is_emergency:
            self.ambulance_pos = 0.05
        self.update_display()

    def reset_sim(self):
        if self.is_running:
            self.toggle_play()
        self.tl.reset()
        self.car_ns_pos = 0.15
        self.car_ew_pos = 0.15
        self.ambulance_pos = 0.0
        self._sync_emergency_btn()
        self.update_display()

    def update_display(self):
        curr = self.tl.current_state
        time_left = self.tl.time_left

        state_names = {
            "NS_GREEN": "PHA 1: B-N XANH | Đ-T ĐỎ",
            "NS_YELLOW": "PHA 2: B-N VÀNG | Đ-T ĐỎ",
            "EW_GREEN": "PHA 3: Đ-T XANH | B-N ĐỎ",
            "EW_YELLOW": "PHA 4: Đ-T VÀNG | B-N ĐỎ",
            "EMERGENCY_ALL_RED": "🚨 KHẨN CẤP: TẤT CẢ ĐỎ",
        }
        self.lbl_status.config(
            text=state_names.get(curr, curr),
            fg="#dc2626" if curr == "EMERGENCY_ALL_RED" else "#0f172a",
        )

        if curr == "EMERGENCY_ALL_RED":
            self.lbl_countdown.config(text="ƯU TIÊN", fg="#ef4444")
        else:
            timer_col = "#16a34a" if "GREEN" in curr else "#d97706"
            self.lbl_countdown.config(text=f"Còn: {time_left:02d}s", fg=timer_col)

        next_inp, next_st = self.tl.get_next_expected_input()
        self.lbl_next_input.config(
            text=f"State: {curr}  |  Next: {next_inp} → {next_st}"
        )

        if self.tl.last_transition:
            prev_s, sym, dst_s = self.tl.last_transition
            self.lbl_last_trans.config(text=f"δ({prev_s}, {sym}) = {dst_s}")
        else:
            self.lbl_last_trans.config(text="δ gần nhất: INIT → NS_GREEN (q₀)")

        self._draw_intersection()
        self._draw_dfa_graph()

    def _draw_intersection(self):
        c = self.sim_canvas
        c.delete("all")
        w = c.winfo_width()
        h = c.winfo_height()
        if w < 50:
            w = 420
        if h < 50:
            h = 300

        cx, cy = w / 2, h / 2
        rw = min(112, w * 0.28, h * 0.36)
        signals = self.tl.get_light_signals()
        curr_state = self.tl.current_state
        time_left = self.tl.time_left

        # 1. Nền 4 góc vỉa hè & cây xanh
        c.create_rectangle(0, 0, w, h, fill="#2e4053", outline="")
        for gx, gy in [(14, 14), (w - 30, 14), (14, h - 30), (w - 30, h - 30)]:
            c.create_oval(gx, gy, gx + 18, gy + 18, fill="#166534", outline="#22c55e", width=1)

        # 2. Mặt đường nhựa ngã tư
        c.create_rectangle(0, cy - rw / 2, w, cy + rw / 2, fill="#1e293b", outline="#475569", width=1)
        c.create_rectangle(cx - rw / 2, 0, cx + rw / 2, h, fill="#1e293b", outline="#475569", width=1)
        c.create_rectangle(cx - rw / 2, cy - rw / 2, cx + rw / 2, cy + rw / 2, fill="#1e293b", outline="")

        # Vạch kẻ tim đường đứt nét
        c.create_line(0, cy, cx - rw / 2 - 12, cy, fill="#facc15", dash=(8, 6), width=2)
        c.create_line(cx + rw / 2 + 12, cy, w, cy, fill="#facc15", dash=(8, 6), width=2)
        c.create_line(cx, 0, cx, cy - rw / 2 - 12, fill="#facc15", dash=(8, 6), width=2)
        c.create_line(cx, cy + rw / 2 + 12, cx, h, fill="#facc15", dash=(8, 6), width=2)

        # Vạch dừng (Stop lines) & vạch sang đường (Zebra)
        for offset in range(-int(rw / 2) + 8, int(rw / 2) - 4, 12):
            # Bắc & Nam
            c.create_rectangle(cx + offset, cy - rw / 2 - 10, cx + offset + 6, cy - rw / 2 - 2, fill="#cbd5e1", outline="")
            c.create_rectangle(cx + offset, cy + rw / 2 + 2, cx + offset + 6, cy + rw / 2 + 10, fill="#cbd5e1", outline="")
            # Tây & Đông
            c.create_rectangle(cx - rw / 2 - 10, cy + offset, cx - rw / 2 - 2, cy + offset + 6, fill="#cbd5e1", outline="")
            c.create_rectangle(cx + rw / 2 + 2, cy + offset, cx + rw / 2 + 10, cy + offset + 6, fill="#cbd5e1", outline="")

        # 3. Xe di chuyển theo làn Bắc-Nam (chiều từ trên xuống ở làn trái/phải)
        ns_y = self.car_ns_pos * (h - 24) + 12
        ns_x = cx - rw / 4
        c.create_rectangle(ns_x - 8, ns_y - 13, ns_x + 8, ns_y + 13, fill="#38bdf8", outline="#0284c7", width=2)
        c.create_rectangle(ns_x - 5, ns_y - 4, ns_x + 5, ns_y + 5, fill="#bae6fd", outline="")

        # Xe di chuyển theo làn Đông-Tây (chiều từ trái sang phải)
        ew_x = self.car_ew_pos * (w - 24) + 12
        ew_y = cy + rw / 4
        c.create_rectangle(ew_x - 13, ew_y - 8, ew_x + 13, ew_y + 8, fill="#fb923c", outline="#c2410c", width=2)
        c.create_rectangle(ew_x - 4, ew_y - 5, ew_x + 5, ew_y + 5, fill="#ffedd5", outline="")

        # Xe cứu thương khi bật chế độ khẩn cấp
        if curr_state == "EMERGENCY_ALL_RED":
            amb_x = (self.ambulance_pos * w) % max(w, 1)
            amb_y = cy - rw / 4
            c.create_rectangle(amb_x - 18, amb_y - 10, amb_x + 18, amb_y + 10, fill="#ffffff", outline="#dc2626", width=2)
            # Chữ thập đỏ trên nóc xe
            c.create_line(amb_x - 5, amb_y, amb_x + 5, amb_y, fill="#dc2626", width=3)
            c.create_line(amb_x, amb_y - 5, amb_x, amb_y + 5, fill="#dc2626", width=3)
            siren_col = "#ef4444" if self.siren_phase else "#3b82f6"
            c.create_oval(amb_x + 8, amb_y - 4, amb_x + 14, amb_y + 2, fill=siren_col, outline="")

            # Banner cảnh báo khẩn cấp
            c.create_rectangle(w / 2 - 155, 8, w / 2 + 155, 30, fill="#dc2626", outline="#fecaca", width=1)
            c.create_text(w / 2, 19, text="🚨 KHẨN CẤP: TẤT CẢ ĐÈN ĐỎ (CỨU THƯƠNG)", fill="#ffffff", font=("Segoe UI", 8, "bold"))

        # 4. Cột đèn Bắc - Nam (góc Tây - Bắc)
        ns_box_x = max(14, cx - rw / 2 - 58)
        ns_box_y = max(34, cy - rw / 2 - 90)
        self._draw_traffic_box(
            c,
            ns_box_x,
            ns_box_y,
            signals["NS"],
            "BẮC - NAM",
            time_left if "NS" in curr_state else None,
        )

        # 5. Cột đèn Đông - Tây (góc Đông - Nam)
        ew_box_x = min(w - 58, cx + rw / 2 + 18)
        ew_box_y = min(h - 102, cy + rw / 2 + 10)
        self._draw_traffic_box(
            c,
            ew_box_x,
            ew_box_y,
            signals["EW"],
            "ĐÔNG - TÂY",
            time_left if "EW" in curr_state else None,
        )

    def _draw_traffic_box(self, c, x, y, light_sig, label, timer_val):
        box_w, box_h = 38, 82
        c.create_rectangle(x, y, x + box_w, y + box_h, fill="#0f172a", outline="#cbd5e1", width=2)

        # Đèn Đỏ
        r_color = "#ef4444" if light_sig["red"] else "#450a0a"
        c.create_oval(x + 9, y + 6, x + 29, y + 26, fill=r_color, outline="#1e293b")
        if light_sig["red"]:
            c.create_oval(x + 6, y + 3, x + 32, y + 29, outline="#fca5a5", width=2)

        # Đèn Vàng
        y_color = "#f59e0b" if light_sig["yellow"] else "#451a03"
        c.create_oval(x + 9, y + 31, x + 29, y + 51, fill=y_color, outline="#1e293b")
        if light_sig["yellow"]:
            c.create_oval(x + 6, y + 28, x + 32, y + 54, outline="#fde68a", width=2)

        # Đèn Xanh
        g_color = "#10b981" if light_sig["green"] else "#022c22"
        c.create_oval(x + 9, y + 56, x + 29, y + 76, fill=g_color, outline="#1e293b")
        if light_sig["green"]:
            c.create_oval(x + 6, y + 53, x + 32, y + 79, outline="#6ee7b7", width=2)

        # Nhãn tên hướng & đồng hồ đếm lùi
        c.create_text(x + box_w / 2, y + box_h + 11, text=label, fill="#f8fafc", font=("Segoe UI", 7, "bold"))
        if timer_val is not None:
            c.create_rectangle(x + 4, y - 20, x + box_w - 4, y - 3, fill="#0f172a", outline="#38bdf8", width=1)
            c.create_text(x + box_w / 2, y - 11, text=f"{timer_val:02d}s", fill="#38bdf8", font=("Consolas", 8, "bold"))

    def _draw_dfa_graph(self):
        c = self.dfa_canvas
        c.delete("all")
        w = c.winfo_width()
        h = c.winfo_height()
        if w < 50:
            w = 420
        if h < 50:
            h = 320

        curr_state = self.tl.current_state
        cx, cy = w / 2, h / 2
        rx = min(w * 0.36, 155)
        ry = min(h * 0.36, 118)

        nodes = {
            "NS_GREEN": {"label": "NS_GREEN\n(15s)", "angle": -90, "base_col": "#10b981"},
            "NS_YELLOW": {"label": "NS_YELLOW\n(3s)", "angle": 0, "base_col": "#f59e0b"},
            "EW_GREEN": {"label": "EW_GREEN\n(15s)", "angle": 90, "base_col": "#10b981"},
            "EW_YELLOW": {"label": "EW_YELLOW\n(3s)", "angle": 180, "base_col": "#f59e0b"},
        }

        node_coords = {}
        for st, info in nodes.items():
            rad = math.radians(info["angle"])
            node_coords[st] = (cx + rx * math.cos(rad), cy + ry * math.sin(rad))
        node_coords["EMERGENCY_ALL_RED"] = (cx, cy)

        r_main = 37
        r_em = 33

        # 1. Mũi tên vào trạng thái khởi đầu q0 = NS_GREEN
        sx0, sy0 = node_coords["NS_GREEN"]
        c.create_line(sx0 - 72, sy0, sx0 - r_main - 3, sy0, arrow="last", fill="#0f172a", width=2)
        c.create_text(sx0 - 80, sy0, text="q₀", font=("Segoe UI", 9, "bold"), fill="#0f172a")

        # 2. Vẽ mũi tên nét đứt EMERGENCY_ON từ 4 pha -> EMERGENCY_ALL_RED
        ex, ey = node_coords["EMERGENCY_ALL_RED"]
        for st in ("NS_GREEN", "NS_YELLOW", "EW_GREEN", "EW_YELLOW"):
            sx, sy = node_coords[st]
            ang = math.atan2(ey - sy, ex - sx)
            p1x = sx + r_main * math.cos(ang)
            p1y = sy + r_main * math.sin(ang)
            p2x = ex - r_em * math.cos(ang)
            p2y = ey - r_em * math.sin(ang)
            is_em_active = (curr_state == "EMERGENCY_ALL_RED" and self.tl.last_transition and self.tl.last_transition[0] == st)
            c.create_line(
                p1x, p1y, p2x, p2y,
                arrow="last",
                fill="#ef4444" if is_em_active else "#fca5a5",
                width=2 if is_em_active else 1,
                dash=(4, 3),
            )

        # Mũi tên EMERGENCY_OFF từ EMERGENCY_ALL_RED -> NS_GREEN (lệch nhẹ sang phải)
        c.create_line(
            ex + 10, ey - r_em,
            sx0 + 10, sy0 + r_main,
            arrow="last",
            fill="#10b981",
            width=2 if curr_state == "EMERGENCY_ALL_RED" else 1,
            dash=(4, 2),
        )
        c.create_text(ex + 38, (ey + sy0) / 2, text="EM_OFF", font=("Consolas", 7, "bold"), fill="#059669")

        # 3. Vẽ mũi tên chu kỳ chính TIMEOUT giữa 4 trạng thái
        cycle = [
            ("NS_GREEN", "NS_YELLOW", 18, -14),
            ("NS_YELLOW", "EW_GREEN", 18, 14),
            ("EW_GREEN", "EW_YELLOW", -18, 14),
            ("EW_YELLOW", "NS_GREEN", -18, -14),
        ]
        for src, dst, lbl_dx, lbl_dy in cycle:
            sx, sy = node_coords[src]
            dx, dy = node_coords[dst]
            angle = math.atan2(dy - sy, dx - sx)
            p1x = sx + (r_main + 2) * math.cos(angle)
            p1y = sy + (r_main + 2) * math.sin(angle)
            p2x = dx - (r_main + 2) * math.cos(angle)
            p2y = dy - (r_main + 2) * math.sin(angle)

            is_active_edge = (curr_state == src)
            edge_col = "#2563eb" if is_active_edge else "#94a3b8"
            edge_w = 3 if is_active_edge else 1.5
            c.create_line(p1x, p1y, p2x, p2y, arrow="last", fill=edge_col, width=edge_w)

            mx, my = (p1x + p2x) / 2 + lbl_dx, (p1y + p2y) / 2 + lbl_dy
            c.create_text(
                mx, my,
                text="TIMEOUT",
                font=("Consolas", 7, "bold" if is_active_edge else "normal"),
                fill="#1d4ed8" if is_active_edge else "#64748b",
            )

        # 4. Vẽ các node trạng thái
        for st, (nx, ny) in node_coords.items():
            is_active = (st == curr_state)
            is_accept = (st in self.tl.accept_states)
            r = r_main if st != "EMERGENCY_ALL_RED" else r_em

            if st == "EMERGENCY_ALL_RED":
                fill_c = "#fee2e2" if is_active else "#fff5f5"
                border_c = "#dc2626" if is_active else "#f87171"
                txt_lbl = "EMERGENCY\nALL_RED"
                txt_col = "#b91c1c"
            else:
                info = nodes[st]
                fill_c = "#dbeafe" if is_active else "#ffffff"
                border_c = "#2563eb" if is_active else info["base_col"]
                txt_lbl = info["label"]
                txt_col = "#0f172a"

            if is_active:
                halo_col = "#f87171" if st == "EMERGENCY_ALL_RED" else "#60a5fa"
                c.create_oval(nx - r - 6, ny - r - 6, nx + r + 6, ny + r + 6, outline=halo_col, width=3)

            c.create_oval(nx - r, ny - r, nx + r, ny + r, fill=fill_c, outline=border_c, width=3 if is_active else 2)
            if is_accept:
                # Double circle cho trạng thái chấp nhận F = {NS_GREEN, EW_GREEN}
                c.create_oval(nx - r + 4, ny - r + 4, nx + r - 4, ny + r - 4, outline=border_c, width=1)

            c.create_text(
                nx, ny,
                text=txt_lbl,
                font=("Segoe UI", 7, "bold" if is_active else "normal"),
                fill=txt_col,
                justify="center",
            )


class TrafficLogScreen(ttk.Frame):
    """Màn 3: Bảng hàm chuyển trạng thái DFA δ(q, σ), Step thủ công và Nhật ký sự kiện chi tiết."""

    def __init__(self, parent, controller, shared_tl: Optional[TrafficLightController] = None):
        super().__init__(parent)
        self.controller = controller
        self.tl = shared_tl if shared_tl else TrafficLightController()
        self._build_ui()
        self.bind("<Map>", lambda _e: self.refresh_all())
        self.refresh_all()

    def _build_ui(self):
        # Header
        header = tk.Frame(self, bg="#1e293b", padx=20, pady=12)
        header.pack(fill="x")

        tk.Label(
            header,
            text="MÀN 3: BẢNG CHUYỂN TRẠNG THÁI DFA & TRANSITION LOG",
            font=("Segoe UI", 12, "bold"),
            fg="#f8fafc",
            bg="#1e293b",
        ).pack(side="left")

        btn_go_sim = tk.Button(
            header,
            text="← Màn 2: Mô phỏng",
            font=("Segoe UI", 9, "bold"),
            bg="#3b82f6",
            fg="#ffffff",
            relief="flat",
            cursor="hand2",
            padx=10,
            pady=4,
            command=lambda: self.controller.show_screen(1),
        )
        btn_go_sim.pack(side="right")

        body = tk.Frame(self, bg="#f8fafc", padx=15, pady=12)
        body.pack(fill="both", expand=True)

        # 1. Hàng trên: Trái (Định nghĩa 5-tuple), Phải (Ma trận hàm chuyển δ)
        top_row = tk.Frame(body, bg="#f8fafc")
        top_row.pack(fill="x", pady=(0, 10))
        top_row.columnconfigure(0, weight=2)
        top_row.columnconfigure(1, weight=3)

        math_card = tk.LabelFrame(
            top_row,
            text="  1. ĐỊNH NGHĨA HÌNH THỨC DFA  ",
            font=("Segoe UI", 10, "bold"),
            fg="#0f172a",
            bg="#ffffff",
            padx=12,
            pady=8,
            relief="solid",
            bd=1,
        )
        math_card.grid(row=0, column=0, sticky="nsew", padx=(0, 8))

        formula_text = (
            "M = (Q, Σ, δ, q₀, F)\n"
            "• Q = {NS_GREEN, NS_YELLOW, EW_GREEN,\n"
            "       EW_YELLOW, EMERGENCY_ALL_RED}\n"
            "• Σ = {TIMEOUT, MANUAL_NEXT,\n"
            "       EMERGENCY_ON, EMERGENCY_OFF, RESET}\n"
            "• q₀ = NS_GREEN (Pha khởi đầu)\n"
            "• F = {NS_GREEN, EW_GREEN} (Pha thông xe)"
        )
        tk.Label(
            math_card,
            text=formula_text,
            font=("Consolas", 8),
            fg="#1e293b",
            bg="#f8fafc",
            justify="left",
            anchor="w",
            padx=8,
            pady=6,
        ).pack(fill="both", expand=True)

        self.lbl_active_badge = tk.Label(
            math_card,
            text="Trạng thái hiện tại: NS_GREEN",
            font=("Segoe UI", 9, "bold"),
            fg="#1d4ed8",
            bg="#dbeafe",
            padx=8,
            pady=4,
        )
        self.lbl_active_badge.pack(fill="x", pady=(6, 0))

        # Bảng hàm chuyển δ(q, σ)
        table_card = tk.LabelFrame(
            top_row,
            text="  2. BẢNG HÀM CHUYỂN TRẠNG THÁI δ(q, σ)  ",
            font=("Segoe UI", 10, "bold"),
            fg="#0f172a",
            bg="#ffffff",
            padx=10,
            pady=8,
            relief="solid",
            bd=1,
        )
        table_card.grid(row=0, column=1, sticky="nsew")

        t_cols = ("state", "TIMEOUT", "MANUAL_NEXT", "EMERGENCY_ON", "EMERGENCY_OFF", "RESET")
        self.delta_tree = ttk.Treeview(table_card, columns=t_cols, show="headings", height=5)
        self.delta_tree.heading("state", text="Trạng thái q")
        self.delta_tree.heading("TIMEOUT", text="TIMEOUT")
        self.delta_tree.heading("MANUAL_NEXT", text="MANUAL_NEXT")
        self.delta_tree.heading("EMERGENCY_ON", text="EM_ON")
        self.delta_tree.heading("EMERGENCY_OFF", text="EM_OFF")
        self.delta_tree.heading("RESET", text="RESET")

        self.delta_tree.column("state", width=130, anchor="w")
        for col in t_cols[1:]:
            self.delta_tree.column(col, width=95, anchor="center")

        self.delta_tree.tag_configure("active_row", background="#dbeafe", foreground="#1e3a8a")
        self.delta_tree.tag_configure("em_active_row", background="#fee2e2", foreground="#991b1b")
        self.delta_tree.pack(fill="both", expand=True)

        # 2. Thanh điều khiển kích hoạt Input thủ công
        action_card = tk.Frame(body, bg="#ffffff", padx=12, pady=8, relief="solid", bd=1)
        action_card.pack(fill="x", pady=(0, 10))

        tk.Label(action_card, text="Kích hoạt sự kiện vào (σ):", font=("Segoe UI", 9, "bold"), bg="#ffffff").pack(side="left", padx=(0, 8))

        btn_specs = [
            ("TIMEOUT", "#2563eb", lambda: self._send_input("TIMEOUT")),
            ("MANUAL_NEXT", "#0284c7", lambda: self._send_input("MANUAL_NEXT")),
            ("🚨 EMERGENCY_ON", "#ef4444", lambda: self._send_input("EMERGENCY_ON")),
            ("EMERGENCY_OFF", "#10b981", lambda: self._send_input("EMERGENCY_OFF")),
            ("⟲ RESET", "#475569", lambda: self._send_input("RESET")),
        ]
        for txt, col, cmd in btn_specs:
            tk.Button(
                action_card,
                text=txt,
                font=("Segoe UI", 8, "bold"),
                bg=col,
                fg="#ffffff",
                relief="flat",
                cursor="hand2",
                padx=9,
                pady=4,
                command=cmd,
            ).pack(side="left", padx=3)

        tk.Button(
            action_card,
            text="Xóa Log",
            font=("Segoe UI", 8),
            bg="#f1f5f9",
            fg="#0f172a",
            relief="flat",
            cursor="hand2",
            padx=10,
            pady=4,
            command=self._on_clear_log,
        ).pack(side="right")

        # 3. Bảng Log Treeview
        log_card = tk.LabelFrame(
            body,
            text="  3. NHẬT KÝ CHUYỂN TRẠNG THÁI (TRANSITION LOG)  ",
            font=("Segoe UI", 10, "bold"),
            fg="#0f172a",
            bg="#ffffff",
            padx=10,
            pady=8,
            relief="solid",
            bd=1,
        )
        log_card.pack(fill="both", expand=True)

        cols = ("step", "prev", "input", "next", "time", "note")
        self.tree = ttk.Treeview(log_card, columns=cols, show="headings", height=9)
        self.tree.heading("step", text="Bước (#)")
        self.tree.heading("prev", text="Trạng thái trước (q_prev)")
        self.tree.heading("input", text="Sự kiện vào (σ)")
        self.tree.heading("next", text="Trạng thái sau (q_next)")
        self.tree.heading("time", text="Thời gian (s)")
        self.tree.heading("note", text="Chi tiết hàm chuyển δ")

        self.tree.column("step", width=60, anchor="center")
        self.tree.column("prev", width=140, anchor="center")
        self.tree.column("input", width=120, anchor="center")
        self.tree.column("next", width=140, anchor="center")
        self.tree.column("time", width=80, anchor="center")
        self.tree.column("note", width=260, anchor="w")

        self.tree.tag_configure("emergency", background="#fef2f2", foreground="#b91c1c")

        tree_scroll = ttk.Scrollbar(log_card, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=tree_scroll.set)

        self.tree.pack(side="left", fill="both", expand=True)
        tree_scroll.pack(side="right", fill="y")

    def _send_input(self, symbol: str):
        self.tl.trigger_input(symbol)
        self.refresh_all()

    def _on_clear_log(self):
        self.tl.clear_log()
        self.refresh_log()

    def refresh_all(self):
        self.refresh_delta_table()
        self.refresh_log()

    def refresh_delta_table(self):
        curr = self.tl.current_state
        if curr == "EMERGENCY_ALL_RED":
            self.lbl_active_badge.config(
                text=f"Trạng thái hiện tại: {curr} (KHẨN CẤP)",
                fg="#b91c1c",
                bg="#fee2e2",
            )
        else:
            self.lbl_active_badge.config(
                text=f"Trạng thái hiện tại: {curr} ({self.tl.time_left}s)",
                fg="#1d4ed8",
                bg="#dbeafe",
            )

        for item in self.delta_tree.get_children():
            self.delta_tree.delete(item)

        for row in self.tl.get_transition_table():
            st = row["state"]
            prefix = "→ " if row["is_start"] else "  "
            suffix = " *" if row["is_accept"] else ""
            tr = row["transitions"]
            tags = ()
            if st == curr:
                tags = ("em_active_row",) if st == "EMERGENCY_ALL_RED" else ("active_row",)

            self.delta_tree.insert(
                "",
                "end",
                values=(
                    f"{prefix}{st}{suffix}",
                    tr["TIMEOUT"],
                    tr["MANUAL_NEXT"],
                    tr["EMERGENCY_ON"],
                    tr["EMERGENCY_OFF"],
                    tr["RESET"],
                ),
                tags=tags,
            )

    def refresh_log(self):
        for item in self.tree.get_children():
            self.tree.delete(item)

        for entry in self.tl.log:
            tags = ("emergency",) if entry.get("next_state") == "EMERGENCY_ALL_RED" else ()
            self.tree.insert(
                "",
                "end",
                values=(
                    entry.get("step", ""),
                    entry.get("prev_state", ""),
                    entry.get("input_event", ""),
                    entry.get("next_state", ""),
                    entry.get("time_left", ""),
                    entry.get("note", ""),
                ),
                tags=tags,
            )
        children = self.tree.get_children()
        if children:
            self.tree.see(children[-1])
