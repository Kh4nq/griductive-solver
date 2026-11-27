# Griductive Solver — The Last Lantern

**CSC14003 Introduction to Artificial Intelligence, Project 2**

The Last Lantern is a grid deduction game set in a lanternlit village. Read the open
statements, then judge a villager Innocent or Criminal. A card opens only when its
verdict follows logically from the public clues and known verdicts. Each accepted
verdict reveals another clue.

## Quick start

Use **Python 3.11** and a desktop display. From the repository root on Windows PowerShell:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python main.py
```

On Linux or macOS, create and activate the environment with
`python3.11 -m venv .venv` and `source .venv/bin/activate`, then use the same
install and launch commands. The editable install uses the Pygame version pinned
in the project metadata. The locked installation also pins transitive dependencies.

```sh
uv sync --locked --extra preview
uv run --locked --extra preview griductive play
```

Both commands launch normal play. Use `python main.py play --demo` for the scripted
Village Square tutorial or append `--window 1600 900` to an explicit `play` command.
The core compatibility matrix covers Python 3.11 and 3.14. The Pygame install
and GUI checks target Python 3.11.

## Play

| Board | Playable cases |
| --- | --- |
| 3×3 | Village Square, Watchmakers' Row, Orchard Gate |
| 4×4 | Night Market, Granary Crossing, Canal Watch |
| 5×5 | Riverside Pier |

- Open cards and their entries in **Clues** select each other. The clue owner
  has an ivory frame, named people and region anchors are amber, and counted
  cells are blue. Other cards dim while the clue is in focus.
- Select a closed card to enter a verdict. Press **I** for Innocent or **C**
  for Criminal while its verdict panel is open. Apply **Mark** from the board
  or a clue entry. Each card holds one color or a **Reviewed** checkmark.
- **Hint** shows supporting evidence in Clues, then identifies a provable move
  on request. **History** lists accepted moves. **Stats** shows the public
  knowledge base and measured work for the current Auto Solve run.
- **Auto Solve** reveals one proved verdict at a time. **Stop** cancels pending
  work and keeps the accepted moves and measured totals. **Restart** resets the board.

See the [gameplay guide](docs/ui-preview.md) for controls and local progress.

## Architecture

The Pygame interface calls Controller. The Engine owns the hidden solution and
exposes an immutable public snapshot. The Agent uses only that snapshot to encode
revealed clues and known verdicts as CNF, then tests both possible verdicts for an
unresolved villager. The Engine applies only proved verdicts. An offline check
uses the full clue set to verify that each puzzle has one solution.

Production uses recursive DPLL with deterministic False-first branching and the
Sinz Sequential Counter for cardinality. The stack-based DPLL and combinatorial
encoder are available only through experimental configurations. See
[architecture](docs/architecture.md), [interfaces](docs/interfaces.md) and the
[assignment checklist](docs/assignment-checklist.md).

## Tests and experiments

```sh
uv sync --locked --extra preview
uv run --locked --extra preview pytest -q
uv run --locked python scripts/check_release.py
uv run --locked python experiments/scripts/validate_corpus.py
uv run --locked python experiments/scripts/run_experiments.py --output exports/finalization --timeout 30 --seed 2026
```

The [frozen corpus](experiments/manifest.json) contains seven production cases
and six counting or branching studies. Configuration **A** uses recursive DPLL
and Sequential Counter. **B** changes only DPLL to the stack implementation.
**C** changes only the encoder to the combinatorial variant. See the
[recorded results](experiments/results/README.md) and [measurement protocol](docs/benchmark.md).

Tests and experiment tools use the `dev` group, which contains pytest, Ruff and
jsonschema. For pip, install them separately with
`python -m pip install pytest==8.4.2 ruff==0.14.6 jsonschema==4.25.1`. The game install needs only the runtime extra.

Recursive search can reach Python's recursion limit on deep CNFs. The
combinatorial encoder has a 50,000-clause budget. Two allocation runs timed
out on the 5×5 counting study; their partial measurements are retained.
The corpus and single-machine timings do not establish general performance.

## Repository and credits

| Path | Contents |
| --- | --- |
| `src/griductive/` | Game, reasoning, Pygame UI and benchmark backends |
| `puzzles/`, `tests/` | Production cases, regression tests and fixtures |
| `experiments/` | Corpus manifest, runners, raw measurements and summaries |
| `docs/`, `report/` | Technical notes and report responsibilities |

The team includes Khang (contracts, Engine, Controller and integration), Nguyễn Quốc
Huy (logic encoding), LamNguyen (SAT), Ha Van Thien Bao (Agent), and Nguyễn Tiến Sơn
(GUI animation and rendering). See [team and report responsibilities](report/README.md)
and [integration notes](docs/integration-status.md) for ownership and assistance.
The report, demonstration video and submission package remain separate deliverables.
