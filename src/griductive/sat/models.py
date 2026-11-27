"""SAT-only values. This module does not import game or GUI code."""

from dataclasses import dataclass
from enum import StrEnum
from math import isfinite


@dataclass(frozen=True)
class CNF:
    variable_count: int
    clauses: tuple[tuple[int, ...], ...]

    def __post_init__(self) -> None:
        if type(self.variable_count) is not int or self.variable_count < 0:
            raise ValueError("Variable count must be a nonnegative integer.")
        if not isinstance(self.clauses, tuple) or any(
            not isinstance(clause, tuple) for clause in self.clauses
        ):
            raise ValueError("CNF clauses must be nested tuples.")
        for clause in self.clauses:
            if any(
                type(lit) is not int or not 1 <= abs(lit) <= self.variable_count for lit in clause
            ):
                raise ValueError("A literal must be a nonzero declared variable.")


class SATOutcome(StrEnum):
    SAT = "SAT"
    UNSAT = "UNSAT"
    TIMEOUT = "TIMEOUT"
    RECURSION_LIMIT = "RECURSION_LIMIT"
    CANCELLED = "CANCELLED"
    BACKEND_NOT_READY = "BACKEND_NOT_READY"


@dataclass(frozen=True)
class SolverStats:
    """Per call: branch choices, new unit assignments, and failed branch returns."""

    decisions: int = 0
    propagations: int = 0
    backtracks: int = 0
    runtime_seconds: float = 0.0


@dataclass(frozen=True)
class SATResult:
    outcome: SATOutcome
    assignment: tuple[bool, ...] | None = None
    stats: SolverStats = SolverStats()


def validate_sat_result(cnf: CNF, result: SATResult, assumptions: tuple[int, ...] = ()) -> None:
    """Check a backend result's shape and a returned SAT model, without solving."""
    for literal in assumptions:
        if type(literal) is not int or not 1 <= abs(literal) <= cnf.variable_count:
            raise ValueError("Assumptions must refer to declared variables.")
    stats = result.stats
    if any(
        type(n) is not int or n < 0 for n in (stats.decisions, stats.propagations, stats.backtracks)
    ):
        raise ValueError("Solver counters must be nonnegative integers.")
    if (
        type(stats.runtime_seconds) not in (int, float)
        or not isfinite(stats.runtime_seconds)
        or stats.runtime_seconds < 0
    ):
        raise ValueError("Runtime must be nonnegative.")
    if not isinstance(result.outcome, SATOutcome):
        raise ValueError("Use a declared SAT outcome.")
    if result.outcome == SATOutcome.SAT:
        values = result.assignment
        if (
            not isinstance(values, tuple)
            or len(values) != cnf.variable_count
            or any(type(value) is not bool for value in values)
        ):
            raise ValueError("SAT needs one Boolean value per declared variable.")
        for clause in (*cnf.clauses, *((literal,) for literal in assumptions)):
            if not any(values[abs(lit) - 1] == (lit > 0) for lit in clause):
                raise ValueError("The SAT model does not satisfy the query.")
    elif result.assignment is not None:
        raise ValueError("Only SAT results may carry an assignment.")
