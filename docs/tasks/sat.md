# DPLL implementation notes

Production [StudentDPLL](../../src/griductive/sat/solver.py) restores the
recursive search authored by Lamnguyen-code in 1cc7390.
The [iterative comparison](../../src/griductive/benchmark/variants/iterative_dpll.py)
follows the explicit stack introduced in 489d211 and merged in 5875f3b.

Both share formula preparation, unit propagation, model completion,
interruption and counters. Temporary assumptions apply only to their solve call.
Both choose the smallest unresolved variable and try False before True. SAT
results include a complete Boolean assignment, including unused variables. An
empty clause is UNSAT. An empty formula over zero variables has model `()`.

Exceeding Python's call depth returns `RECURSION_LIMIT` with the available work
counters and no model. The runtime recursion limit is unchanged.
The [interface specification](../interfaces.md) defines the units of measurement.
The [solver tests](../../tests/test_sat_solver.py) compare results with small
truth tables and cover model validity, assumptions, deterministic counters,
timeouts, cancellation, and the deep-search difference between variants.
