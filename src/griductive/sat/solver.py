"""SAT entry point. No game or GUI imports are needed by the algorithm."""

from griductive.domain.contracts import CancelCheck
from griductive.sat.models import CNF, SATOutcome, SATResult


class StudentDPLL:
    def solve(
        self,
        cnf: CNF,
        *,
        assumptions: tuple[int, ...] = (),
        timeout_seconds: float | None = None,
        cancelled: CancelCheck | None = None,
    ) -> SATResult:
        """Solve declared variables 1..variable_count, including unused variables.

        Example: CNF(2, ((1,),)) must return SAT with two Boolean values.
        TODO(SAT): add deterministic DPLL, unit propagation and per-call statistics.
        Assumptions apply to this call only. Never edit the base clauses.
        """
        return SATResult(SATOutcome.BACKEND_NOT_READY)
