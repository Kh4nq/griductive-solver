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
