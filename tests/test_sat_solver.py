"""DPLL correctness, interruption, statistics, and real recorder integration."""

import itertools
import random
from concurrent.futures import ThreadPoolExecutor

import pytest

from griductive.benchmark.runner import QueryRecorder
from griductive.benchmark.variants.iterative_dpll import IterativeDPLL
from griductive.sat import solver as solver_module
from griductive.sat.models import CNF, SATOutcome, validate_sat_result
from griductive.sat.solver import StudentDPLL

BRANCHING_FORMULAS = (
    CNF(5, ((1, 2), (1, -2), (-1, -2))),
    CNF(2, ((1, 2), (1, -2), (-1, 2), (-1, -2))),
)


def solve_checked(cnf, *, assumptions=(), solver_type=StudentDPLL, **options):
    """Validate every public result, including its model and assumptions."""
    result = solver_type().solve(cnf, assumptions=assumptions, **options)
    validate_sat_result(cnf, result, assumptions)
    return result


def counters(result):
    """Extract deterministic work counters without comparing elapsed time."""
    stats = result.stats
    return stats.decisions, stats.propagations, stats.backtracks


def has_model(cnf, assumptions):
    """Exhaustively check small formulas independently of DPLL."""
    clauses = cnf.clauses + tuple((literal,) for literal in assumptions)
    return any(
        all(
            any(values[abs(literal) - 1] == (literal > 0) for literal in clause)
            for clause in clauses
        )
        for values in itertools.product((False, True), repeat=cnf.variable_count)
    )


class FakeClock:
    """Advance only when the test requests it, without sleeping."""

    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now

    def advance(self):
        self.now += 1.0
        return False


@pytest.mark.parametrize(
    ("cnf", "assignment"),
    [
        (CNF(0, ()), ()),
        (CNF(3, ()), (False, False, False)),
        (CNF(2, ((1,),)), (True, False)),
        (CNF(3, ((1,), (-1, 2), (-2, 3))), (True, True, True)),
        (CNF(1, ((1, 1),)), (True,)),
        (CNF(2, ((1, -1), (2, -2))), (False, False)),
        (CNF(2, ((1, 2), (1, -2))), (True, False)),
        (CNF(2, ((1, 2), (1, -2), (-1, -2))), (True, False)),
    ],
)
def test_sat_models_are_complete_and_deterministic(cnf, assignment):
    result = solve_checked(cnf)
    assert result.outcome == SATOutcome.SAT
    assert result.assignment == assignment


@pytest.mark.parametrize(
    "cnf",
    [
        CNF(0, ((),)),
        CNF(2, ((1,), ())),
        CNF(1, ((1,), (-1,))),
        CNF(3, ((1,), (-1, 2), (-2, 3), (-3,))),
        CNF(2, ((1, 2), (1, -2), (-1, 2), (-1, -2))),
    ],
)
def test_unsat_covers_root_conflicts_and_failed_branches(cnf):
    result = solve_checked(cnf)
    assert result.outcome == SATOutcome.UNSAT
    assert result.assignment is None


@pytest.mark.parametrize(
    ("cnf", "assumptions", "expected"),
    [
        (CNF(3, ()), (), (0, 0, 0)),
        (CNF(2, ((1, -1),)), (), (0, 0, 0)),
        (CNF(2, ((1, 1), (1,))), (), (0, 1, 0)),
        (CNF(3, ((1,), (-1, 2), (-2, 3))), (), (0, 3, 0)),
        (CNF(1, ((1,), (-1,))), (), (0, 1, 0)),
        (CNF(2, ()), (2, 2), (0, 1, 0)),
        (CNF(2, ((1,),)), (1, 2, 2), (0, 2, 0)),
        (CNF(2, ()), (2, -2), (0, 1, 0)),
        (CNF(2, ((1, 2), (1, -2))), (), (2, 1, 1)),
        (CNF(2, ((1, 2), (1, -2), (-1, -2))), (), (2, 2, 1)),
        (CNF(2, ((1, 2), (1, -2), (-1, 2), (-1, -2))), (), (2, 2, 2)),
        (CNF(3, ((3, 2), (3, -2))), (), (1, 1, 0)),
        (CNF(3, tuple(itertools.product((1, -1), (2, -2), (3, -3)))), (), (6, 4, 6)),
    ],
)
def test_counters_follow_the_shared_contract(cnf, assumptions, expected):
    assert counters(solve_checked(cnf, assumptions=assumptions)) == expected


