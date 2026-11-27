# Shared interfaces, version 1.0

Canonical Python definitions:
[public models](../src/griductive/domain/models.py),
[backend contracts](../src/griductive/domain/contracts.py),
[SAT values](../src/griductive/sat/models.py),
[Engine results](../src/griductive/game/engine.py), and
[Controller](../src/griductive/application/controller.py).
Coordinate public changes with the leader. Private helpers are implementation choices.

## Terms and values

Entailment means a statement is true in every assignment that satisfies the current
public knowledge base (KB). A single satisfying assignment is not a proof.
An assumption is a temporary literal added for one SAT call. It never changes the
base formula. CNF is an AND of clauses; each clause is an OR of signed variables.
Positive Ci means Criminal; negative Ci means Innocent.

| Meaning | Type and values |
| --- | --- |
| Card verdict | `Verdict`: CRIMINAL, INNOCENT |
| Board progress | `BoardStatus`: ACTIVE, SOLVED |
| Logical cell result | `Classification`: CRIMINAL, INNOCENT, UNKNOWN |
| SAT result | `SATOutcome`: SAT, UNSAT, TIMEOUT, RECURSION_LIMIT, CANCELLED, BACKEND_NOT_READY |
| Reasoning control | `ReasoningStatus`: READY, NO_FORCED_MOVE, INCONSISTENT, BACKEND_NOT_READY, TIMEOUT, RECURSION_LIMIT, CANCELLED, STALE, SOLVED |
| Verdict response | `SubmitStatus`: ACCEPTED, NOT_PROVABLE, CONTRADICTED, INCONSISTENT, BACKEND_NOT_READY, INVALID_INPUT, ALREADY_REVEALED, STALE, CANCELLED, TIMEOUT, RECURSION_LIMIT, INVALID_PUZZLE |
| Offline uniqueness | `UniquenessStatus`: ZERO, ONE, MULTIPLE, BACKEND_NOT_READY, TIMEOUT, RECURSION_LIMIT, CANCELLED |

Do not use UNKNOWN for a backend failure, timeout or inconsistent formula. Unexpected
backend errors raise exceptions. Benchmark captures them as ERROR records with type/message.

`BoardMetadata` contains puzzle ID/title, size and a row-major tuple of CellMetadata
(ID, name, occupation). Names are casefold-sorted in that order; coordinates remain
separate IDs. The primary mapping is `board.primary_variables`: A1=1, B1=2, through
the last cell, independent of name spelling. Auxiliary IDs start above N*N.

`PublicState` contains only board, token, known verdict tuple, revealed clue tuple,
board status and accepted_steps. `StateToken(session, revision)` identifies a snapshot.
Load/Restart use a new session and revision zero. Each accepted reveal adds one revision
and one accepted step. Initial reveals do not count as accepted deduction steps.
All nested public values are frozen dataclasses, enums, scalars or tuples.
Never attach a private object, hidden payload or Engine reference to one.

`Clue` fields are id, kind, targets, status, region, k, parity and optional text.
Unused fields are empty/None. [Puzzle format](puzzle-format.md) defines valid combinations.

## Backend signatures

`CancelCheck` is `Callable[[], bool]`. An optional timeout is a nonnegative per-call
budget in seconds; None means no deadline. Check cancellation before work and during
long searches. Return no partial assignment or partial classification after interruption.

```python
Encoder.encode_public_state(self, state: PublicState) -> EncodedKB

SemanticEvaluator.evaluate(
    self, clue: Clue, assignment: Mapping[str, bool], board_context: BoardMetadata
) -> bool

SATSolver.solve(
    self, cnf: CNF, *, assumptions: tuple[int, ...] = (),
    timeout_seconds: float | None = None, cancelled: CancelCheck | None = None
) -> SATResult

LogicAgent.classify_all(
    self, state: PublicState, *, timeout_seconds: float | None = None,
    cancelled: CancelCheck | None = None
) -> ClassificationBatch

LogicAgent.choose_next(
    self, state: PublicState, *, timeout_seconds: float | None = None,
    cancelled: CancelCheck | None = None
) -> NextMoveResult

UniquenessChecker.check(
    self, full_clues: tuple[Clue, ...], board_metadata: BoardMetadata, *,
    timeout_seconds: float | None = None, cancelled: CancelCheck | None = None
) -> UniquenessResult
```

