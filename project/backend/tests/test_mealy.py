import random
import pytest
from backend.mealy import MealyMachine, MealyOutput, StepResult


def _make_sample_mealy() -> MealyMachine:
    states = ["0k", "5k", "10k"]
    alphabet = ["COIN_5K", "BUY_5K", "REFUND"]
    output_alphabet = {"ACCEPTED", "DISPENSE", "INSUFFICIENT", "REFUNDED", "NOOP"}
    transitions = {
        ("0k", "COIN_5K"): "5k", ("0k", "BUY_5K"): "0k", ("0k", "REFUND"): "0k",
        ("5k", "COIN_5K"): "10k", ("5k", "BUY_5K"): "0k", ("5k", "REFUND"): "0k",
        ("10k", "COIN_5K"): "10k", ("10k", "BUY_5K"): "5k", ("10k", "REFUND"): "0k",
    }
    outputs = {
        ("0k", "COIN_5K"): MealyOutput("ACCEPTED", "+5k"),
        ("0k", "BUY_5K"): MealyOutput("INSUFFICIENT", "Thieu 5k", missing_amount=5000),
        ("0k", "REFUND"): MealyOutput("NOOP", "0k"),
        ("5k", "COIN_5K"): MealyOutput("ACCEPTED", "+5k"),
        ("5k", "BUY_5K"): MealyOutput("DISPENSE", "Nha hang", dispensed_product="WATER", remaining_balance=0),
        ("5k", "REFUND"): MealyOutput("REFUNDED", "Hoan 5k", refunded_amount=5000),
        ("10k", "COIN_5K"): MealyOutput("NOOP", "Max", rejected_coin=5000),
        ("10k", "BUY_5K"): MealyOutput("DISPENSE", "Nha hang", dispensed_product="WATER", remaining_balance=5000),
        ("10k", "REFUND"): MealyOutput("REFUNDED", "Hoan 10k", refunded_amount=10000),
    }
    return MealyMachine(states, alphabet, output_alphabet, transitions, outputs, "0k")


def test_mealy_validates_totality_closure_and_initial_state():
    m = _make_sample_mealy()
    bad_transitions = dict(m.transitions)
    del bad_transitions[("10k", "REFUND")]
    with pytest.raises(ValueError):
        MealyMachine(m.states, m.input_alphabet, m.output_alphabet, bad_transitions, m.outputs, "0k")

    bad_target = {**m.transitions, ("0k", "REFUND"): "99k"}
    with pytest.raises(ValueError):
        MealyMachine(m.states, m.input_alphabet, m.output_alphabet, bad_target, m.outputs, "0k")

    bad_output = {**m.outputs, ("0k", "REFUND"): MealyOutput("UNKNOWN", "bad")}
    with pytest.raises(ValueError):
        MealyMachine(m.states, m.input_alphabet, m.output_alphabet, m.transitions, bad_output, "0k")

    with pytest.raises(ValueError):
        MealyMachine(m.states, m.input_alphabet, m.output_alphabet, m.transitions, m.outputs, "99k")


def test_mealy_step_reset_and_invalid_symbol_no_mutation():
    m = _make_sample_mealy()
    res = m.step("COIN_5K")
    assert isinstance(res, StepResult)
    assert res.prev_state == "0k" and res.next_state == "5k"
    assert m.current_state == "5k"

    with pytest.raises(ValueError):
        m.step("INVALID")
    assert m.current_state == "5k"

    assert m.reset() == "0k"
    assert m.current_state == "0k"


def test_mealy_simulate_is_pure_and_rejects_bad_sequence_upfront():
    m = _make_sample_mealy()
    m.step("COIN_5K")
    assert m.simulate([]) == []
    trace = m.simulate(["COIN_5K", "BUY_5K"], start_state="0k")
    assert [r.next_state for r in trace] == ["5k", "0k"]
    assert m.current_state == "5k"

    with pytest.raises(ValueError):
        m.simulate(["COIN_5K", "BAD_SYM"])
    assert m.current_state == "5k"


def test_mealy_property_totality_closure_and_table_equivalence():
    rng = random.Random(42)
    for trial in range(30):
        n_states = rng.randint(2, 6)
        n_syms = rng.randint(2, 5)
        states = [f"q{i}" for i in range(n_states)]
        alphabet = [f"s{j}" for j in range(n_syms)]
        out_alpha = {"A", "B", "C"}
        trans = {(q, s): rng.choice(states) for q in states for s in alphabet}
        outs = {(q, s): MealyOutput(rng.choice(sorted(out_alpha)), f"{q}-{s}") for q in states for s in alphabet}
        m = MealyMachine(states, alphabet, out_alpha, trans, outs, states[0])
        for _ in range(40):
            sym = rng.choice(alphabet)
            table_before = {row["state"]: row["cells"] for row in m.transition_table()}
            q_before = m.current_state
            step_res = m.step(sym)
            cell = table_before[q_before][sym]
            assert step_res.next_state == cell["next_state"]
            assert step_res.output.code == cell["output"]["code"]
            assert m.current_state in states