def test_large_unit_chain_does_not_require_recursive_decisions():
    count = 100
    clauses = ((1,),) + tuple((-variable, variable + 1) for variable in range(1, count))
    result = solve_checked(CNF(count, clauses))
    assert result.outcome == SATOutcome.SAT
    assert result.assignment == (True,) * count
    assert counters(result) == (0, count, 0)


def test_many_unused_variables_are_completed_without_searching_them():
    result = solve_checked(CNF(2000, ((1,),)))
    assert result.outcome == SATOutcome.SAT
    assert result.assignment == (True,) + (False,) * 1999
    assert counters(result) == (0, 1, 0)


def test_deep_decision_chain_uses_no_python_recursion():
    decisions = 1_050
    # Independent pairs force one decision per pair with the current branch order.
    clauses = tuple((-variable, variable + 1) for variable in range(1, 2 * decisions, 2))
    cnf = CNF(2 * decisions, clauses)
    interrupted = solve_checked(cnf)
    assert interrupted.outcome == SATOutcome.RECURSION_LIMIT
    assert interrupted.assignment is None
    result = solve_checked(cnf, solver_type=IterativeDPLL)
    assert result.outcome == SATOutcome.SAT
    assert result.assignment == (False,) * (2 * decisions)
    assert counters(result) == (decisions, 0, 0)


@pytest.mark.parametrize("solver_type", [StudentDPLL, IterativeDPLL])
def test_assumptions_on_unused_variables_and_repeated_calls_are_isolated(solver_type):
    solver = solver_type()
    cnf = CNF(3, ((1,),))
    expected = [((), (True, False, False)), ((3,), (True, False, True)), ((-1,), None)]
    for assumptions, assignment in (*expected, *reversed(expected)):
        result = solver.solve(cnf, assumptions=assumptions)
        validate_sat_result(cnf, result, assumptions)
        assert result.assignment == assignment
        assert result.outcome == (SATOutcome.UNSAT if assignment is None else SATOutcome.SAT)
    assert cnf == CNF(3, ((1,),))


def test_input_order_and_duplicate_assumptions_are_preserved():
    cnf = CNF(3, ((2, 1, 2), (-2, 1), (3, -3)))
    assumptions = (2, 2, -3)
    original = cnf.clauses
    result = solve_checked(cnf, assumptions=assumptions)
    assert result.outcome == SATOutcome.SAT
    assert cnf.clauses is original
    assert cnf.clauses == ((2, 1, 2), (-2, 1), (3, -3))
    assert assumptions == (2, 2, -3)


@pytest.mark.parametrize("literal", [0, True, False, 1.0, "1", None, 3, -3])
def test_invalid_assumption_literals_raise_value_error(literal):
    with pytest.raises(ValueError, match="Assumptions"):
        StudentDPLL().solve(CNF(2, ()), assumptions=(literal,))


@pytest.mark.parametrize("assumptions", [None, [1], {1}, 1, "1"])
def test_assumptions_require_an_immutable_tuple(assumptions):
    with pytest.raises(ValueError, match="Assumptions"):
        StudentDPLL().solve(CNF(2, ()), assumptions=assumptions)


@pytest.mark.parametrize("timeout", [-1, -0.1, float("nan"), -float("inf"), True, "1"])
def test_invalid_timeouts_raise_value_error(timeout):
    with pytest.raises(ValueError, match="Timeout"):
        StudentDPLL().solve(CNF(0, ()), timeout_seconds=timeout)


