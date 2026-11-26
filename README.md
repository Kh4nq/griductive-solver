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
public response states for GUI work. The default Controller returns
`BACKEND_NOT_READY` while the Logic Agent is pending. These commands run without a display.
See [CONTRIBUTING](CONTRIBUTING.md) for Windows/WSL and venv/pip setup.

## The Last Lantern preview

Run from the repository root with a desktop display.

```sh
uv run --locked --extra preview griductive play
uv run --locked --extra preview griductive play --demo
```

Demo mode plays the 3×3 Village Square tutorial through Case Closed with the scripted
development double. In normal mode, Village Square opens and shows that reasoning is
unavailable. Night Market (4×4) and Riverside Pier (5×5) are read-only layout previews.
See the [preview guide](docs/ui-preview.md) for controls and checks.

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
| GUI | `ui/contract.py`; `launch(controller)` | `uv run --locked --extra preview griductive play --demo` | [Launcher checks](docs/ui-preview.md#local-checks) | [#5](https://github.com/Kh4nq/griductive-solver/issues/5) / [guide](docs/tasks/gui.md) |

Prefix the standalone `griductive` example commands with `uv run`.
Run `uv run python examples/public_contracts.py` to inspect shared backend inputs.

## Current status

The Engine, Controller, CNF Encoder, semantic evaluator and DPLL are implemented.
The Logic Agent and uniqueness checker are pending. The Pygame preview is available
through the optional `preview` extra. Its Demo uses an explicit development double.
See the [foundation inventory](docs/implementation-status.md) for earlier verification.

```sh
uv run griductive benchmark puzzles/tutorial-3x3.json --output exports/baseline
uv run griductive benchmark puzzles/tutorial-3x3.json --backend griductive.benchmark.backends:build_student_backend --output exports/wired
```

Both currently record unavailable backends. The second is the real-backend wiring
point after implementation. It does not use a development double.
See [benchmark semantics](docs/benchmark.md), [puzzle format](docs/puzzle-format.md),
[GitHub setup](docs/github-setup.md) and [contributor workflow](CONTRIBUTING.md).
Report writing is deferred; only [future report responsibilities](report/README.md) exist.
