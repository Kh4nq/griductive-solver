# AGENT implementation brief

[Main issue #4](https://github.com/Kh4nq/griductive-solver/issues/4).
[Project](https://github.com/users/Kh4nq/projects/3). Return to [README](../../README.md).
Claim the issue when permitted.

## Read in order

1. [Interfaces](../interfaces.md): proof rules, classifications, queries and uniqueness.
2. `src/griductive/domain/contracts.py`, then `agent/service.py`.
3. `application/controller.py` and `game/engine.py` for public acceptance behavior.
4. `tests/handoff/test_agent.py`, `development/doubles.py` and the public fixtures.

Reading Engine explains its protocol. The Agent implementation must not import it,
receive it, inspect a private Puzzle or accept callbacks that expose hidden information.

## Owned files and exact entry points

Implement `src/griductive/agent/service.py` and focused helpers under `agent/`.
Own `tests/handoff/test_agent.py` and new Agent test files. Shared results, Controller,
Engine and EncodedKB types are leader-owned; coordinate changes first.

```python
StudentLogicAgent(encoder: Encoder | None = None, solver: SATSolver | None = None)
StudentLogicAgent.classify_all(self, state: PublicState, *,
    timeout_seconds: float | None = None, cancelled: CancelCheck | None = None
) -> ClassificationBatch
StudentLogicAgent.choose_next(self, state: PublicState, *,
    timeout_seconds: float | None = None, cancelled: CancelCheck | None = None
) -> NextMoveResult
StudentUniquenessChecker.check(self, full_clues: tuple[Clue, ...],
    board_metadata: BoardMetadata, *, timeout_seconds: float | None = None,
    cancelled: CancelCheck | None = None
) -> UniquenessResult
```

The uniqueness checker constructor accepts Encoder and SATSolver too. Its input is
offline full clues, without solution labels. Never attach it to playing hint logic.

## Input/output example and first deliverable

```sh
uv run python examples/public_contracts.py
uv run griductive inspect puzzles/tutorial-3x3.json
```

Initial public KB is A1 INNOCENT plus FACT B1 CRIMINAL. Expected batch status READY:
B1 CRIMINAL, followed by C1/A2/B2/C2/A3/B3/C3 UNKNOWN in row-major order.
Expected next move is B1 CRIMINAL. The actual starter reports BACKEND_NOT_READY.

First deliverable: consistency check, complete classification with an ambiguous
cell, and one deterministic forced move using injected test backend responses.
Keep such doubles test-only. Then integrate the real Encoder/DPLL immediately.

## Checks and acceptance

```sh
uv run ruff check .
uv run pytest tests/test_engine_controller.py -q
uv run pytest tests/handoff/test_agent.py -q
```

Controller/Engine foundation cases pass with named doubles. Agent acceptance cases
are pending and skip while real backends report unavailable. They do not certify
real deduction yet.

Check KB itself before testing literals. UNSAT means INCONSISTENT and no cell list.
Otherwise test both polarities of every unresolved cell; both SAT means UNKNOWN.
Choose the first forced row-major cell. Stop on NO_FORCED_MOVE and never guess.
Preserve TIMEOUT/CANCELLED/BACKEND_NOT_READY rather than treating them as SAT.

Record actual queries, empty-assumption base checks and active public clue IDs.
Controller combines investigation and re-verification evidence. It attaches the new
clue only from the accepted Engine event; do not add hidden content to Agent traces.
Active clues are context, not a minimal proof or unsat core.

Run ambiguous/inconsistent fixtures, real tutorial reveal loop, cancellation and
offline zero/one/multiple uniqueness. The free-auxiliary fixture must report ONE
for a forced primary value even when multiple auxiliary values satisfy CNF. Block
the primary assignment only. Return at most two distinct primary witnesses.

## Dependencies and phases

1. Start with public snapshots and injected response doubles, without hidden puzzles.
2. Add consistency, classification, deterministic choice and traces; open `Refs #4` PRs.
3. Integrate one real move with LOGIC/SAT/Controller and GUI early.
4. Add offline primary-only uniqueness and full no-guess loop checks.
5. Record evidence, review and use `Closes #4` only after all phases pass.

## Future report notes

Own entailment definition/query sequence, no-guess loop, hint boundary, deterministic
tie-break, trace design and primary-only uniqueness. Keep real query examples and
test evidence. Report writing waits for implementation review.

## Implementation notes and evidence

The brief above describes the starter. This section records the implementation on
2026-11-26.

### Entry points

| Code | Responsibility |
| --- | --- |
| [service.py](../../src/griductive/agent/service.py) | `StudentLogicAgent.classify_all`, `choose_next`, `explain_move`; `StudentUniquenessChecker.check` |
| [explain.py](../../src/griductive/agent/explain.py) | `HintExplanation` and the choice of supporting clues |
| [_queries.py](../../src/griductive/agent/_queries.py) | Deadline, cancel check and SAT query record of one call |

Wire the real backends as `StudentLogicAgent(StudentEncoder(), StudentDPLL())`.
Without both backends the Agent reports BACKEND_NOT_READY, so `Controller()` still
does.

### Entailment queries

1. Encode the public state. Check the primary map and the active clue IDs.
2. Solve the base KB with no assumptions. UNSAT means INCONSISTENT.
3. For each unresolved cell in row-major order, assume `v`, then `-v`.

| KB with `v` | KB with `-v` | Result |
| --- | --- | --- |
| SAT | UNSAT | CRIMINAL |
| UNSAT | SAT | INNOCENT |
| SAT | SAT | UNKNOWN |
| UNSAT | UNSAT | `IntegrationError` |

A READY call with U unresolved cells makes `1 + 2U` queries.

### Deduction loop and tie-break

- `choose_next` classifies every cell, then takes the first forced one in row-major order.
- With no forced cell it returns NO_FORCED_MOVE. It never guesses.
- The Agent never changes the game. Controller applies one step. The Engine verifies it
  with the same Agent and reveals the clue. The benchmark runner or the GUI repeats steps.
- `Controller.get_trace()` holds the step number, active clue IDs, SAT queries
  (investigation and verification), verdict and newly revealed clue.

### Time budget and interruptions

- One deadline covers the SAT queries of one Agent call. Each solve gets the rest.
- Cancellation and the deadline are checked before every query.
- TIMEOUT, CANCELLED and BACKEND_NOT_READY return no cells, move, witnesses or clue IDs.
  They are never read as SAT or UNSAT.

### Hint boundary and explanation

- The playing Agent receives `PublicState`, an Encoder and a SATSolver. A test checks
  that Agent modules import no game, application, development or UI module.
- Hints never use uniqueness results or stored labels.
- `explain_move(state, move)` solves the KB, then the opposite of the move. It then
  tries each revealed clue alone. If none suffices, it drops clues one at a time.
- Known verdicts always stay in the KB. At most `2 + 2n` queries for n revealed clues.
- Removing any listed clue loses the proof. The list has one clue whenever one suffices.
  With two or more clues it is not guaranteed to be the smallest.

### Uniqueness

- Offline only. It encodes all clues with no known verdicts or labels.
- Query 1 solves the formula. UNSAT means ZERO.
- Query 2 adds one clause blocking the primary values of the first model. UNSAT means
  ONE; SAT means MULTIPLE with two witnesses.
- Auxiliary variables are not blocked: they are encoder bookkeeping, not board values.

### Real query example

Tutorial, step 1, with the real Encoder and DPLL. Known: A1 INNOCENT. Active clue:
`clue-A1` (B1 is criminal). Variable 2 is B1, variable 3 is C1.

```text
assumptions  outcome  decisions  propagations  backtracks
()           SAT      0          2             0
(2,)         SAT      0          2             0
(-2,)        UNSAT    0          2             0
(3,)         SAT      0          3             0
...          17 investigation queries, then the same 17 for Engine verification

Verdict:          B1 CRIMINAL
New clue:         clue-B1 (FACT: C1 is innocent)
Hint explanation: clue-A1
```

### Evidence

Final checks on Linux x86_64, 2026-11-26:

- `ruff check` and `ruff format --check` passed.
- Python 3.11.16: `pytest -m "not handoff"` 281 passed; `pytest -m handoff` 58 passed,
  1 skipped (GUI).
- Python 3.14.10: `pytest` 339 passed, 1 skipped (GUI).
- Windows was not run locally. CI covers it on a pull request.

| Test file | Tests | Covers |
| --- | --- | --- |
| [test_agent.py](../../tests/handoff/test_agent.py) | 7 | Handoff acceptance: ambiguity, inconsistency, reveal loop, uniqueness |
| [test_agent_service.py](../../tests/test_agent_service.py) | 36 | Query order, tie-break, interruptions, import boundary, Controller loop |
| [test_agent_uniqueness.py](../../tests/test_agent_uniqueness.py) | 14 | Zero/one/multiple, primary-only blocking, 100 random clue sets against enumeration |
| [test_agent_explain.py](../../tests/test_agent_explain.py) | 22 | Single and combined clues, irreducibility, 60 random clue sets against enumeration |

Bugs were injected into temporary copies to check that tests detect them: blocking
auxiliary variables (4 tests failed), skipping the single-clue pass (5 failed) and
keeping redundant clues (3 failed).

`griductive benchmark` with `build_student_backend`, `--seed 0 --timeout 30`, Python
3.11.16. Runtime depends on the machine. CNF sizes are at the final public state.

| Puzzle | Terminal state | Steps | SAT calls | Decisions | Propagations | Backtracks | Primary / aux / clauses | Runtime (s) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| tutorial-3x3 | SOLVED | 8 | 160 | 0 | 824 | 0 | 9 / 0 / 18 | 0.0095 |
| regions-4x4 | NO_FORCED_MOVE | 2 | 147 | 0 | 513 | 0 | 16 / 0 / 8 | 0.0068 |

Offline uniqueness on the same puzzles:

| Puzzle | Result | Queries | Decisions | Propagations | Backtracks | Primary / aux / clauses |
| --- | --- | --- | --- | --- | --- | --- |
| tutorial-3x3 | ONE | 2 | 0 | 18 | 0 | 9 / 0 / 9 |
| regions-4x4 | MULTIPLE | 2 | 4 | 49 | 0 | 16 / 12 / 42 |

Enumeration with the semantic evaluator finds 16 solutions for regions-4x4. A2, B2,
C2, D2 and A3 vary. The stored labels are one of the 16.

### Known limitations

- The deadline starts after encoding, so encoding time is not counted.
- Budgets are per Agent call. One automatic Controller step makes two calls, each with
  the full budget.
- `SATQuery` stores only assumptions. It does not show the blocking clause of the
  uniqueness check or the clue subset of an explanation query.
- The uniqueness check does not compare its witness with stored labels.
- Both repository puzzles play without a single DPLL decision, so they say little
  about search cost.
- No 5x5 puzzle was measured.

## Proposals for the leader

These touch files outside the AGENT role. Nothing below is changed here except item 1.

1. Changed in this work: `tests/test_benchmark_cli.py` now expects SOLVED from the
   wired benchmark. The default benchmark still expects BACKEND_NOT_READY.
2. Wire the real backends where players need them. On `feat/last-lantern-ui` at
   `5b990c9`, `griductive play` without `--demo` builds `Controller(None)`, which
   reports BACKEND_NOT_READY. This is from reading the code; the GUI was not run.
3. Replace `regions-4x4.json`. A valid puzzle needs exactly one solution, and this
   one has 16 and stops after two steps.
4. Add several 3x3 and 4x4 puzzles that solve without guessing and make DPLL branch.
5. Expose `explain_move` through Controller so the GUI can highlight supporting clues.
   It is not part of the `LogicAgent` protocol.
6. Let the benchmark call `StudentUniquenessChecker` to fill `offline_uniqueness`.
7. Add an export of real SAT queries per step for the demo and report. The benchmark
   exports counters only.
8. Update `README.md`, `docs/benchmark.md` and `docs/implementation-status.md`, which
   still describe the backends as pending.