Encoder returns `EncodedKB(cnf, primary_variables, active_clue_ids)`. Its variable map
must equal the board map. Active clue IDs are exactly the revealed clues in snapshot
order. Encode every revealed clue regardless of the owner's status. Known verdicts
become unit clauses. Use no hidden labels or unrevealed clues. Re-encoding the same
snapshot must be deterministic. Allocate auxiliary IDs without collisions.

Evaluator requires exactly the board cell IDs mapped to Boolean values. Reject missing,
extra or non-Boolean values with ValueError. It directly evaluates clue meaning and
does not call Encoder/SATSolver. Use the shared region resolver.

`CNF(variable_count, clauses)` declares IDs 1..variable_count even when some do not occur
in clauses. Clauses are tuples of integer literals. Zero, bool and out-of-range IDs
are invalid. Empty CNF is true; an empty clause is false. Duplicate literals and
tautological clauses are legal input. Assumptions follow the same literal rules;
contradictory assumptions mean UNSAT for this call. Inputs cannot be mutated.

`SATResult(outcome, assignment, stats)` has a tuple of exactly variable_count Boolean
values on SAT: index 0 is variable 1. Fill unused variables deterministically (False
is the suggested default). Other outcomes carry assignment=None. The helper
`validate_sat_result` checks model shape and satisfaction; it cannot certify UNSAT.

`SolverStats` resets per call, including repeated calls and assumptions:

- decisions: each attempted branch literal chosen by DPLL. Trying the opposite branch
  adds another decision. Assumption literals and completed unused values are not decisions.
- propagations: each newly assigned variable forced by a unit clause, including base
  units and temporary assumption units. Do not count a repeated assignment twice on
  the same search path. A new assignment after backtracking counts again.
- backtracks: each failed branch return to its parent decision. A root conflict has
  zero backtracks. Count each failed branch, including a final failed second branch.
- runtime_seconds: time inside this solve call, including assumption setup and model
  completion, measured with a monotonic clock. Counters are nonnegative integers;
  runtime is finite and nonnegative. Optional pure-literal elimination needs a separate
  documented counter or must be excluded from these counters consistently.

## Agent results and proof rules

`ClassificationBatch(token, status, cells=(), trace=None)` echoes the input token.
For READY, cells contains every unresolved cell exactly once in row-major order as
`CellClassification(cell_id, classification)`. UNKNOWN cells remain in this tuple.
Other statuses return an empty cells tuple. INCONSISTENT has priority.

First solve KB with no assumptions. If UNSAT, return INCONSISTENT. Otherwise, for
each unresolved primary Ci:

| KB with Ci | KB with not-Ci | Classification |
| --- | --- | --- |
| SAT | UNSAT | CRIMINAL |
| UNSAT | SAT | INNOCENT |
| SAT | SAT | UNKNOWN |
| UNSAT | UNSAT | Contract/inconsistency failure; do not produce a verdict |

Do not turn TIMEOUT/CANCELLED/BACKEND_NOT_READY into SAT or UNSAT. Classify every
unresolved cell before choosing. `NextMoveResult(token, status, move=None, trace=None)`
uses READY plus `Move(cell_id, verdict)` for the first forced row-major cell.
If none is forced, use NO_FORCED_MOVE and no move. A hint does not apply it.

`ReasoningTrace(step, active_clue_ids=(), queries=())` uses step=accepted_steps+1.
Each `SATQuery(assumptions, result)` records one actual call, including the empty
assumptions base check. Do not invent queries for doubles. Active clue IDs match
the input snapshot and are not a minimal proof or unsat core.

`VerdictVerifier.classify_all` has the same signature and invariants as Agent
classification. A real Agent can be injected directly into Engine. Engine trusts
this public logical contract, validates its shape, and checks the stored label only
after a verdict is classified as forced. The stored label never supplies proof.

Offline `UniquenessResult(status, witnesses=(), queries=())` counts assignments to
primary board variables only. ZERO has no witnesses; ONE has one primary Boolean
tuple; MULTIPLE has two distinct primary tuples. After the first SAT model, add one
blocking clause with the opposite of each primary value. Do not block auxiliary
values. A second UNSAT proves ONE; a second SAT proves MULTIPLE. Full clues may be
encoded through a synthetic PublicState with all clues and no known solution labels.
Offline results never become playing hints. Timeouts/cancellation carry no partial
uniqueness claim or witness set.

## Controller and Engine signatures

