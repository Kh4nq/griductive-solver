# Last Lantern integration status

## Review state

- Local review branch is `local/last-lantern-integration`. The clean UI at
  `5b990c9` is the recoverable checkpoint. Upstream `main` at `d0454e2`
  merged without conflicts using `--no-commit`. The merge remains pending for
  review. No new checkpoint or integration commit was needed.
- Normal play uses the default Controller, which constructs `StudentLogicAgent`
  with `StudentEncoder` and `StudentDPLL`. The Engine passes only public
  snapshots. The UI never reads the full clue set or hidden solution.
- Normal mode offers all six production cases through the area menus.
  Demo scripts Village Square verdicts. Riverside Pier stays a read-only preview.
- Hint uses the Agent's explanation method to show sufficient public evidence
  first. Show next step identifies the target and verdict for that same state.
  See [preview controls](ui-preview.md).
- Auto Solve rechecks each verdict against the same public state before accepting
  it. Hint and recheck share the step budget. The UI runs reasoning in a worker,
  with cancellation and session/revision checks through Controller and Engine.
- The fixed benchmark suite measures the real reveal loop and checks full-clue
  uniqueness separately. Six production cases pass structural, truth,
  uniqueness and progressive-play checks. See [benchmark commands](benchmark.md).

## Play-test follow-up

- All production cases load through the area menus. Completion is saved by
  puzzle ID in the ignored local progress file.
- Cards show professions in place. Details keeps long clues readable. Marks
  are UI notes and stay outside the Controller and its public snapshot.
- The native Windows launcher verified both Hint stages, cancellation after
  Close, Restart, Leave, Load, and starting Auto Solve. The prior solver,
  benchmark, and deduction tests still pass.

## Prior integration verification

- Locked sync with the preview extra, Ruff lint and format validation, the
  onboarding check, and the source and wheel build passed on Windows with
  CPython 3.11.7.
- Pytest passed 294 foundation checks and 67 handoff checks with zero skips.
  The native SDL Windows test harness drove normal and Demo mode at 1280×720
  and 1600×900. It checked the real first reveal, Hint, manual rejections,
  Auto Solve completion, Restart, Leave, Stop, Load and clue references.
  Both launch commands also opened standalone native windows.
- Rendered screenshots were inspected for the normal Village Square reveal,
  Night Market intersection highlights, and the Riverside layout. Captures
  are local under `.local/last-lantern-integration/`.
- The run at `exports/integration/` recorded six solved production cases and
  six diagnostic or layout outcomes. The production cases each had one
  matching offline solution. Night Market used 14 reveals and 448 recorded
  gameplay SAT calls. Riverside and the old region fixture stalled. The
  unique-but-stuck fixture also stalled despite offline uniqueness.

## Open requirement interpretation

Section 4.3 item 4 says “recursive branching and backtracking.” The merged DPLL
uses an explicit stack to simulate recursive depth-first search. Each frame stores
the parent clauses and assignment and the branch already tried. Conflicts pop
frames and retry the second branch before returning failure to the parent. This
preserves deterministic False-first behavior and protects against Python recursion
limits. The deep-branch regression remains in `tests/test_sat_solver.py`.
Instructor acceptance of the explicit-stack interpretation has not been confirmed.

## Remaining submission work

- Ask the instructor about Section 4.3 wording and record the answer.
- Play-test the current build and review the case data and experiment results.
- Write the PDF report with checked contributions, derivations, experiment
  tables and limitations, references, and an AI-use appendix.
- Record and share the Drive video. Check access in a private browser and include
  its link in the report.
- Package the source and report with the member IDs, test the extracted archive
  and handle the 20 MB rule before submitting.

## Assistance and references

Codex assisted with backend wiring, original case authoring, the assignment
audit, test coverage, documentation, and benchmark exports. The three area
scenes and portrait samples from the existing UI were generated with ImageGen.
The teammate repository was read-only and its algorithms were not imported.
The Griductive website and *The Case of the Golden Idol* informed earlier
interaction and portrait design. See [artwork notes](ui-preview.md#artwork).
