# Assignment checklist

Reviewed all nine pages of *CSC14003 Introduction to Artificial Intelligence,
Project 2 - Griductive Solver* (`AI - Project 2.pdf`). Section numbers below
refer to that PDF. A pass records evidence from this integration, with the
test and benchmark commands in the [README](../README.md) and [benchmark guide](benchmark.md).
The 3+3 case count is our project target. The assignment asks for several cases
of each size.

## Mandatory implementation and experiments

| PDF section | Requirement | Status | Evidence | Remaining action |
| --- | --- | --- | --- | --- |
| §1, §2.2 | Reveal by logical entailment only | PASS | Real progressive runs in `tests/test_production_cases.py` and `tests/test_agent_service.py`. Stuck and inconsistent cases terminate without extra reveals. | None |
| §2.1 | Square grid, lettered columns, numbered rows, alphabetical display names | PASS | `tests/test_loader.py` and `tests/test_regions.py` test normalized row-major IDs and name order. The launcher renders those card IDs. | None |
| §2.1 | One structured clue and hidden verdict per card, with some initially visible | PASS | Schema and production cases verified in `tests/test_production_cases.py`. `tests/test_engine_controller.py` checks public snapshots and progressive reveals. | None |
| §2.1 | Revealed clues true regardless of owner verdict. Occupations and names are display metadata | PASS | Independent semantic evaluation of every clue in the six cases. The encoder operates on coordinates and structured clue fields. See `tests/test_production_cases.py` and `tests/handoff/test_logic.py`. | None |
| §2.1 | Row, column, eight-direction neighbors excluding center, and distinct explicit cells | PASS | `tests/test_regions.py` covers boundary and interior neighbors, other regions and validation. The Night Market tests check resolved references. | None |
| §2.2, §4.1 | Accept a proved verdict and reveal one card and its clue. Reject without mutation and distinguish `NOT_PROVABLE` and `CONTRADICTED` | PASS | `tests/test_agent_service.py`, `tests/test_production_cases.py` and normal launcher tests exercise accepted, unknown and opposite verdicts. | None |
| §2.2, §4.4 | Exactly one complete primary assignment for each playable case | PASS | Offline checks find one primary assignment matching the stored labels for all six production cases. The solve-loop tests verify progressive completion separately. | None |
| §3.1, §4.2 | One Boolean per character, True for Criminal. Deterministic map and separate auxiliaries | PASS | `tests/handoff/test_logic.py` checks map stability, status units and disjoint auxiliary IDs. | None |
| §3.2 | FACT, SAME, DIFFERENT, EXACTLY, AT_LEAST, AT_MOST | PASS | `tests/handoff/test_logic.py` compares expected truth, direct evaluation and existential CNF satisfiability. | None |
| §3.2 | At least two distinct extensions | PASS | PARITY and INTERSECTION are checked by the logic and region tests and appear in production cases. | None |
| §3.2, §4.2 | Validate clue parameters, referenced cells and regions, and integer counts within the region | PASS | `tests/test_loader.py`, `tests/test_regions.py` and `tests/handoff/test_logic.py` cover invalid and boundary inputs. EXACTLY with zero is covered. | None |
| §3.3, §4.2 | Generate CNF automatically for active clues and include known verdict units. Keep hidden labels and clues out of the KB | PASS | `tests/handoff/test_logic.py` checks automatic encoding, known units and exclusion of hidden clues. The production loop recompiles public snapshots. | None |
| §3.3, §4.2 | Report primary-variable, auxiliary-variable and clause counts | PASS | `benchmark-suite` exports initial, final and maximum sizes and observed per-revision counts. `tests/test_benchmark_suite.py` checks the definitions. | None |
| §3.4, §4.4 | Check base consistency and classify every unresolved character by entailment | PASS | `tests/test_agent_service.py` exercises both assumption polarities and the assignment example. Diagnostic cases verify UNKNOWN and INCONSISTENT handling. | None |
| §4 | Python, self-implemented main algorithms and clear organization | PASS | CNF encoding, DPLL and entailment run from repository Python modules. Pygame renders the GUI. Locked sync, Ruff and the combined tests exercise those implementations without an external SAT solver. | None |
| §4.1 | GUI shows coordinates, names, professions, open clues, known statuses and closed cards | PASS | Native Pygame launcher at 1280×720 and 1600×900. Occupation appears in selected-card details. See [preview guide](ui-preview.md). | None |
| §4.1 | Select a revealed clue and highlight all referenced or counted cells | PASS | Native launcher tests select clues and verify references, including Night Market's intersection. `tests/test_production_cases.py` verifies a full eight-neighbor highlight. | None |
| §4.1 | Load, Restart, Hint and Auto Solve. Hint identifies a provable character and/or a relevant clue | PASS | Native launcher tests load the case files from the menu, check Hint without reveal, and complete Auto Solve. Stop, Leave and Restart invalidate pending work. | None |
| §4.1, §4.4 | Engine owns private puzzle data. Gameplay Agent and hints see public knowledge only | PASS | `tests/test_agent_service.py` checks Agent imports, and `tests/test_engine_controller.py` checks public snapshots and unrevealed clues. Offline validation calls a separate service. | None |
| §4.2 | Independent direct semantic evaluator for every required template | PASS | Direct truth tables are compared against existential CNF results in `tests/handoff/test_logic.py`. The evaluator does not call the encoder. | None |
| §4.3 items 1–3 | Unit propagation, conflict detection and deterministic variable selection | PASS | `tests/test_sat_solver.py` checks root and branch conflicts, decision counters, repeatability and exhaustive truth tables. | None |
| §4.3 item 4 | Recursive branching and backtracking | PARTIAL | `_Search.search` uses explicit stack frames for depth-first DPLL, tries False then True, and restores parent state on conflict. The deep-decision regression verifies operation beyond Python's recursion limit. | Confirm whether explicit-stack simulation satisfies the instructor's wording. |
| §4.3 items 5–6 | SAT with a complete assignment or UNSAT. Decisions, propagations, backtracks and runtime | PASS | `tests/test_sat_solver.py` covers declared unused variables, UNSAT and exact branch counters. The suite independently sums per-query stats. | None |
| §4.4 | Choose the first forced move deterministically and continue until solved or another terminal state | PASS | Agent tests check row-major selection. Real Controller and GUI paths iterate one accepted move at a time and preserve stuck, inconsistent, timeout and error outcomes. | None |
| §4.4 | Deduction trace contains step, active clue IDs, SAT queries, verdict and newly revealed clue | PASS | `Controller.get_trace` and per-case `result.json` tie those fields to accepted changes. The benchmark test checks query counts and production tests check clue IDs. | None |
| §4.4 | Separate full-clue uniqueness check | PASS | `tests/test_agent_uniqueness.py` compares primary-only blocking with exhaustive enumeration. `unique-stuck-3x3` demonstrates that full uniqueness does not ensure public progress. | None |
| §4.5 | Evaluate several playable 3×3 and 4×4 cases and record required solve metrics | PASS | The fixed suite runs three cases of each size with the same configuration and writes real JSON and CSV under `exports/integration/`. See [measurement definitions](benchmark.md). | Prepare the report's tables and interpretation. |
| §4.5 | Preserve unsuccessful outcomes. Use the same cases for any comparisons | PASS | The suite retains errors, inconsistent and stuck cases and reports timeouts. All cases use the same backend. No algorithm comparison is part of this run. | None |