```python
Controller(agent: LogicAgent | None = None)
Controller.load_puzzle(self, path: str | Path) -> PublicState
Controller.get_public_state(self) -> PublicState
Controller.restart(self) -> PublicState
Controller.submit_verdict(
    self, cell_id: str, verdict: Verdict, *, expected: StateToken | None = None,
    timeout_seconds: float | None = None, work: ReasoningWork | None = None
) -> SubmitResult
Controller.get_clue_cells(self, revealed_clue_id: str) -> tuple[str, ...]
Controller.prepare_reasoning(self) -> ReasoningWork
Controller.cancel_pending_work(self) -> None
Controller.request_hint(
    self, *, work: ReasoningWork | None = None, timeout_seconds: float | None = None
) -> NextMoveResult
Controller.request_hint_evidence(
    self, *, work: ReasoningWork | None = None, timeout_seconds: float = 5.0
) -> HintEvidence
Controller.solve_one_step(
    self, *, work: ReasoningWork | None = None, timeout_seconds: float | None = None
) -> StepResult
Controller.get_trace(self) -> tuple[TraceEntry, ...]

GameEngine(puzzle: Puzzle, verifier: VerdictVerifier)
GameEngine.get_public_state(self) -> PublicState
GameEngine.restart(self) -> PublicState
GameEngine.submit_verdict(
    self, cell_id: str, verdict: Verdict, *, expected: StateToken,
    timeout_seconds: float | None = None, cancelled: CancelCheck | None = None
) -> SubmitResult
```

SubmitResult has status, state, English message, optional event and reasoning trace.
Only ACCEPTED has a `RevealEvent(before, after, known, clue, step)`. All rejections
leave state unchanged. INVALID_PUZZLE reveals no stored label or card. A bad backend
contract raises IntegrationError. A failed load leaves the current game unchanged.
Calling state-dependent methods before Load raises ValueError.

`StepResult(reasoning, submission=None)` applies at most one move. Controller
re-verifies an automatic choice before acceptance. The step budget is shared by
investigation and re-verification. The benchmark counts both sets of SAT calls.
`TraceEntry(event, reasoning)` combines investigation and
verification queries for an accepted automatic step. Engine owns step counts;
Controller records one event, not another counter increment.

`ReasoningWork(state, cancellation)` contains a public snapshot and Event. Prepare on
the GUI thread, run the call in a worker and render on the GUI thread. Check the
current token before displaying a worker result. Restart/Load invalidate old tokens
even if a backend ignores cancellation. Auto Solve schedules another one-step call
only after the previous result was handled. Stop cancels the prepared work.

The evidence endpoint uses the Agent's optional explain_move method. Evidence
reduction has a time budget and keeps any open verdict whose removal has not
been proved safe. The fallback uses the full public set only after recorded
queries establish consistency and rule out the opposite verdict. The two Hint
stages share the same snapshot token and leave the snapshot unchanged.

## Runnable examples

```sh
uv run python examples/public_contracts.py
uv run griductive inspect puzzles/tutorial-3x3.json
uv run griductive gui-fixtures puzzles/tutorial-3x3.json
```

In the tutorial initial snapshot, known is `(A1, INNOCENT)` and the sole clue is
FACT B1 CRIMINAL. Expected real classification: B1 CRIMINAL and all other unresolved
cells UNKNOWN. The default Controller returns B1 CRIMINAL as the first hint.

The SAT example `CNF(2, ((1, 2), (-1, 2)))` has models with variable 2 true.
Assumption `(-2,)` makes it UNSAT; assumption `(1,)` permits SAT. Running the same
base formula again must preserve its clauses and declared variable count.

For development only:

```python
from griductive.application.controller import Controller
from griductive.development.doubles import ScriptedPublicAgent, tutorial_script

controller = Controller(ScriptedPublicAgent(tutorial_script()))
initial = controller.load_puzzle("puzzles/tutorial-3x3.json")
work = controller.prepare_reasoning()
step = controller.solve_one_step(work=work)
assert step.submission.status.value == "ACCEPTED"
assert controller.get_public_state().accepted_steps == 1
```

This replays declared public responses. It does not derive a logical proof. GUI
fixtures include initial, accepted, not-provable, contradicted, inconsistent,
backend-not-ready and solved states. No private field exists in those responses.

## Measurement values

`Controller.knowledge_counts(state)` returns public KB sizes for that snapshot if
an encoder is configured. The GUI caches the values per board revision.
`StepResult.runtime_seconds` measures Controller investigation and re-verification
through the one-step return. The investigation and submission each carry a trace
when available. The accepted History trace already combines them, so callers
count either the two step traces or the combined History entry.
`RECURSION_LIMIT` preserves available work without accepting or disproving a verdict.
