# Integration status

## Finalized implementation

Finalization started from ec6c470. It retains the card-flip
animation from PR #9 and the backdrop cache and idle frame rate from PR #10.
The game was later renamed Who Took the Sausages? and redrawn with the Tabletop
design, which replaced the classic view and its painted backdrops; the idle frame
rate remains. See [the port log](../design/dachshund/port-log.md).

- Normal mode uses the Controller with the Engine, Logic Agent, Sinz Sequential
  Counter and recursive DPLL. The Engine keeps hidden clues and verdicts.
- All seven normal-mode cases are playable. Riverside Pier has 25 cards and
  three initially open statements. Its older 5×5 fixture remains available
  as a read-only Demo layout and a diagnostic.
- The Stats notebook counts investigation and verification queries for the
  current Auto Solve run. The current KB sizes are cached per board revision.
  See [controls and checks](ui-preview.md).
- The experiment manifest freezes seven production and six benchmark-only
  cases. Independent clue truth, primary-only uniqueness and public solve
  results are recorded separately. The comparators are benchmark-only.
  See [measurement protocol](benchmark.md).

## Recursive DPLL

Production restores the recursive search from Lamnguyen-code's original
1cc7390, as required by Section 4.3 item 4. The iterative comparison uses
the explicit-stack search from 489d211. Both preserve branch order and share
the SAT mechanics and counters. A deep recursive call returns
`RECURSION_LIMIT` with available statistics. The production solver does not
switch algorithms or change Python's recursion limit.

## Verification

- Locked sync with the preview extra, Ruff lint and formatting, the local repository
  check, and the source and wheel build passed.
- The full Windows SDL suite passed 432 tests with zero skips. After changes
  to CLI import isolation and the stopped-run History refresh, 17 targeted
  tests passed. Normal and Demo launches passed three tests in a separate
  clean checkout. The snapshots and notebook were inspected at 1280×720
  and 1600×900. Screenshots remain in the ignored local directory.
- The [result notes](../experiments/results/README.md) record the measured
  source snapshot, outcome counts and limitations. Later CLI and UI changes
  did not change the headless experiment path.

## Remaining submission work

- Review the source, local launcher captures and experiment artifacts.
- Prepare the PDF report with team contributions, derivations, experiment
  tables and limitations, references, and the AI-use appendix.
- Record and share the Drive demonstration video. Verify sharing separately.
- Package and test the source and the report as required by the assignment.

## Assistance and references

Codex assisted with backend integration, case authoring, statistics,
verification, documentation and experiment tooling. Existing ImageGen artwork
and visual references are documented in the [preview guide](ui-preview.md#artwork).
No algorithms or puzzle files from outside the solver repository were copied
in this finalization.