@pytest.mark.parametrize("timeout", [None, 1, 1.0, float("inf")])
def test_valid_timeouts_allow_a_result(monkeypatch, timeout):
    monkeypatch.setattr(solver_module, "perf_counter", FakeClock())
    assert solve_checked(CNF(0, ()), timeout_seconds=timeout).outcome == SATOutcome.SAT


@pytest.mark.parametrize("cnf", [CNF(0, ()), CNF(1, ((1,),)), CNF(1, ((),))])
def test_zero_timeout_returns_no_model(monkeypatch, cnf):
    monkeypatch.setattr(solver_module, "perf_counter", FakeClock())
    result = solve_checked(cnf, timeout_seconds=0)
    assert result.outcome == SATOutcome.TIMEOUT
    assert result.assignment is None
    assert counters(result) == (0, 0, 0)


def count_cancellation_checks(cnf, solver_type=StudentDPLL):
    """Measure public cancellation checkpoints for prefix-interruption tests."""
    checks = 0

    def track():
        nonlocal checks
        checks += 1
        return False

    result = solve_checked(cnf, cancelled=track, solver_type=solver_type)
    return result, checks


@pytest.mark.parametrize("solver_type", [StudentDPLL, IterativeDPLL])
@pytest.mark.parametrize("fraction", [0, 0.25, 0.5, 0.75, 1])
@pytest.mark.parametrize("cnf", BRANCHING_FORMULAS, ids=["sat", "unsat"])
def test_cancellation_discards_partial_work_and_preserves_later_calls(cnf, fraction, solver_type):
    baseline, checkpoints = count_cancellation_checks(cnf, solver_type)
    cutoff = max(1, int(checkpoints * fraction))
    checks = 0

    def cancelled():
        nonlocal checks
        checks += 1
        return checks >= cutoff

    solver = solver_type()
    result = solver.solve(cnf, cancelled=cancelled)
    validate_sat_result(cnf, result)
    assert result.outcome == SATOutcome.CANCELLED
    assert all(
        actual <= total for actual, total in zip(counters(result), counters(baseline), strict=True)
    )
    assert counters(solver.solve(cnf)) == counters(baseline)


@pytest.mark.parametrize("solver_type", [StudentDPLL, IterativeDPLL])
@pytest.mark.parametrize("fraction", [0.25, 0.5, 0.75, 1])
@pytest.mark.parametrize("cnf", BRANCHING_FORMULAS, ids=["sat", "unsat"])
def test_deadlines_interrupt_work_without_sleeping(monkeypatch, cnf, fraction, solver_type):
    baseline, checkpoints = count_cancellation_checks(cnf, solver_type)
    cutoff = max(1, int(checkpoints * fraction))
    clock = FakeClock()
    monkeypatch.setattr(solver_module, "perf_counter", clock)
    result = solve_checked(
        cnf, timeout_seconds=cutoff, cancelled=clock.advance, solver_type=solver_type
    )
    assert result.outcome == SATOutcome.TIMEOUT
    assert result.assignment is None
    assert result.stats.runtime_seconds == cutoff
    assert all(
        actual <= total for actual, total in zip(counters(result), counters(baseline), strict=True)
    )


def test_runtime_includes_preparation_and_model_completion(monkeypatch):
    clock = FakeClock()
    monkeypatch.setattr(solver_module, "perf_counter", clock)
    result = solve_checked(CNF(10, ((1,),)), cancelled=clock.advance)
    assert result.outcome == SATOutcome.SAT
    assert result.stats.runtime_seconds == clock.now
    assert clock.now > 10


def test_cancellation_callback_errors_are_not_reported_as_unsat():
    def cancelled():
        raise RuntimeError("Cancellation callback failed.")

    with pytest.raises(RuntimeError, match="Cancellation callback failed"):
        StudentDPLL().solve(CNF(0, ()), cancelled=cancelled)


