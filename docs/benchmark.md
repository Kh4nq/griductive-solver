# Benchmark and export contract

Run the default unavailable path:

```sh
uv run griductive benchmark puzzles/tutorial-3x3.json --output exports/baseline --seed 0
```

After implementing student backends, use the existing factory:

```sh
uv run griductive benchmark puzzles/tutorial-3x3.json --backend griductive.benchmark.backends:build_student_backend --output exports/tutorial --seed 0 --timeout 30
uv run griductive benchmark puzzles/regions-4x4.json --backend griductive.benchmark.backends:build_student_backend --output exports/regions --seed 0 --timeout 30
```

Today both paths truthfully report BACKEND_NOT_READY. No solver performance results
are available. `exports/` is ignored. The tests use named doubles only to verify
measurement plumbing, sizes, failure handling and export fields.

## Injection

`run_benchmark(path, *, backend_factory=None, seed=0, timeout_seconds=30.0) -> dict`
accepts a factory `(recorder: QueryRecorder, seed: int) -> BenchmarkBackend`.
`BenchmarkBackend(encoder, agent)` contains public backends only. The factory must
inject `recorder.wrap(real_solver)` into every Agent SAT path. See
[backends.py](../src/griductive/benchmark/backends.py). The seed is recorded and passed
to the factory; the current intended algorithms are deterministic.

The runner loads the puzzle through Controller and repeatedly applies one public
step. It measures encoding each observed public state, plus investigation and
Engine re-verification. Offline uniqueness and GUI animation are excluded. Keep
their measurements separate if added later.

## Field meanings

- `cnf_steps`: one size row per successfully encoded observed public revision,
  including the initial state and the solved state when reached within the budget.
- `primary_variables`: N*N; `auxiliary_variables`: declared CNF count minus primary
  count; `clauses`: number of generated clauses, including known units. Assumption
  units used for individual SAT queries are excluded from these base-KB sizes.
- `final_cnf`: last successfully encoded public state. On timeout/error it may
  precede the terminal game revision; its revision makes this explicit.
- `peak_cnf`: separate maxima of primary, auxiliary and clause counts over observed
  rows. They need not occur at the same revision.
- `sat_calls`: attempted calls through the wrapped solver. `completed_sat_calls`
  counts returned results that passed shape/model validation.
- `metrics_available`: true only when a supplied backend made recorded calls, all
  completed, and no unavailable outcome occurred. Missing or partial metrics use
  null counters, never invented zero measurements. Attempted/completed counts may
  still be available on an error.
- decisions, propagations, backtracks and solver_runtime_seconds sum completed
  per-call statistics only when metrics_available is true. See [stats](interfaces.md).
- `accepted_steps`: accepted Engine transitions, excluding initial cards and rejected
  verdicts. `runtime_seconds`: actual orchestration wall time, including load and
  encoding; it remains measurable even when the backend is unavailable.
- `terminal_state`: SOLVED, NO_FORCED_MOVE, INCONSISTENT, BACKEND_NOT_READY, TIMEOUT,
  CANCELLED, ERROR or an explicit submission rejection. `error` preserves exception
  type/message. Exceptions are never converted to UNKNOWN.
- environment includes Python, platform and package version. Config records budget
  and cost scope. Schema version and seed are present in every record.

Timeout is a total runner budget with a per-step remaining budget passed to the
backend. Backends must cooperate; an uncooperative Python call cannot be forcibly
interrupted by this infrastructure. GUI cancellation uses the same public contracts.

`export_results(record, output_dir)` writes `result.json`, `summary.csv` and
`cnf-steps.csv`. The summary keeps nested config/environment/error values as JSON
cells and uses empty CSV fields for null values. Use separate output directories
per case/config. Keep failures and timeouts in comparisons. Real experiment tables
and conclusions wait for real backends and a fixed puzzle set.
