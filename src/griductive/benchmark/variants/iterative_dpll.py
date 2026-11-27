"""Explicit stack variant from 489d211, with shared DPLL mechanics."""

from griductive.sat.solver import StudentDPLL, _Assignment, _Clauses, _Search


class _IterativeSearch(_Search):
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


class IterativeDPLL(StudentDPLL):
    """Use an explicit DFS stack for the benchmark comparison."""

    search_type = _IterativeSearch
