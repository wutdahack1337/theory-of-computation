"""Bộ máy Mealy Machine thuần Python gồm 6 thành phần: M = (Q, Sigma, Omega, delta, lambda, q0)."""

from __future__ import annotations

from dataclasses import dataclass
from itertools import product
from typing import Any


@dataclass(frozen=True)
class MealyOutput:
    """Đối tượng đầu ra có cấu trúc do hàm xuất lambda(q, sigma) sinh ra."""

    ma: str
    thong_bao: str
    san_pham_da_nha: str | None = None
    tien_hoan_lai: int = 0
    xu_bi_tu_choi: int = 0
    tien_con_thieu: int = 0
    so_du_con_lai: int = 0

    def to_dict(self) -> dict[str, Any]:
        """Chuyển thông tin đầu ra thành từ điển JSON chuẩn để trả về API."""
        return {
            "code": self.ma,
            "message": self.thong_bao,
            "dispensed_product": self.san_pham_da_nha,
            "refunded_amount": self.tien_hoan_lai,
            "rejected_coin": self.xu_bi_tu_choi,
            "missing_amount": self.tien_con_thieu,
            "remaining_balance": self.so_du_con_lai,
        }


@dataclass(frozen=True)
class StepResult:
    """Kết quả một bước chuyển trạng thái (q_trước, sigma) -> (q_sau, omega)."""

    trang_thai_truoc: str
    ky_hieu: str
    trang_thai_sau: str
    dau_ra: MealyOutput

    def to_dict(self) -> dict[str, Any]:
        """Chuyển kết quả bước chạy và đầu ra lồng bên trong thành từ điển JSON."""
        return {
            "prev_state": self.trang_thai_truoc,
            "symbol": self.ky_hieu,
            "next_state": self.trang_thai_sau,
            "output": self.dau_ra.to_dict(),
        }


