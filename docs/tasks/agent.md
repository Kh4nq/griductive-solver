# Deductive Agent notes

## Entry points

| Code | Responsibility |
| --- | --- |
| [service.py](../../src/griductive/agent/service.py) | `StudentLogicAgent.classify_all`, `choose_next`, `explain_move`; `StudentUniquenessChecker.check` |
| [explain.py](../../src/griductive/agent/explain.py) | `HintExplanation` and the choice of supporting clues |
| [_queries.py](../../src/griductive/agent/_queries.py) | Deadline, cancel check and SAT query record of one call |

Wire the real backends as `StudentLogicAgent(StudentEncoder(), StudentDPLL())`.
The default Controller provides both backends. An incomplete custom Agent reports
BACKEND_NOT_READY.

## Entailment queries

1. Encode the public state. Check the primary map and the active clue IDs.
2. Solve the base KB with no assumptions. UNSAT means INCONSISTENT.
3. For each unresolved cell in row-major order, assume `v`, then `-v`.

| KB with `v` | KB with `-v` | Result |
| --- | --- | --- |
| SAT | UNSAT | CRIMINAL |
| UNSAT | SAT | INNOCENT |
| SAT | SAT | UNKNOWN |
| UNSAT | UNSAT | `IntegrationError` |

A READY call with U unresolved cells makes `1 + 2U` queries.

## Deduction loop and tie-break

- `choose_next` classifies every cell, then takes the first forced one in row-major order.
- With no forced cell it returns NO_FORCED_MOVE. It never guesses.
- The Agent never changes the game. Controller applies one step. The Engine verifies it
  with the same Agent and reveals the clue. The benchmark runner or the GUI repeats steps.
- `Controller.get_trace()` holds the step number, active clue IDs, SAT queries
  (investigation and verification), verdict and newly revealed clue.

## Time budget and interruptions

- One deadline covers the SAT queries of one Agent call. Each solve gets the rest.
- Cancellation and the deadline are checked before every query.
- TIMEOUT, CANCELLED, RECURSION_LIMIT and BACKEND_NOT_READY return no proof.
  They are never read as SAT or UNSAT.

## Hint boundary and explanation

- The playing Agent receives `PublicState`, an Encoder and a SATSolver. A test checks
  that Agent modules import no game, application, development or UI module.
- Hints never use uniqueness results or stored labels.
- `explain_move(state, move)` solves the KB, then the opposite of the move. It then
  tries each revealed clue alone. If none suffices, it drops clues one at a time.
- Known verdicts always stay in the KB. At most `2 + 2n` queries for n revealed clues.
- Removing any listed clue loses the proof. The list has one clue whenever one suffices.
  With two or more clues it is not guaranteed to be the smallest.

## Uniqueness

- Offline only. It encodes all clues with no known verdicts or labels.
- Query 1 solves the formula. UNSAT means ZERO.
- Query 2 adds one clause blocking the primary values of the first model. UNSAT means
  ONE; SAT means MULTIPLE with two witnesses.
- Auxiliary variables are not blocked: they are encoder bookkeeping, not board values.

## Real query example

Tutorial, step 1, with the real Encoder and DPLL. Known: A1 INNOCENT. Active clue:
`clue-A1` (B1 is criminal). Variable 2 is B1, variable 3 is C1.

```text
assumptions  outcome  decisions  propagations  backtracks
()           SAT      0          2             0
(2,)         SAT      0          2             0
(-2,)        UNSAT    0          2             0
(3,)         SAT      0          3             0
...          17 investigation queries, then the same 17 for Engine verification

Verdict:          B1 CRIMINAL
New clue:         clue-B1 (FACT: C1 is innocent)
Hint explanation: clue-A1
```

## Evidence

Historical Agent checks on Linux x86_64, 2026-11-26:

- `ruff check` and `ruff format --check` passed.
- Python 3.11.16: `pytest -m "not handoff"` 281 passed; `pytest -m handoff` 58 passed,
  1 skipped (GUI).
- Python 3.14.10: `pytest` 339 passed, 1 skipped (GUI).
- Windows was not run locally. CI covers it on a pull request.

| Test file | Tests | Covers |
| --- | --- | --- |
| [test_agent.py](../../tests/handoff/test_agent.py) | 7 | Handoff acceptance: ambiguity, inconsistency, reveal loop, uniqueness |
| [test_agent_service.py](../../tests/test_agent_service.py) | 36 | Query order, tie-break, interruptions, import boundary, Controller loop |
| [test_agent_uniqueness.py](../../tests/test_agent_uniqueness.py) | 14 | Zero/one/multiple, primary-only blocking, 100 random clue sets against enumeration |
| [test_agent_explain.py](../../tests/test_agent_explain.py) | 22 | Single and combined clues, irreducibility, 60 random clue sets against enumeration |

Bugs were injected into temporary copies to check that tests detect them: blocking
auxiliary variables (4 tests failed), skipping the single-clue pass (5 failed) and
keeping redundant clues (3 failed).

`griductive benchmark` with `build_student_backend`, `--seed 0 --timeout 30`, Python
3.11.16. Runtime depends on the machine. CNF sizes are at the final public state.

| Puzzle | Terminal state | Steps | SAT calls | Decisions | Propagations | Backtracks | Primary / aux / clauses | Runtime (s) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| tutorial-3x3 | SOLVED | 8 | 160 | 0 | 824 | 0 | 9 / 0 / 18 | 0.0095 |
| regions-4x4 | NO_FORCED_MOVE | 2 | 147 | 0 | 513 | 0 | 16 / 0 / 8 | 0.0068 |

Offline uniqueness on the same puzzles:

| Puzzle | Result | Queries | Decisions | Propagations | Backtracks | Primary / aux / clauses |
| --- | --- | --- | --- | --- | --- | --- |
| tutorial-3x3 | ONE | 2 | 0 | 18 | 0 | 9 / 0 / 9 |
| regions-4x4 | MULTIPLE | 2 | 4 | 49 | 0 | 16 / 12 / 42 |

Enumeration with the semantic evaluator finds 16 solutions for regions-4x4. A2, B2,
C2, D2 and A3 vary. The stored labels are one of the 16.

## Known limitations

- The deadline starts after encoding, so encoding time is not counted.
- The Controller shares its Auto Solve step budget across investigation and verification.
- `SATQuery` stores only assumptions. It does not show the blocking clause of the
  uniqueness check or the clue subset of an explanation query.
- The uniqueness check does not compare its witness with stored labels.
- The historical examples above have limited search cost. See the
  [final experiments](../../experiments/results/README.md) for the full corpus.
