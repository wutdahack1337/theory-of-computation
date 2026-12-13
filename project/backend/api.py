"""FastAPI REST API tách biệt cho backend Máy bán hàng tự động (Mealy Machine)."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, StrictInt

from backend.vending import MachineConfig, ProductConfig, VendingMachine


class StepRequest(BaseModel):
    symbol: str


class RunSequenceRequest(BaseModel):
    symbols: list[str]
    reset_first: bool = True
    dry_run: bool = False


class ResetRequest(BaseModel):
    factory_reset: bool = False


class ProductConfigPayload(BaseModel):
    code: str
    name: str
    price: StrictInt
    stock: StrictInt
    enabled: bool = True


class ConfigUpdateRequest(BaseModel):
    max_balance: StrictInt
    denominations: list[StrictInt]
    products: list[ProductConfigPayload]


class RestockRequest(BaseModel):
    code: str
    amount: StrictInt


def create_app(machine: VendingMachine | None = None) -> FastAPI:
    """Khởi tạo ứng dụng FastAPI gắn với một thể hiện VendingMachine."""
    app = FastAPI(title="Vending Machine Mealy Automaton API", version="1.0.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    vm = VendingMachine() if machine is None else machine

    @app.get("/api/state")
    def get_state() -> dict[str, Any]:
        """Lấy toàn bộ trạng thái hiện tại của máy (số dư, tồn kho, kế toán, nhật ký và metadata Mealy)."""
        return vm.get_state()

    @app.post("/api/step")
    def step(payload: StepRequest) -> dict[str, Any]:
        """Thực thi 1 ký hiệu đầu vào (nạp tiền, mua hàng hoặc hoàn tiền) trên Mealy Machine."""
        try:
            step_result = vm.step(payload.symbol)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {"step_result": step_result, "state": vm.get_state()}

    @app.post("/api/run-sequence")
    def run_sequence(payload: RunSequenceRequest) -> dict[str, Any]:
        """Chạy hàng loạt một chuỗi ký hiệu đầu vào (hỗ trợ reset trước khi chạy và chế độ thử dry_run)."""
        try:
            return vm.run_sequence(
                symbols=payload.symbols,
                reset_first=payload.reset_first,
                dry_run=payload.dry_run,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/reset")
    def reset(payload: ResetRequest) -> dict[str, Any]:
        """Đưa máy về trạng thái đầu 0k và xóa thống kê phiên (giữ cấu hình đã lưu hoặc khôi phục mặc định)."""
        return vm.reset(factory_reset=payload.factory_reset)

    @app.post("/api/clear-log")
    def clear_log() -> dict[str, Any]:
        """Xóa nhật ký bước chạy hiển thị ở Tab 5 mà không làm đổi số dư hay tồn kho."""
        return vm.clear_log()

    @app.get("/api/table")
    def get_table() -> dict[str, Any]:
        """Lấy ma trận hàm chuyển delta và hàm xuất lambda phục vụ bảng (Tab 4) và đồ thị (Tab 5)."""
        return vm.get_table()

    @app.put("/api/config")
    def update_config(payload: ConfigUpdateRequest) -> dict[str, Any]:
        """Cập nhật cấu hình máy (hạn mức, mệnh giá, giá/tồn kho/bật-tắt sản phẩm) và sinh lại Mealy Machine."""
        cfg = MachineConfig(
            max_balance=payload.max_balance,
            denominations=payload.denominations,
            products=[
                ProductConfig(
                    code=p.code,
                    name=p.name,
                    price=p.price,
                    stock=p.stock,
                    enabled=p.enabled,
                )
                for p in payload.products
            ],
        )
        try:
            return vm.update_config(cfg)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/restock")
    def restock(payload: RestockRequest) -> dict[str, Any]:
        """Nạp thêm số lượng tồn kho cho 1 sản phẩm hoặc tất cả (ALL) giữa phiên mà không mất số dư."""
        try:
            return vm.restock(code=payload.code, amount=payload.amount)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/api/scenarios")
    def list_scenarios() -> dict[str, Any]:
        """Trả về danh sách 7 kịch bản minh họa dựng sẵn cho Tab 7."""
        return {"scenarios": vm.list_scenarios()}

    @app.post("/api/scenarios/{scenario_id}/load")
    def load_scenario(scenario_id: str) -> dict[str, Any]:
        """Nạp cấu hình chuẩn và tồn kho riêng của kịch bản đã chọn để chạy trực tiếp hoặc từng bước."""
        try:
            return vm.load_scenario(scenario_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    return app


app = create_app()
