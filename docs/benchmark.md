# Reproducible benchmarks

Run from the repository root. The suite uses the same deterministic
Encoder, DPLL and Agent for each case.

```sh
uv sync --locked
uv run --locked griductive benchmark-suite --output exports/integration --seed 0 --timeout 30 --uniqueness-timeout 30
```

| Group | Inputs |
| --- | --- |
| Production 3×3 | Village Square (tutorial), Watchmakers' Row, Orchard Gate |
| Production 4×4 | Night Market, Granary Crossing, Canal Watch |
| Diagnostic | Ambiguous, inconsistent, unique but stuck, duplicate cells, and the original region fixture |
| Layout preview | Riverside Pier (5×5), included for diagnosis |

`suite.json` and `suite.csv` list every outcome and the path to its individual
result under the output directory. Each case has `result.json` (including the
accepted deduction trace), `summary.csv`, and `cnf-steps.csv`. Results and
runtime data are ignored by Git. The suite records failures and continues.

Use the injectable single-case command for extra investigation.

```sh
uv run --locked griductive benchmark puzzles/tutorial-3x3.json --backend griductive.benchmark.backends:build_student_backend --output exports/tutorial --timeout 30
```

The single-case runner without `--backend` records a deliberately unmeasured
baseline. It has no SAT recorder available. It does not affect normal play.

## Gameplay fields

| Field | Meaning |
| --- | --- |
| `puzzle_id`, `board_size`, `initial_revealed` | Case ID from the loaded puzzle, side length, and number of open cards before deduction. These are empty if loading fails. |
| `cnf_steps` | One base CNF size per successfully measured public revision. Includes known-status units and active clues. Excludes temporary assumption units. Counts are per revision. |
| `initial_cnf` and `final_cnf` | Revision zero and the last measured snapshot. A timeout may prevent measuring the terminal revision. |
| `peak_cnf` | Independent maxima over observed revisions, with flat `peak_*` columns in CSV. These counts can come from different revisions. |
| `sat_calls`, `completed_sat_calls` | Calls attempted through the recorder and calls returning a validated result. Includes both polarities and the base query, plus acceptance rechecks and terminal investigations when attempted. |
| `decisions`, `propagations`, `backtracks`, `solver_runtime_seconds` | Sums of per-query statistics. One decision is one attempted branch, one propagation is a newly assigned unit, and a backtrack is one failed branch. Counters are null if measurements are missing or incomplete. A recorded TIMEOUT result can include partial search work. |
| `accepted_steps` and `deduction_trace` | Count and evidence for accepted reveals. Steps exclude the initially open cards and rejections. Each accepted entry contains its step, active clue IDs, SAT queries, verdict, and newly revealed clue. |
| `runtime_seconds` | Gameplay wall time. Includes loading, encoding observed CNFs, Agent encoding and SAT calls, recorder validation, and Engine/Controller processing. Excludes GUI animation, offline validation and export writes. |
| `terminal_state` and `error` | Solved, stuck, inconsistent, timeout, cancelled, unavailable, error, or explicit Engine rejection. Exceptions record type and message. |
| `environment`, `config`, `seed` | Measured Python/platform details, deterministic solver choices, cost scope, time budget and requested seed. The supplied solver does not use randomness. |

The gameplay timeout is a total cooperative budget. Each Auto Solve step receives
the remaining time. The Controller takes time already spent finding the move
out of the budget for the acceptance check. These are cooperative timeouts.

## Offline fields

The suite checks the full clue set after gameplay. It evaluates each clue
directly against the stored assignment, then measures the primary-only
uniqueness check. `offline_validation` records the independent time limit,
elapsed uniqueness time, SAT-call count, false clue IDs, and whether a unique
SAT witness matches the stored labels. A unique full-clue solution can still
stall when the initial public clues prove no move. Gameplay timing and counters
exclude all of these offline calls.