## Mandatory report, video and submission

| PDF section | Requirement | Status | Evidence | Remaining action |
| --- | --- | --- | --- | --- |
| §4.6 | Well-formatted PDF with team responsibilities, assigned tasks and fair completion percentages | MISSING | Roles are documented in `AGENTS.md` and `report/README.md`. Final contribution figures and PDF were not produced in this integration. | Team reviews contribution evidence and writes the report. |
| §4.6 | Problem formulation with variables, clue semantics, KB and reveal protocol | PARTIAL | [Interfaces](interfaces.md) and [architecture](architecture.md) provide technical notes. | Include the formulation in the report. |
| §4.6 | CNF derivations for at least one binary and one counting clue | MISSING | Encoder and verified examples exist. The report derivations are pending. | Write and check both derivations. |
| §4.6 | Explain DPLL, entailment, uniqueness and deduction loop | PARTIAL | The implemented algorithms and tests are available. The DPLL wording question is recorded here. | Add report explanations and confirm the interpretation. |
| §4.6 | Present experiment tables/charts, observations, failures and limitations | PARTIAL | Actual exports and measurement definitions are available. | Turn the exports into factual report figures and discuss failures. |
| §4.6 | References and appendix with AI-use details and example prompts | PARTIAL | [Integration notes](integration-status.md) and [art notes](ui-preview.md#artwork) identify known use and references. | Compile references, prompt examples and the team's actual AI usage. |
| §4.7 | Approximately 5–10 minutes showing the GUI, manual play and solver play. English or Vietnamese narration or subtitles | MISSING | Native GUI checks were performed. The video was not produced. | Record and narrate or caption both play paths. |
| §4.7 | Google Drive link accessible to anyone with the link, verified incognito. Use Drive for the demo | NOT VERIFIED | The video and sharing link are pending. | Upload to Drive and verify the link privately, then put it in the report. |
| §5 | Source and report in a ZIP or RAR named with member IDs. Include run instructions, dependencies and demo link | MISSING | Source, README and locked dependencies are present. The final report and archive are pending. | Assemble and test the named package from a clean extraction. |
| §5 | Use a Drive link if the archive exceeds 20 MB. Leave it unchanged after the deadline | NOT VERIFIED | No final archive or submission was produced in this integration. | Check final size, sharing and deadline instructions. |
| §6 | Group work, approximate duration and academic integrity. Be ready to explain AI-assisted work | NOT VERIFIED | Role ownership and known AI assistance are noted. Schedule, authorship and submission compliance need team review. | Verify contributions, references, schedule and understanding before submission. |

## Optional improvements and permitted choices

| PDF section | Item | Status | Evidence | Remaining action |
| --- | --- | --- | --- | --- |
| §2.1, §3.2 | Natural-language display and optional rendering of NO as EXACTLY zero | PASS | The GUI generates English clue text from structured fields. Zero-count clues use explicit counts. | None |
| §4.3 | Pure-literal elimination or advanced branching heuristics | MISSING | The solver uses first-unit propagation and the smallest unresolved variable ID. | Optional. |
| §4.3 | Direct assumptions or temporary unit clauses | PASS | `StudentDPLL.solve` accepts immutable assumptions and normalizes them to temporary units. Isolation is tested. | None |
| §4.5 | Playable 5×5 stress case | MISSING | Riverside Pier is a layout preview. Its diagnostic result is MULTIPLE and NO_FORCED_MOVE. | Optional. Design and verify a different 5×5 case if needed. |
