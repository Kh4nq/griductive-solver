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

Normal mode uses the Engine, Logic Agent, Sinz Sequential Counter encoder and
recursive DPLL. Choose Village Square (three 3×3 cases), Night Market (three
4×4 cases), or Riverside Pier (one 5×5 case). The notebook's **Stats** tab
shows the current public KB and the work done during the current Auto Solve run.
Demo scripts Village Square verdicts and offers read-only layouts for other cases.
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

Seven production cases and six benchmark-only cases pass the schema, independent
clue truth, primary uniqueness and public progression checks.

```sh
uv sync --locked
uv run --locked python experiments/scripts/validate_corpus.py
uv run --locked python experiments/scripts/run_experiments.py --output exports/finalization --timeout 30 --seed 2026
```

The experiment runner compares recursive and iterative DPLL and two cardinality
encoders on a frozen corpus. See the [methodology](docs/benchmark.md),
[assignment checklist](docs/assignment-checklist.md) and
[integration notes](docs/integration-status.md).

The report, demonstration video and submission archive are pending.
