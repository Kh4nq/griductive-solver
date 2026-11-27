# Finalization measurements

Source snapshot: bc88e36ba48bb37162b20c1a315270eeb80bbf5c.
The run used CPython 3.11.7 and an Intel Core i5-10300H on Windows.
See [environment.json](environment.json) for the complete environment,
frozen case hashes, limits, seeds and execution order.

| Configuration | Timed solves | Allocation solves | Allocation timeouts |
| --- | ---: | ---: | ---: |
| A, recursive and sequential | 65/65 | 12/13 | 1 |
| B, iterative and sequential | 65/65 | 12/13 | 1 |
| C, recursive and combinatorial | 65/65 | 13/13 | 0 |

## Observations

- **E1.** All 13 cases solved in every timed production run and had exactly
  one matching full-clue assignment. Riverside Pier needed 22 deductions.
  Its median gameplay wall time was 6.34 seconds. Its public KB grew from
  20 auxiliary variables and 49 clauses to observed maxima of 153 and 419.
- **E2.** All 65 recursive/iterative timing pairs matched the ordered
  SAT outcome, validated model and search-counter digest. Median paired
  wall-time ratios (B/A) ranged from 0.94 to 1.88 across cases. The
  measurements show no consistent iterative speed advantage.
- **E3.** On the 5×5 counting case, median gameplay wall time fell from
  18.97 s in A to 3.01 s in C. Peak auxiliary variables fell from 184 to
  23 while peak clauses rose from 498 to 527. The 3×3 and 4×4 counting
  cases also used fewer auxiliary variables and more clauses in C. The
  A and B allocation timeouts on the 5×5 counting case are preserved.
  Their measured peaks describe partial runs and cannot be compared with
  the completed C allocation run as full-run peaks.
- **E4.** The ambiguous case and the unique-but-stuck case both blocked
  public deduction. The inconsistent fixture was detected from public
  knowledge and the invalid fixture failed loading. Both solvers returned
  explicit timeout and cancellation statuses. On the 1,050-decision
  synthetic chain, recursive DPLL reached its depth limit and iterative
  DPLL returned a valid SAT model. A synthetic “exactly 12 of 25” region
  triggered the combinatorial clause budget.

These are observations of this corpus and environment. Small samples,
system scheduling and tracemalloc overhead limit the comparison.

## Files

- [raw-runs.jsonl](raw-runs.jsonl) contains all 234 records and per-revision CNF sizes.
- [summary.csv](summary.csv) and [summary.json](summary.json) contain timing,
  memory and comparison summaries. Runtime summaries use medians and
  inclusive-quartile IQRs on solved timing runs.
- [validation.json](validation.json) records independent truth, full-clue
  uniqueness and progressive completion. [diagnostics.json](diagnostics.json)
  keeps negative fixtures and the synthetic checks outside the corpus.
- [traces/deductions.jsonl.gz](traces/deductions.jsonl.gz) holds accepted and
  available terminal traces keyed by raw run ID.
- The [frozen manifest](../manifest.json), [runner](../scripts/run_experiments.py)
  and [methodology](../../docs/benchmark.md) document reproduction.