class MealyMachine:
    """Mealy Machine tất định đầy đủ M = (Q, Sigma, Omega, delta, lambda, q0)."""

    def __init__(
        self,
        tap_trang_thai: list[str],
        bang_chu_cai_vao: list[str],
        bang_chu_cai_ra: set[str],
        ham_chuyen: dict[tuple[str, str], str],
        ham_xuat: dict[tuple[str, str], MealyOutput],
        trang_thai_dau: str,
    ) -> None:
        """Khởi tạo Mealy Machine và kiểm tra tính đầy đủ, tính đóng của hàm chuyển delta và hàm xuất lambda."""
        if not tap_trang_thai or len(set(tap_trang_thai)) != len(tap_trang_thai):
            raise ValueError("Tập trạng thái Q không được rỗng hoặc trùng lặp.")
        if not bang_chu_cai_vao or len(set(bang_chu_cai_vao)) != len(bang_chu_cai_vao):
            raise ValueError("Bảng chữ cái vào Sigma không được rỗng hoặc trùng lặp.")

        tap_trang_thai_set = set(tap_trang_thai)
        if trang_thai_dau not in tap_trang_thai_set:
            raise ValueError(f"Trạng thái đầu q0={trang_thai_dau!r} không thuộc Q.")

        for trang_thai, ky_hieu in product(tap_trang_thai, bang_chu_cai_vao):
            cap_khoa = (trang_thai, ky_hieu)
            if cap_khoa not in ham_chuyen:
                raise ValueError(f"Thiếu hàm chuyển delta({trang_thai}, {ky_hieu}).")
            if cap_khoa not in ham_xuat:
                raise ValueError(f"Thiếu hàm xuất lambda({trang_thai}, {ky_hieu}).")
            trang_thai_dich = ham_chuyen[cap_khoa]
            if trang_thai_dich not in tap_trang_thai_set:
                raise ValueError(f"Trạng thái đích {trang_thai_dich!r} không thuộc Q.")
            dau_ra = ham_xuat[cap_khoa]
            if not isinstance(dau_ra, MealyOutput) or dau_ra.ma not in bang_chu_cai_ra:
                raise ValueError(f"Mã đầu ra {getattr(dau_ra, 'ma', dau_ra)!r} không thuộc Omega.")

        self.tap_trang_thai = list(tap_trang_thai)
        self.bang_chu_cai_vao = list(bang_chu_cai_vao)
        self.bang_chu_cai_ra = set(bang_chu_cai_ra)
        self.ham_chuyen = dict(ham_chuyen)
        self.ham_xuat = dict(ham_xuat)
        self.trang_thai_dau = trang_thai_dau
        self.trang_thai_hien_tai = trang_thai_dau

        self._tap_trang_thai_set = tap_trang_thai_set
        self._bang_chu_cai_set = set(bang_chu_cai_vao)

    def step(self, ky_hieu: str) -> StepResult:
        """Thực thi một bước chuyển từ trạng thái hiện tại và cập nhật trạng thái mới."""
        if ky_hieu not in self._bang_chu_cai_set:
            raise ValueError(f"Ký hiệu đầu vào không hợp lệ: {ky_hieu!r}.")
        trang_thai_truoc = self.trang_thai_hien_tai
        trang_thai_sau = self.ham_chuyen[(trang_thai_truoc, ky_hieu)]
        dau_ra = self.ham_xuat[(trang_thai_truoc, ky_hieu)]
        self.trang_thai_hien_tai = trang_thai_sau
        return StepResult(
            trang_thai_truoc=trang_thai_truoc,
            ky_hieu=ky_hieu,
            trang_thai_sau=trang_thai_sau,
            dau_ra=dau_ra,
        )

    def simulate(
        self, danh_sach_ky_hieu: list[str], trang_thai_bat_dau: str | None = None
    ) -> list[StepResult]:
        """Mô phỏng thuần túy một chuỗi đầu vào mà không làm thay đổi trạng thái hiện tại."""
        trang_thai = self.trang_thai_hien_tai if trang_thai_bat_dau is None else trang_thai_bat_dau
        if trang_thai not in self._tap_trang_thai_set:
            raise ValueError(f"Trạng thái bắt đầu không hợp lệ: {trang_thai!r}.")
        for ky_hieu in danh_sach_ky_hieu:
            if ky_hieu not in self._bang_chu_cai_set:
                raise ValueError(f"Ký hiệu đầu vào không hợp lệ: {ky_hieu!r}.")

        chuoi_buoc: list[StepResult] = []
        for ky_hieu in danh_sach_ky_hieu:
            trang_thai_sau = self.ham_chuyen[(trang_thai, ky_hieu)]
            dau_ra = self.ham_xuat[(trang_thai, ky_hieu)]
            chuoi_buoc.append(
                StepResult(
                    trang_thai_truoc=trang_thai,
                    ky_hieu=ky_hieu,
                    trang_thai_sau=trang_thai_sau,
                    dau_ra=dau_ra,
                )
            )
            trang_thai = trang_thai_sau
        return chuoi_buoc

    def reset(self, trang_thai_dich: str | None = None) -> str:
        """Đưa máy về trạng thái đầu q0 hoặc một trạng thái hợp lệ chỉ định."""
        trang_thai_muc_tieu = self.trang_thai_dau if trang_thai_dich is None else trang_thai_dich
        if trang_thai_muc_tieu not in self._tap_trang_thai_set:
            raise ValueError(f"Trạng thái reset không hợp lệ: {trang_thai_muc_tieu!r}.")
        self.trang_thai_hien_tai = trang_thai_muc_tieu
        return self.trang_thai_hien_tai

    def transition_table(self) -> list[dict[str, Any]]:
        """Xuất bảng hàm chuyển delta và hàm xuất lambda theo thứ tự trạng thái."""
        danh_sach_dong: list[dict[str, Any]] = []
        for trang_thai in self.tap_trang_thai:
            cac_o = {
                ky_hieu: {
                    "next_state": self.ham_chuyen[(trang_thai, ky_hieu)],
                    "output": self.ham_xuat[(trang_thai, ky_hieu)].to_dict(),
                }
                for ky_hieu in self.bang_chu_cai_vao
            }
            danh_sach_dong.append(
                {
                    "state": trang_thai,
                    "is_start": trang_thai == self.trang_thai_dau,
                    "is_current": trang_thai == self.trang_thai_hien_tai,
                    "cells": cac_o,
                }
            )
        return danh_sach_dong
