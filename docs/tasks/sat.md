# SAT implementation brief

[Main issue #3](https://github.com/Kh4nq/griductive-solver/issues/3).
[Project](https://github.com/users/Kh4nq/projects/3). Return to [README](../../README.md).
Claim the issue when permitted.

## Read in order

1. [Interfaces](../interfaces.md): CNF, SATResult, assumptions and exact stats conventions.
2. `src/griductive/sat/models.py`, then `sat/solver.py`.
3. `tests/test_sat_values.py`, then `tests/handoff/test_sat.py`.
4. `examples/public_contracts.py` and [benchmark contract](../benchmark.md).

## Owned files and exact entry point

Implement `src/griductive/sat/solver.py`; private helpers may stay in `sat/`.
Add SAT tests in `tests/handoff/test_sat.py` or new SAT test files.
Coordinate any change to shared `sat/models.py` or `domain/contracts.py` first.
The algorithm must accept CNF without importing game/GUI modules.

```python
StudentDPLL.solve(
    self, cnf: CNF, *, assumptions: tuple[int, ...] = (),
    timeout_seconds: float | None = None, cancelled: CancelCheck | None = None
) -> SATResult
```

Use deterministic variable/branch selection, unit propagation, conflict detection,
recursive branching and backtracking. No external SAT package replaces your DPLL.
Do not modify frozen CNF or let one call's assumptions affect another call.

## Input/output example and first deliverable

```sh
uv run python examples/public_contracts.py
```

`CNF(2, ((1,),))` is SAT. Return two Boolean values, including declared unused
variable 2, for example `(True, False)`. With assumptions `(-1,)` it is UNSAT.
The next call without assumptions must still be SAT. An empty clause is UNSAT;
an empty CNF over zero declared variables is SAT with assignment `()`.
These are expected results; the starter currently returns BACKEND_NOT_READY.

First deliverable: units and conflicts with complete model output, input validation
and per-call counters. Open a draft PR before general branching is polished.

## Checks and acceptance

```sh
uv run ruff check .
uv run pytest tests/test_sat_values.py -q
uv run pytest tests/handoff/test_sat.py -q
```

SAT value/model checks pass in the foundation. Handoff checks skip while StudentDPLL
returns BACKEND_NOT_READY and activate after implementation.

Compare SAT/UNSAT against exhaustive truth tables on small seeded formulas. The
test oracle is intentionally tiny and is not a production backend. Validate returned
models with `validate_sat_result`, including assumptions and all declared variables.
Test contradictory assumptions, unused variables, empty formulas/clauses, repeated
calls, deterministic assignment/counters, cancellation and zero/expired budgets.
Add a branch-requiring example with expected counter behavior. Do not assert exact
runtime values; require a finite nonnegative runtime.

## Dependencies and phases

1. Work independently with CNF fixtures. Read the shared counter definitions once.
2. Implement units/conflicts, then full DPLL and complete model reconstruction.
3. Integrate with LOGIC/AGENT early for one real entailment query and accepted move.
4. Validate assumptions, cancellation and metrics through the benchmark recorder.
5. Record evidence, review and close only after all phases pass.

Use `Refs #3` for partial PRs and `Closes #3` only for complete delivery.
Pure-literal elimination is optional; document separate accounting before adding it.

## Future report notes

Own DPLL pseudocode, variable/branch choice, unit propagation, conflicts, backtracking,
assumptions, model completion, counter conventions and validation results. Keep notes
about real behavior and limits; do not invent speedups or write the report now.

## Finalization

Production `StudentDPLL` restores the recursive search authored by Lamnguyen-code
in `1cc7390`. The benchmark-only `IterativeDPLL` follows the explicit stack
introduced in `489d211` and merged in `5875f3b`. Both reuse preparation,
propagation, model completion, interruption and counters. False runs before True
and the smallest unresolved variable branches first. Exceeding Python's call
depth returns `RECURSION_LIMIT`; that solve keeps its available counters and
returns no model. The runtime recursion limit is unchanged.
