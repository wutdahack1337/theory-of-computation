"""Pure 6-tuple Mealy Machine engine: M = (Q, Sigma, Omega, delta, lambda, q0)."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from itertools import product
from typing import Any


@dataclass(frozen=True)
class MealyOutput:
    """Structured output symbol produced by lambda(q, sigma)."""

    code: str
    message: str
    dispensed_product: str | None = None
    refunded_amount: int = 0
    rejected_coin: int = 0
    missing_amount: int = 0
    remaining_balance: int = 0

    def to_dict(self) -> dict[str, Any]:
        """Serialize output fields to a plain JSON-safe dictionary."""
        return asdict(self)


@dataclass(frozen=True)
class StepResult:
    """Single Mealy transition record (q_prev, sigma) -> (q_next, omega)."""

    prev_state: str
    symbol: str
    next_state: str
    output: MealyOutput

    def to_dict(self) -> dict[str, Any]:
        """Serialize step transition and nested output."""
        return {
            "prev_state": self.prev_state,
            "symbol": self.symbol,
            "next_state": self.next_state,
            "output": self.output.to_dict(),
        }


class MealyMachine:
    """Deterministic complete Mealy Machine M = (Q, Sigma, Omega, delta, lambda, q0)."""

    def __init__(
        self,
        states: list[str],
        input_alphabet: list[str],
        output_alphabet: set[str],
        transitions: dict[tuple[str, str], str],
        outputs: dict[tuple[str, str], MealyOutput],
        initial_state: str,
    ) -> None:
        if not states or len(set(states)) != len(states):
            raise ValueError("Tập trạng thái Q không được rỗng hoặc trùng lặp.")
        if not input_alphabet or len(set(input_alphabet)) != len(input_alphabet):
            raise ValueError("Bảng chữ cái vào Sigma không được rỗng hoặc trùng lặp.")

        states_set = set(states)
        if initial_state not in states_set:
            raise ValueError(f"Trạng thái đầu q0={initial_state!r} không thuộc Q.")

        for state, symbol in product(states, input_alphabet):
            key = (state, symbol)
            if key not in transitions:
                raise ValueError(f"Thiếu hàm chuyển delta({state}, {symbol}).")
            if key not in outputs:
                raise ValueError(f"Thiếu hàm xuất lambda({state}, {symbol}).")
            next_state = transitions[key]
            if next_state not in states_set:
                raise ValueError(f"Trạng thái đích {next_state!r} không thuộc Q.")
            out = outputs[key]
            if not isinstance(out, MealyOutput) or out.code not in output_alphabet:
                raise ValueError(f"Mã đầu ra {getattr(out, 'code', out)!r} không thuộc Omega.")

        self.states = list(states)
        self.input_alphabet = list(input_alphabet)
        self.output_alphabet = set(output_alphabet)
        self.transitions = dict(transitions)
        self.outputs = dict(outputs)
        self.initial_state = initial_state
        self.current_state = initial_state

        self._states_set = states_set
        self._alphabet_set = set(input_alphabet)

    def step(self, symbol: str) -> StepResult:
        """Execute one transition from current_state and advance current_state."""
        if symbol not in self._alphabet_set:
            raise ValueError(f"Ký hiệu đầu vào không hợp lệ: {symbol!r}.")
        prev_state = self.current_state
        next_state = self.transitions[(prev_state, symbol)]
        output = self.outputs[(prev_state, symbol)]
        self.current_state = next_state
        return StepResult(
            prev_state=prev_state,
            symbol=symbol,
            next_state=next_state,
            output=output,
        )

    def simulate(self, symbols: list[str], start_state: str | None = None) -> list[StepResult]:
        """Run a pure trace without mutating self.current_state - for unit test."""
        state = self.current_state if start_state is None else start_state
        if state not in self._states_set:
            raise ValueError(f"Trạng thái bắt đầu không hợp lệ: {state!r}.")
        for symbol in symbols:
            if symbol not in self._alphabet_set:
                raise ValueError(f"Ký hiệu đầu vào không hợp lệ: {symbol!r}.")

        trace: list[StepResult] = []
        for symbol in symbols:
            next_state = self.transitions[(state, symbol)]
            output = self.outputs[(state, symbol)]
            trace.append(
                StepResult(
                    prev_state=state,
                    symbol=symbol,
                    next_state=next_state,
                    output=output,
                )
            )
            state = next_state
        return trace

    def reset(self, state: str | None = None) -> str:
        """Reset current_state to initial_state or a validated target state."""
        target = self.initial_state if state is None else state
        if target not in self._states_set:
            raise ValueError(f"Trạng thái reset không hợp lệ: {target!r}.")
        self.current_state = target
        return self.current_state

    def transition_table(self) -> list[dict[str, Any]]:
        """Export ordered delta/lambda rows for UI table and graph rendering."""
        rows: list[dict[str, Any]] = []
        for state in self.states:
            cells = {
                symbol: {
                    "next_state": self.transitions[(state, symbol)],
                    "output": self.outputs[(state, symbol)].to_dict(),
                }
                for symbol in self.input_alphabet
            }
            rows.append(
                {
                    "state": state,
                    "is_start": state == self.initial_state,
                    "is_current": state == self.current_state,
                    "cells": cells,
                }
            )
        return rows
