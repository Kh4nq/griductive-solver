# Griductive Solver

A Python game for grid deduction without guessing. The Last Lantern reveals a
card only when its verdict follows from the open clues and known statuses.

## Quick start

Use the project's Python 3.11 environment and uv. Run from the repository root.

```sh
uv sync --locked --extra preview
uv run griductive inspect puzzles/tutorial-3x3.json
uv run griductive demo puzzles/tutorial-3x3.json
uv run griductive gui-fixtures puzzles/tutorial-3x3.json
uv run ruff check .
uv run ruff format --check .
uv run --locked --extra preview pytest -q
```

`inspect` shows the initial public state. The headless `demo` command applies one
scripted development move and `gui-fixtures` supplies explicit development responses.
See [CONTRIBUTING](CONTRIBUTING.md) for Windows/WSL and venv/pip setup.

## Play The Last Lantern

Run from the repository root with a desktop display.

```sh
uv run --locked --extra preview griductive play
uv run --locked --extra preview griductive play --demo
```

Normal mode connects Controller to the Engine, Logic Agent, CNF Encoder and DPLL.
Choose Village Square (3×3) or Night Market (4×4), then load one of three
playable cases in that area. Riverside Pier (5×5) is a read-only layout
preview. Demo scripts Village Square verdicts for the tutorial.
For a larger window add `--window 1600 900`. See the [preview guide](docs/ui-preview.md).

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

The six playable cases pass schema, clue truth, primary-only uniqueness and
progressive solve checks. The experiment set uses these same cases.

```sh
uv run --locked griductive benchmark-suite --output exports/integration --seed 0 --timeout 30 --uniqueness-timeout 30
```

The suite exports JSON and CSV with initial and maximum CNF sizes, SAT counters,
gameplay time and terminal states. It measures offline uniqueness separately.
[Benchmark fields and cases](docs/benchmark.md)

Report, video and final submission are pending. The checklist records the
evidence, the explicit-stack DPLL interpretation question and the remaining
work. [Assignment checklist](docs/assignment-checklist.md)
[Integration status and AI assistance](docs/integration-status.md)
