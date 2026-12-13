"""FastAPI REST API tách biệt cho backend Máy bán hàng tự động (Mealy Machine)."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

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
    price: int
    stock: int
    enabled: bool = True


class ConfigUpdateRequest(BaseModel):
    max_balance: int
    denominations: list[int]
    products: list[ProductConfigPayload]


class RestockRequest(BaseModel):
    code: str
    amount: int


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
        return vm.get_state()

    @app.post("/api/step")
    def step(payload: StepRequest) -> dict[str, Any]:
        try:
            step_result = vm.step(payload.symbol)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {"step_result": step_result, "state": vm.get_state()}

    @app.post("/api/run-sequence")
    def run_sequence(payload: RunSequenceRequest) -> dict[str, Any]:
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
        return vm.reset(factory_reset=payload.factory_reset)

    @app.post("/api/clear-log")
    def clear_log() -> dict[str, Any]:
        return vm.clear_log()

    @app.get("/api/table")
    def get_table() -> dict[str, Any]:
        return vm.get_table()

    @app.put("/api/config")
    def update_config(payload: ConfigUpdateRequest) -> dict[str, Any]:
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
        try:
            return vm.restock(code=payload.code, amount=payload.amount)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/api/scenarios")
    def list_scenarios() -> dict[str, Any]:
        return {"scenarios": vm.list_scenarios()}

    @app.post("/api/scenarios/{scenario_id}/load")
    def load_scenario(scenario_id: str) -> dict[str, Any]:
        try:
            return vm.load_scenario(scenario_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    return app


app = create_app()
