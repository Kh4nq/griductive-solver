"""Deterministic DPLL with call-local state and cooperative interruption."""

from time import perf_counter

from griductive.domain.contracts import CancelCheck
from griductive.sat.models import CNF, SATOutcome, SATResult, SolverStats

_Clauses = tuple[tuple[int, ...], ...]
_Assignment = dict[int, bool]


class _Interrupted(Exception):
    """Unwind every search branch without treating interruption as a conflict."""

    def __init__(self, outcome: SATOutcome):
        self.outcome = outcome
        super().__init__(outcome.value)


class _Search:
    """Own one solve call's deadline, counters, and recursive search."""

    def __init__(self, timeout_seconds: float | None, cancelled: CancelCheck | None):
        self.started = perf_counter()
        if timeout_seconds is not None and (
            type(timeout_seconds) not in (int, float) or not timeout_seconds >= 0
        ):
            raise ValueError("Timeout must be a nonnegative number or None.")
        self.deadline = None if timeout_seconds is None else self.started + timeout_seconds
        self.cancelled = cancelled
        self.decisions = 0
        self.propagations = 0
        self.backtracks = 0

    def check_interruption(self) -> None:
        """Honor cancellation before checking the optional monotonic deadline."""
        if self.cancelled is not None and self.cancelled():
            raise _Interrupted(SATOutcome.CANCELLED)
        if self.deadline is not None and perf_counter() >= self.deadline:
            raise _Interrupted(SATOutcome.TIMEOUT)

    def prepare(self, cnf: CNF, assumptions: tuple[int, ...]) -> _Clauses:
        """Normalize working clauses and append validated temporary units."""
        self.check_interruption()
        if not isinstance(assumptions, tuple):
            raise ValueError("Assumptions must be a tuple of literals.")
        clauses = []
        for clause in cnf.clauses:
            self.check_interruption()
            normalized = self._normalize_clause(clause)
            if normalized is not None:
                clauses.append(normalized)
        for literal in assumptions:
            self.check_interruption()
            if type(literal) is not int or not 1 <= abs(literal) <= cnf.variable_count:
                raise ValueError("Assumptions must refer to declared variables.")
            clauses.append((literal,))
        return tuple(clauses)

    def _normalize_clause(self, clause: tuple[int, ...]) -> tuple[int, ...] | None:
        """Preserve order, remove duplicate literals, and discard tautologies."""
        unique_literals: dict[int, None] = {}
        for literal in clause:
            self.check_interruption()
            if -literal in unique_literals:
                return None
            unique_literals[literal] = None
        return tuple(unique_literals)

    def _reduce_clause(
        self, clause: tuple[int, ...], assignment: _Assignment
    ) -> tuple[int, ...] | None:
        """Return unassigned literals, or None when the clause is satisfied."""
        remaining = []
        for literal in clause:
            self.check_interruption()
            value = assignment.get(abs(literal))
            if value is None:
                remaining.append(literal)
            elif value == (literal > 0):
                return None
        return tuple(remaining)

    def _propagate(self, clauses: _Clauses, assignment: _Assignment) -> _Clauses | None:
        """Apply the first available unit repeatedly; None denotes a conflict."""
        while True:
            self.check_interruption()
            remaining = []
            unit = None
            for clause in clauses:
                reduced = self._reduce_clause(clause, assignment)
                if reduced is None:
                    continue
                if not reduced:
                    return None
                remaining.append(reduced)
                if unit is None and len(reduced) == 1:
                    unit = reduced[0]
            clauses = tuple(remaining)
            if unit is None:
                return clauses
            assignment[abs(unit)] = unit > 0
            self.propagations += 1

    def _choose_variable(self, clauses: _Clauses) -> int:
        """Choose the smallest unresolved variable without branching on free ones."""
        smallest = abs(clauses[0][0])
        for clause in clauses:
            for literal in clause:
                self.check_interruption()
                smallest = min(smallest, abs(literal))
        return smallest

    def search(self, clauses: _Clauses, assignment: _Assignment) -> _Assignment | None:
        """Try False before True, counting each attempted and failed branch."""
        stack: list[tuple[_Clauses, _Assignment, int, bool]] = []
        while True:
            reduced = self._propagate(clauses, assignment)
            if reduced is not None:
                if not reduced:
                    return assignment
                variable = self._choose_variable(reduced)
                clauses, value = reduced, False
            else:
                while stack:
                    self.check_interruption()
                    clauses, assignment, variable, tried_true = stack.pop()
                    self.backtracks += 1
                    if not tried_true:
                        value = True
                        break
                else:
                    return None

            self.check_interruption()
            self.decisions += 1
            stack.append((clauses, assignment, variable, value))
            assignment = assignment.copy()
            assignment[variable] = value

    def complete_model(self, variable_count: int, assignment: _Assignment) -> tuple[bool, ...]:
        """Fill only unassigned declared variables, including unused ones, with False."""
        values = []
        for variable in range(1, variable_count + 1):
            self.check_interruption()
            values.append(assignment.get(variable, False))
        return tuple(values)

    def statistics(self) -> SolverStats:
        """Include preparation, search, and model completion in per-call time."""
        return SolverStats(
            self.decisions,
            self.propagations,
            self.backtracks,
            perf_counter() - self.started,
        )


class StudentDPLL:
    """Solve immutable CNFs using a fresh search for every call."""

    def solve(
        self,
        cnf: CNF,
        *,
        assumptions: tuple[int, ...] = (),
        timeout_seconds: float | None = None,
        cancelled: CancelCheck | None = None,
    ) -> SATResult:
        """Return one complete model, UNSAT, or interruption without a partial model."""
        search = _Search(timeout_seconds, cancelled)
        try:
            clauses = search.prepare(cnf, assumptions)
            assignment = search.search(clauses, {})
            model = None
            if assignment is not None:
                model = search.complete_model(cnf.variable_count, assignment)
            search.check_interruption()
            outcome = SATOutcome.UNSAT if model is None else SATOutcome.SAT
        except _Interrupted as interruption:
            outcome, model = interruption.outcome, None
        return SATResult(outcome, model, search.statistics())
