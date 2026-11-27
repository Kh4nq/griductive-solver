"""SAT query bookkeeping for one Agent call."""

from time import perf_counter

from griductive.domain.contracts import CancelCheck, ReasoningStatus, SATQuery, SATSolver
from griductive.sat.models import CNF, SATOutcome, SATResult

_INTERRUPTIONS = {
    SATOutcome.TIMEOUT: ReasoningStatus.TIMEOUT,
    SATOutcome.RECURSION_LIMIT: ReasoningStatus.RECURSION_LIMIT,
    SATOutcome.CANCELLED: ReasoningStatus.CANCELLED,
    SATOutcome.BACKEND_NOT_READY: ReasoningStatus.BACKEND_NOT_READY,
}


class _Stop(Exception):
    """Abandon the whole Agent call. An interruption is never read as SAT or UNSAT."""

    def __init__(self, status: ReasoningStatus):
        self.status = status
        super().__init__(status.value)


class _QueryRunner:
    """Share one deadline, one cancel check and one query record across SAT calls."""

    def __init__(
        self,
        solver: SATSolver,
        cnf: CNF,
        timeout_seconds: float | None,
        cancelled: CancelCheck | None,
    ):
        if timeout_seconds is not None and (
            type(timeout_seconds) not in (int, float) or not timeout_seconds >= 0
        ):
            raise ValueError("Timeout must be a nonnegative number or None.")
        self.solver = solver
        self.cnf = cnf
        self.cancelled = cancelled
        self.deadline = None if timeout_seconds is None else perf_counter() + timeout_seconds
        self.queries: list[SATQuery] = []

    def ask(self, assumptions: tuple[int, ...]) -> SATResult:
        """Query the base formula under temporary assumptions."""
        return self.ask_cnf(self.cnf, assumptions)

    def ask_cnf(self, cnf: CNF, assumptions: tuple[int, ...]) -> SATResult:
        """Return SAT or UNSAT. Raise _Stop for cancellation, timeout or a missing backend."""
        if self.cancelled is not None and self.cancelled():
            raise _Stop(ReasoningStatus.CANCELLED)
        remaining = None
        if self.deadline is not None:
            remaining = self.deadline - perf_counter()
            if remaining <= 0:
                raise _Stop(ReasoningStatus.TIMEOUT)
        result = self.solver.solve(
            cnf, assumptions=assumptions, timeout_seconds=remaining, cancelled=self.cancelled
        )
        self.queries.append(SATQuery(assumptions, result))
        if result.outcome in _INTERRUPTIONS:
            raise _Stop(_INTERRUPTIONS[result.outcome])
        return result
