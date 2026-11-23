"""Runnable acceptance specifications. Only the missing backend triggers a skip."""

import itertools
import random

import pytest

from griductive.sat.models import CNF, SATOutcome, validate_sat_result
from griductive.sat.solver import StudentDPLL

pytestmark = pytest.mark.handoff


@pytest.fixture
def solver():
    backend = StudentDPLL()
    if backend.solve(CNF(0, ())).outcome == SATOutcome.BACKEND_NOT_READY:
        pytest.skip("SAT TODO: StudentDPLL is not implemented.")
    return backend


def possible(cnf, assumptions):
    # Small test oracle only. This is not shipped as a solver backend.
    return any(
        all(
            any(values[abs(lit) - 1] == (lit > 0) for lit in clause)
            for clause in (*cnf.clauses, *((lit,) for lit in assumptions))
        )
        for values in itertools.product((False, True), repeat=cnf.variable_count)
    )


def test_declared_variables_and_temporary_assumptions(solver):
    cnf = CNF(3, ((1,),))
    original = cnf.clauses
    for assumptions in ((-2,), (2,), (-1,), (), (2, -2)):
        result = solver.solve(cnf, assumptions=assumptions)
        assert result.outcome == (
            SATOutcome.SAT if possible(cnf, assumptions) else SATOutcome.UNSAT
        )
        validate_sat_result(cnf, result, assumptions)
        assert cnf.clauses == original
    assert solver.solve(CNF(1, ((),))).outcome == SATOutcome.UNSAT


@pytest.mark.parametrize("seed", range(10))
def test_small_formulas_match_exhaustive_truth_tables(solver, seed):
    rng = random.Random(seed)
    for _ in range(12):
        count = rng.randint(1, 4)
        literals = tuple(range(1, count + 1)) + tuple(range(-count, 0))
        cnf = CNF(
            count,
            tuple(
                tuple(rng.choice(literals) for _ in range(rng.randint(0, 3)))
                for _ in range(rng.randint(0, 6))
            ),
        )
        result = solver.solve(cnf)
        assert result.outcome == (SATOutcome.SAT if possible(cnf, ()) else SATOutcome.UNSAT)
        validate_sat_result(cnf, result)


def test_cancel_and_determinism(solver):
    cnf = CNF(3, ((1, 2), (-1, 3), (-3, -2)))
    one, two = solver.solve(cnf), solver.solve(cnf)
    assert one.assignment == two.assignment
    assert (one.stats.decisions, one.stats.propagations, one.stats.backtracks) == (
        two.stats.decisions,
        two.stats.propagations,
        two.stats.backtracks,
    )
    assert solver.solve(cnf, cancelled=lambda: True).outcome == SATOutcome.CANCELLED
