"""Kiểm thử đơn vị và kiểm thử tính chất cho bộ máy Mealy thuần Python."""

import random
import pytest
from backend.mealy import MealyMachine, MealyOutput, StepResult


def _tao_may_mealy_mau() -> MealyMachine:
    """Tạo máy Mealy mẫu 3 trạng thái để dùng cho các ca kiểm thử đơn vị."""
    tap_trang_thai = ["0k", "5k", "10k"]
    bang_chu_cai = ["COIN_5K", "BUY_5K", "REFUND"]
    bang_chu_cai_ra = {"ACCEPTED", "DISPENSE", "INSUFFICIENT", "REFUNDED", "NOOP"}
    ham_chuyen = {
        ("0k", "COIN_5K"): "5k", ("0k", "BUY_5K"): "0k", ("0k", "REFUND"): "0k",
        ("5k", "COIN_5K"): "10k", ("5k", "BUY_5K"): "0k", ("5k", "REFUND"): "0k",
        ("10k", "COIN_5K"): "10k", ("10k", "BUY_5K"): "5k", ("10k", "REFUND"): "0k",
    }
    ham_xuat = {
        ("0k", "COIN_5K"): MealyOutput("ACCEPTED", "+5k"),
        ("0k", "BUY_5K"): MealyOutput("INSUFFICIENT", "Thiếu 5k", tien_con_thieu=5000),
        ("0k", "REFUND"): MealyOutput("NOOP", "0k"),
        ("5k", "COIN_5K"): MealyOutput("ACCEPTED", "+5k"),
        ("5k", "BUY_5K"): MealyOutput("DISPENSE", "Nhả hàng", san_pham_da_nha="WATER", so_du_con_lai=0),
        ("5k", "REFUND"): MealyOutput("REFUNDED", "Hoàn 5k", tien_hoan_lai=5000),
        ("10k", "COIN_5K"): MealyOutput("NOOP", "Đạt trần", xu_bi_tu_choi=5000),
        ("10k", "BUY_5K"): MealyOutput("DISPENSE", "Nhả hàng", san_pham_da_nha="WATER", so_du_con_lai=5000),
        ("10k", "REFUND"): MealyOutput("REFUNDED", "Hoàn 10k", tien_hoan_lai=10000),
    }
    return MealyMachine(tap_trang_thai, bang_chu_cai, bang_chu_cai_ra, ham_chuyen, ham_xuat, "0k")


def test_mealy_validates_totality_closure_and_initial_state():
    """Đảm bảo MealyMachine từ chối hàm thiếu cặp, đích ngoài Q, mã ngoài Omega hoặc q0 sai."""
    may = _tao_may_mealy_mau()
    ham_chuyen_thieu = dict(may.ham_chuyen)
    del ham_chuyen_thieu[("10k", "REFUND")]
    with pytest.raises(ValueError):
        MealyMachine(may.tap_trang_thai, may.bang_chu_cai_vao, may.bang_chu_cai_ra, ham_chuyen_thieu, may.ham_xuat, "0k")

    ham_chuyen_sai_dich = {**may.ham_chuyen, ("0k", "REFUND"): "99k"}
    with pytest.raises(ValueError):
        MealyMachine(may.tap_trang_thai, may.bang_chu_cai_vao, may.bang_chu_cai_ra, ham_chuyen_sai_dich, may.ham_xuat, "0k")

    ham_xuat_sai_ma = {**may.ham_xuat, ("0k", "REFUND"): MealyOutput("UNKNOWN", "lỗi")}
    with pytest.raises(ValueError):
        MealyMachine(may.tap_trang_thai, may.bang_chu_cai_vao, may.bang_chu_cai_ra, may.ham_chuyen, ham_xuat_sai_ma, "0k")

    with pytest.raises(ValueError):
        MealyMachine(may.tap_trang_thai, may.bang_chu_cai_vao, may.bang_chu_cai_ra, may.ham_chuyen, may.ham_xuat, "99k")


def test_mealy_step_reset_and_invalid_symbol_no_mutation():
    """Kiểm tra step, reset và đảm bảo ký hiệu lạ không làm thay đổi trạng thái."""
    may = _tao_may_mealy_mau()
    ket_qua = may.step("COIN_5K")
    assert isinstance(ket_qua, StepResult)
    assert ket_qua.trang_thai_truoc == "0k" and ket_qua.trang_thai_sau == "5k"
    assert may.trang_thai_hien_tai == "5k"

    with pytest.raises(ValueError):
        may.step("INVALID")
    assert may.trang_thai_hien_tai == "5k"

    assert may.reset() == "0k"
    assert may.trang_thai_hien_tai == "0k"


def test_mealy_simulate_is_pure_and_rejects_bad_sequence_upfront():
    """Kiểm tra simulate() không biến đổi trạng thái và từ chối chuỗi có ký hiệu lạ ngay từ đầu."""
    may = _tao_may_mealy_mau()
    may.step("COIN_5K")
    assert may.simulate([]) == []
    vet_chay = may.simulate(["COIN_5K", "BUY_5K"], trang_thai_bat_dau="0k")
    assert [buoc.trang_thai_sau for buoc in vet_chay] == ["5k", "0k"]
    assert may.trang_thai_hien_tai == "5k"

    with pytest.raises(ValueError):
        may.simulate(["COIN_5K", "BAD_SYM"])
    assert may.trang_thai_hien_tai == "5k"


def test_mealy_property_totality_closure_and_table_equivalence():
    """Property test: mọi bước chạy ngẫu nhiên phải khớp hoàn toàn với bảng chuyển trạng thái."""
    bo_sinh = random.Random(42)
    for _ in range(30):
        so_trang_thai = bo_sinh.randint(2, 6)
        so_ky_hieu = bo_sinh.randint(2, 5)
        tap_trang_thai = [f"q{i}" for i in range(so_trang_thai)]
        bang_chu_cai = [f"s{j}" for j in range(so_ky_hieu)]
        bang_chu_cai_ra = {"A", "B", "C"}
        ham_chuyen = {(q, s): bo_sinh.choice(tap_trang_thai) for q in tap_trang_thai for s in bang_chu_cai}
        ham_xuat = {
            (q, s): MealyOutput(bo_sinh.choice(sorted(bang_chu_cai_ra)), f"{q}-{s}")
            for q in tap_trang_thai
            for s in bang_chu_cai
        }
        may = MealyMachine(tap_trang_thai, bang_chu_cai, bang_chu_cai_ra, ham_chuyen, ham_xuat, tap_trang_thai[0])
        for _ in range(40):
            ky_hieu = bo_sinh.choice(bang_chu_cai)
            bang_truoc = {dong["state"]: dong["cells"] for dong in may.transition_table()}
            q_truoc = may.trang_thai_hien_tai
            ket_qua = may.step(ky_hieu)
            o_bang = bang_truoc[q_truoc][ky_hieu]
            assert ket_qua.trang_thai_sau == o_bang["next_state"]
            assert ket_qua.dau_ra.ma == o_bang["output"]["code"]
            assert may.trang_thai_hien_tai in tap_trang_thai
