## Goal and owner role

AGENT owns entailment classification, next forced move, public hints, query traces
and the separate offline uniqueness check. Assign this issue to yourself when permitted.

## Scope, inputs and outputs

- [AGENT guide](https://github.com/Kh4nq/griductive-solver/blob/main/docs/tasks/agent.md)
- [Canonical contracts](https://github.com/Kh4nq/griductive-solver/blob/main/docs/interfaces.md)
- Files: src/griductive/agent/service.py; tests/handoff/test_agent.py.
- Input: PublicState plus abstract Encoder/SATSolver; full clues only in offline uniqueness.
- Output: complete ClassificationBatch, NextMoveResult and UniquenessResult.
- Project: https://github.com/users/Kh4nq/projects/3

## Dependencies and acceptance

Use public fixtures while LOGIC and SAT develop. Check the base KB first. If it is
inconsistent, classify nothing. Otherwise test both polarities for every unresolved
cell. Choose the first forced cell in row-major order and stop when no move is
forced. Never use hidden labels, private clues or uniqueness knowledge for hints.
Uniqueness blocks only primary assignments; auxiliary variants are not new board
solutions. Return explicit zero/one/multiple results. Add public query traces;
only accepted Engine events add newly revealed clues. Integrate one real move early.

## Phase checklist

- [ ] Contract/examples understood.
- [ ] First usable implementation / mock integration: one forced move and an unknown cell.
- [ ] Real integration: no-guess Controller reveal loop and offline uniqueness.
- [ ] Tests and report section: ambiguity, inconsistency, uniqueness and trace evidence.
- [ ] Final review.

## Report duties and linked PRs

Later: entailment queries, deterministic loop, hint boundary, traces and uniqueness.
Use `Refs #N` for incremental PRs. Use `Closes #N` only after the whole issue passes.
Record blockers and PR links here.
