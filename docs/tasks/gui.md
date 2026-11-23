# GUI implementation brief

[Main issue #5](https://github.com/Kh4nq/griductive-solver/issues/5).
[Project](https://github.com/users/Kh4nq/projects/3). Return to [README](../../README.md).
Claim the issue when permitted. Choose a toolkit with the team before adding its dependency.

## Read in order

1. [Interfaces](../interfaces.md): Controller, public responses and background work.
2. `src/griductive/ui/contract.py`, then `application/controller.py`.
3. `development/gui_fixtures.py` and `tests/test_engine_controller.py`.
4. [Architecture](../architecture.md) and `tests/handoff/test_gui.py`.

## Owned files and exact entry point

Implement `src/griductive/ui/contract.py` and new GUI modules under `ui/`.
Own toolkit interaction tests and replace the explicit future GUI test skip.
Coordinate Controller/public model changes with the leader first.

```python
launch(controller: Controller) -> None
```

GUI calls Controller only: `load_puzzle`, `get_public_state`, `restart`,
`submit_verdict`, `get_clue_cells`, `request_hint`, `solve_one_step`, `get_trace`,
`prepare_reasoning` and `cancel_pending_work`. Exact signatures and responses live in
[interfaces](../interfaces.md). Never load private puzzle JSON yourself to draw a board.

## Input/output example and first deliverable

```sh
uv run griductive gui-fixtures puzzles/tutorial-3x3.json
uv run griductive demo puzzles/tutorial-3x3.json
```

`public_scenarios(path) -> dict` supplies initial, accepted, not_provable, contradicted,
inconsistent, backend_not_ready and solved responses. It uses explicit development
doubles, with no SAT claim. Initial known status is only A1; only clue-A1 is visible.
Accepted B1 exposes clue-B1. `get_clue_cells("clue-A1")` returns `("B1",)` while
clue-B1 remains hidden before acceptance. Unknown clue IDs raise ValueError.

First deliverable: render the initial public board and every supplied response state
with a toolkit mock backend. Open an early draft PR using `Refs #5`.

## Checks and acceptance

```sh
uv run ruff check .
uv run pytest tests/test_engine_controller.py -q
uv run pytest tests/handoff/test_gui.py -q
```

Public-response foundation tests pass. The GUI test is explicitly pending because
no toolkit/UI exists. Add runnable toolkit tests and a documented launch command
when you implement it. Do not claim the current headless CLI is a playable GUI.

Manual/toolkit acceptance cases:

- Draw coordinates, alphabetical names, occupations, known statuses, visible clues
  and face-down cards. Keep layout naming separate from SAT variable numbering.
- Verdict buttons accept Verdict enum values. ACCEPTED flips exactly one card.
  NOT_PROVABLE, CONTRADICTED and INCONSISTENT show clear English messages and no flip.
- Show BACKEND_NOT_READY honestly. Never silently replace the Agent with a double.
- Selecting a revealed clue highlights its referenced cells without revealing them.
- Load and Restart reset selection, playback and current public state. Failed Load
  leaves the active game intact and shows the error.
- Prepare work on the GUI thread and call reasoning in a worker. Render on the GUI
  thread, checking the current token. Restart/Load while reasoning must discard old results.
- Auto Solve schedules one step per tick after handling the previous result. Stop
  cancels work. Stop on no forced move, inconsistency, timeout, error or unavailable backend.
- Progress derives from public known cards/accepted_steps. Do not increment Engine
  counts or append a second reveal yourself. Show trace queries and accepted clues.
- Describe active clue IDs as context, not automatically a minimal proof/unsat core.
- Solved state disables further guesses and offers Restart/Load.

## Dependencies and phases

Start independently with public fixtures. Integrate one real accepted Agent move
early, then finish controls, background behavior, trace playback and layout. Coordinate
the demo puzzle and final manual checks with the leader. Use incremental PRs with
`Refs #5`; `Closes #5` waits for complete acceptance and review.

## Future report notes

Own interaction design, public-data boundary, highlights, background controls,
progress/trace display and later narrated demo/video plan. Record screenshots and
real checks after implementation. Do not produce a video or report in this phase.
