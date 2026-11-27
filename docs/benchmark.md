# Reproducible benchmarks

Run from a clean repository checkout with the locked Python dependencies.

```sh
uv sync --locked
uv run --locked python experiments/scripts/validate_corpus.py
uv run --locked python experiments/scripts/run_experiments.py --output exports/finalization --timeout 30 --seed 2026
```

The runner records its source commit and verifies every corpus file against
`experiments/manifest.json`. It uses seven production cases (three 3×3, three
4×4, one 5×5) and six benchmark-only cases. Each size has one counting study
and one branching study. The manifest records clues, initial reveals, seeds,
normalized file hashes and validation. The build script documents the puzzle
construction. The first 5×5 counting draft timed out in corpus validation.
The construction was adjusted before freeze. Every comparison uses the same
13 frozen cases.

| Configuration | DPLL search | Cardinality constraints |
| --- | --- | --- |
| A, production | Recursive | Sinz Sequential Counter |
| B, SAT comparison | Iterative explicit stack | Sinz Sequential Counter |
| C, CNF comparison | Recursive | Combinatorial subsets |

All three use the real Engine, Controller and Agent. Both DPLL searches select
the smallest unresolved variable and try False first. C stops with
`RESOURCE_LIMIT` if a KB would exceed 50,000 clauses. Both solvers preserve
cancellation and timeout. A recursive depth failure is `RECURSION_LIMIT`.

## Protocol and fields

Each configuration uses the same seeded, shuffled case order. The three
configurations run serially. Each case has five timing runs followed by one
separate tracemalloc run, with a fresh Python process per run. The gameplay
budget is 30 seconds and includes loading and encoding. A separate process
guard is 105 seconds at the default settings. The memory run has the same
gameplay budget. tracemalloc reports peak Python-traced allocation rather than
total process RSS. It adds overhead, so its wall time stays out of timing
summaries. Power mode and system scheduling can affect short measurements.

| Field | Meaning |
| --- | --- |
| `cnf_steps` | Base CNF sizes by measured revision. Includes active clues and known verdict units. Temporary assumptions are omitted. |
| `initial_cnf`, `final_cnf`, `peak_cnf` | Revision 0, last measured revision, and independent per-field maxima. A failure can stop before the final board is measured. |
| `sat_calls`, `completed_sat_calls`, `conclusive_sat_calls` | Attempts, validated returns (including interruption), and SAT or UNSAT returns. All Agent queries and Engine rechecks are metered. |
| `decisions`, `propagations`, `backtracks` | Attempted branches, new unit assignments and failed branch returns. Sums include available terminal work. `metrics_available` identifies complete records. |
| `solver_runtime_seconds` | Sum of SAT call times, including normalization and complete model construction. |
| `gameplay_encoding_seconds`, `metric_encoding_seconds` | Sum of actual Agent encoding time and, separately, time re-encoding each snapshot for CNF size. |
| `runtime_seconds` | Wall time including load, public game loop, Agent/metric encoding, SAT, model validation and Engine updates. Excludes process startup, trace projection, offline uniqueness, export and GUI. |
| `accepted_steps` and traces | Actual reveals after the initial state. Accepted traces include step, active clues, SAT queries, verdict and newly revealed clue. Terminal traces retain available unsuccessful work. |
| `sat_result_digest` | Ordered digest of outcomes, validated complete models and search counts, excluding timing. A and B use identical formulas and assumptions. |

E1 uses A. E2 pairs A and B and E3 pairs A and C by case and repetition. A's
measurements are reused. Summary medians and inclusive-quartile IQRs use solved
timing runs with available measurements. Ratios use solved pairs. Every run,
including a failure, remains visible in the raw data and outcome counts.
Offline uniqueness has a separate 30-second budget and runs with configuration
A. Its timing includes full-clue encoding and both SAT queries, after loading
and independent truth validation.

## Evidence

The measured [finalization results](../experiments/results/README.md) include
all 195 timing runs and 39 allocation runs on the frozen corpus.

The runner writes `environment.json`, `raw-runs.jsonl`, `summary.csv`,
`summary.json`, `validation.json`, `diagnostics.json` and
`traces/deductions.jsonl.gz`. `environment.json` records the source commit,
versions, CPU, RAM, budgets, seeds, operating system and execution order.
The diagnostic file keeps invalid, inconsistent, ambiguous, unique-but-stuck
and preview cases apart from the comparison corpus. It separately records
synthetic cancellation, timeout, recursion-depth and encoding-limit checks.

For a quick check of the production cases and diagnostic fixtures, use
the original smaller exporter. It saves a result, trace and per-revision
CSV for each case.

```sh
uv run --locked griductive benchmark-suite --output exports/integration --seed 0 --timeout 30 --uniqueness-timeout 30
uv run --locked griductive benchmark puzzles/tutorial-3x3.json --backend griductive.benchmark.backends:build_student_backend --output exports/tutorial --timeout 30
```
