# LEADER implementation brief

Owner: Khang (`Kh4nq`). [Main issue #1](https://github.com/Kh4nq/griductive-solver/issues/1).
[Project](https://github.com/users/Kh4nq/projects/3). Return to [README](../../README.md).

## Read in order

1. [Interfaces](../interfaces.md), then [architecture](../architecture.md).
2. [Puzzle format](../puzzle-format.md) and `src/griductive/game/puzzle.py`.
3. `src/griductive/game/engine.py`, then `application/controller.py`.
4. [Implementation status](../implementation-status.md) and [benchmark semantics](../benchmark.md).

## Owned files and methods

Shared files: `src/griductive/domain/models.py`, `domain/contracts.py`,
`sat/models.py`, `domain/regions.py` and `puzzles/schema-v1.json`.
Implementation files: `game/puzzle.py`, `game/engine.py`, `application/controller.py`,
`benchmark/runner.py`, `cli.py`, `development/`, puzzles, foundation tests and docs.

Public entry points are `load_puzzle(path) -> Puzzle`,
`parse_puzzle(data) -> Puzzle`, `resolve_region(region, board) -> tuple[str, ...]`,
`referenced_cells(clue, board) -> tuple[str, ...]`, Engine state/restart/submit,
and all Controller methods in the [canonical signatures](../interfaces.md).
These are implemented. Coordinate shared contract changes with all affected roles.
Do not implement teammate algorithms during foundation work unless reassigned.

## Example and first deliverable

```sh
uv run griductive inspect puzzles/tutorial-3x3.json
uv run griductive demo puzzles/tutorial-3x3.json
```

Initial public state contains known A1 INNOCENT and clue-A1 only. The labeled demo
returns one ACCEPTED B1 CRIMINAL response, revision 1 and clue-B1. A rejected or
stale response leaves the current board unchanged. This first foundation deliverable
is implemented; it uses a public script double rather than a solver.

## Checks

```sh
uv run ruff check .
uv run ruff format --check .
uv run pytest -m "not handoff" -q
uv run pytest -m handoff -q
uv build --no-sources
python scripts/github_setup.py
```

Passing foundation cases cover structural failures, bounded/nested regions,
snapshot privacy, immutable state, accepted/rejected transitions, invalid stored
solution integration, stale/cancelled work, public GUI fixtures, CLI and truthful exports.
Future handoff checks remain skipped for missing student backends. Build verifies
the package, not puzzle semantics or GUI functionality.

## Dependencies and phases

1. Contracts, fixtures and foundation demo: implemented.
2. First real integration: depend on LOGIC/SAT/AGENT and a GUI mock screen. Accept
   one real forced verdict through Controller and render its reveal.
3. Full integration: all clue types, no forced move, inconsistency, cancellation,
   primary-only uniqueness and GUI playback. Keep the privacy tests passing.
4. Run real 3x3/4x4 experiments through the injected factory. Retain failures/timeouts.
5. Review module PRs, verify remote delivery and update the main issue with evidence.

Use incremental PRs with `Refs #1`; do not close issue 1 while runtime integration
or experiments are pending. The Project Phase is Integration, not Done.

## Future report notes

Own task allocation, architecture, private/public split, Engine protocol, puzzle IO,
integration, experiment setup/results and contribution evidence. Record actual
commits, checks and limits. Do not create filled report sections in this phase.
