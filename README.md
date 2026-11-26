# Griductive Solver

A Python student project for grid deduction without guessing. A verdict must follow
from the clues already visible. This repository supplies the leader's foundation;
four student roles complete the reasoning backends and GUI.

## Quick start

Use Python 3.11+ and uv. Run these commands from the repository root.

```sh
uv sync --locked
uv run griductive inspect puzzles/tutorial-3x3.json
uv run griductive demo puzzles/tutorial-3x3.json
uv run griductive gui-fixtures puzzles/tutorial-3x3.json
uv run ruff check .
uv run ruff format --check .
uv run pytest -m "not handoff" -q
uv run pytest -m handoff -q
```

`inspect` shows public initial state. `demo` uses a labeled scripted development
double and applies one Engine move. It does not run SAT. `gui-fixtures` supplies
public response states for GUI work. Ordinary Controller wiring returns
`BACKEND_NOT_READY` until the student backends exist. These commands run without a display.
See [CONTRIBUTING](CONTRIBUTING.md) for Windows/WSL and venv/pip setup.

## The Last Lantern preview

Run from the repository root with a desktop display.

```sh
uv run --locked --extra preview griductive play
uv run --locked --extra preview griductive play --demo
```

Demo mode plays the existing Village Square tutorial through Case Closed with
the scripted development double. Normal mode uses the default Controller and
shows when reasoning is unavailable. Night Market and Riverside Pier are
layout previews. See the [preview guide](docs/ui-preview.md) for controls and checks.

## How the system works

1. GUI calls Controller for Load, Restart, verdicts, highlights, Hint and one Auto Solve step.
2. Engine keeps the private solution and all clues. It returns an immutable public
   snapshot containing board metadata, known statuses and revealed clues only.
3. Agent uses that snapshot with Encoder and DPLL. Reasoning does not mutate the game.
4. Engine checks the public classification and accepts only a forced verdict. An
   accepted event adds one status and its newly revealed clue.
5. Controller records the event; GUI refreshes from public state. Stale work cannot
   change a restarted or reloaded game.

Offline uniqueness is a separate service. Its full-clue knowledge cannot supply a
playing hint. See [architecture](docs/architecture.md) and [interfaces](docs/interfaces.md).

## Start your task

Open [Griductive Solver — Team](https://github.com/users/Kh4nq/projects/3). Choose
your role's main issue and assign it to yourself when permitted. Read its role guide
and the shared interfaces, create `<name>/<short-task>`, run baseline checks and
implement the first deliverable. Open an early draft PR with `Refs #N`.
Use `Closes #N` only when the complete main issue is finished.

Integrate one real forced move through Controller and GUI early. The main issue's
checklist tracks phases; the Project tracks Role, Phase and Status. Detailed
implementation guidance stays in versioned docs. See [handoff](docs/handoff.md).

## Module handoff

Paths below are relative to `src/griductive/`. Test commands use `uv run pytest`.

| Role | Files and public work | First example | Check | Issue / guide |
| --- | --- | --- | --- | --- |
| LEADER | `domain/`, `game/`, `application/`, `benchmark/`; implemented contracts, IO, Engine and Controller | `griductive demo puzzles/tutorial-3x3.json` | `-m "not handoff" -q` | [#1](https://github.com/Kh4nq/griductive-solver/issues/1) / [guide](docs/tasks/leader.md) |
| LOGIC | `logic/encoder.py`, `semantics.py`; `encode_public_state`, `evaluate` | FACT B1, then known units | `tests/handoff/test_logic.py -q` | [#2](https://github.com/Kh4nq/griductive-solver/issues/2) / [guide](docs/tasks/logic.md) |
| SAT | `sat/solver.py`; `solve` | `CNF(2, ((1,),))` includes unused variable 2 | `tests/handoff/test_sat.py -q` | [#3](https://github.com/Kh4nq/griductive-solver/issues/3) / [guide](docs/tasks/sat.md) |
| AGENT | `agent/service.py`; `classify_all`, `choose_next`, offline `check` | B1 forced; C1 still unknown initially | `tests/handoff/test_agent.py -q` | [#4](https://github.com/Kh4nq/griductive-solver/issues/4) / [guide](docs/tasks/agent.md) |
| GUI | `ui/contract.py`; `launch(controller)` | `griductive gui-fixtures puzzles/tutorial-3x3.json` | `tests/test_engine_controller.py tests/handoff/test_gui.py -q` | [#5](https://github.com/Kh4nq/griductive-solver/issues/5) / [guide](docs/tasks/gui.md) |

Prefix the example CLI commands in the table with `uv run`.
Run `uv run python examples/public_contracts.py` to inspect shared backend inputs.

## Current status

Models, JSON validation, region resolution, Engine, Controller, public fixtures,
headless CLI and injected-backend benchmark/export infrastructure are implemented.
The Encoder, semantic evaluator, DPLL, Agent and uniqueness entry points are
deliberate stubs. The local Pygame preview is available through the optional
`preview` extra. Development doubles are selected explicitly.

Foundation checks pass. Student acceptance checks are separately skipped with
reasons. Puzzle semantics, uniqueness, real reveal solvability and solver performance
have not been verified by the pending backends. See the evidence inventory in
[implementation status](docs/implementation-status.md).

```sh
uv run griductive benchmark puzzles/tutorial-3x3.json --output exports/baseline
uv run griductive benchmark puzzles/tutorial-3x3.json --backend griductive.benchmark.backends:build_student_backend --output exports/wired
```

Both currently record unavailable backends. The second is the real-backend wiring
point after implementation. It does not use a development double.
See [benchmark semantics](docs/benchmark.md), [puzzle format](docs/puzzle-format.md),
[GitHub setup](docs/github-setup.md) and [contributor workflow](CONTRIBUTING.md).
Report writing is deferred; only [future report responsibilities](report/README.md) exist.