def test_cancellation_takes_priority_when_the_deadline_is_already_expired(monkeypatch):
    monkeypatch.setattr(solver_module, "perf_counter", FakeClock())
    result = solve_checked(CNF(0, ()), timeout_seconds=0, cancelled=lambda: True)
    assert result.outcome == SATOutcome.CANCELLED
    assert result.assignment is None
    assert counters(result) == (0, 0, 0)


@pytest.mark.parametrize("seed", range(20))
def test_seeded_formulas_and_assumptions_match_exhaustive_models(seed):
    rng = random.Random(seed)
    for _ in range(30):
        count = rng.randint(0, 5)
        literals = tuple(range(1, count + 1)) + tuple(range(-count, 0))
        clauses = tuple(
            tuple(rng.choices(literals, k=rng.randint(0, 4))) if literals else ()
            for _ in range(rng.randint(0, 8))
        )
        assumptions = tuple(rng.choices(literals, k=rng.randint(0, 4))) if literals else ()
        cnf = CNF(count, clauses)
        result = solve_checked(cnf, assumptions=assumptions)
        assert result.outcome == (
            SATOutcome.SAT if has_model(cnf, assumptions) else SATOutcome.UNSAT
        )


def test_all_two_variable_formulas_match_exhaustive_models():
    clauses = ((), (1,), (-1,), (2,), (-2,), (1, 2), (1, -2), (-1, 2), (-1, -2))
    for included in itertools.product((False, True), repeat=len(clauses)):
        cnf = CNF(2, tuple(clause for clause, keep in zip(clauses, included, strict=True) if keep))
        for assumptions in ((), (1,), (-1,), (2,), (-2,), (1, -1)):
            result = solve_checked(cnf, assumptions=assumptions)
            assert result.outcome == (
                SATOutcome.SAT if has_model(cnf, assumptions) else SATOutcome.UNSAT
            )
            iterative = solve_checked(cnf, assumptions=assumptions, solver_type=IterativeDPLL)
            assert (iterative.outcome, iterative.assignment, counters(iterative)) == (
                result.outcome,
                result.assignment,
                counters(result),
            )


def test_same_solver_supports_independent_concurrent_calls():
    solver = StudentDPLL()
    cnf = CNF(2, ((1, 2), (-1, 2)))
    assumptions = [(), (-2,), (1,), (-1,), (2, -2)] * 3
    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(lambda values: solver.solve(cnf, assumptions=values), assumptions))
    for values, result in zip(assumptions, results, strict=True):
        validate_sat_result(cnf, result, values)
        assert result.outcome == (SATOutcome.SAT if has_model(cnf, values) else SATOutcome.UNSAT)


def test_recorder_wraps_real_sat_unsat_and_repeated_queries():
    recorder = QueryRecorder()
    solver = recorder.wrap(StudentDPLL())
    cnf = CNF(2, ((1, 2), (-1, 2)))
    results = [solver.solve(cnf, assumptions=values) for values in ((), (-2,), ())]
    assert [result.outcome for result in results] == [
        SATOutcome.SAT,
        SATOutcome.UNSAT,
        SATOutcome.SAT,
    ]
    assert recorder.attempted_calls == 3
    assert recorder.results == results
    assert results[0].assignment == results[2].assignment
    assert counters(results[0]) == counters(results[2])


@pytest.mark.parametrize("outcome", [SATOutcome.CANCELLED, SATOutcome.TIMEOUT])
def test_recorder_preserves_interruption_outcomes(monkeypatch, outcome):
    monkeypatch.setattr(solver_module, "perf_counter", FakeClock())
    recorder = QueryRecorder()
    solver = recorder.wrap(StudentDPLL())
    options = (
        {"cancelled": lambda: True} if outcome == SATOutcome.CANCELLED else {"timeout_seconds": 0}
    )
    result = solver.solve(CNF(1, ((1,),)), **options)
    assert result.outcome == outcome
    assert result.assignment is None
    assert recorder.attempted_calls == 1
    assert recorder.results == [result]
