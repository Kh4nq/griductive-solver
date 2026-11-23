## Goal and owner role

SAT owns a deterministic DPLL solver, temporary assumptions and per-call metrics.
Assign this issue to yourself when permitted.

## Scope, inputs and outputs

- [SAT guide](https://github.com/Kh4nq/griductive-solver/blob/main/docs/tasks/sat.md)
- [Canonical contracts and statistics](https://github.com/Kh4nq/griductive-solver/blob/main/docs/interfaces.md)
- Files: src/griductive/sat/solver.py; tests/handoff/test_sat.py.
- Input: CNF with a declared variable count and optional assumptions/deadline/cancel check.
- Output: SATResult with complete SAT assignment or an explicit non-SAT outcome.
- Project: https://github.com/users/Kh4nq/projects/3

## Dependencies and acceptance

Start independently with tiny formulas. No game or GUI import belongs in the SAT
algorithm. Implement unit propagation, conflict detection, deterministic branching
and backtracking. Include unused declared variables in SAT models. Do not mutate
base clauses or retain assumptions between calls. Check against exhaustive truth
tables for small formulas. Report counters and time using the shared conventions.
An early PR should solve units and contradictions before adding general branching.

## Phase checklist

- [ ] Contract/examples understood.
- [ ] First usable implementation / mock integration: units and contradictions.
- [ ] Real integration: Encoder/Agent queries and cancellation.
- [ ] Tests and report section: brute-force comparisons and metric notes.
- [ ] Final review.

## Report duties and linked PRs

Later: DPLL pseudocode, branching choice, assumptions, counters, validation and limits.
Use incremental PRs with `Refs #N`; close this issue only when every phase is done.
Record blockers and PR links here.
