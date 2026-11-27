# LOGIC implementation brief

[Main issue #2](https://github.com/Kh4nq/griductive-solver/issues/2).
[Project](https://github.com/users/Kh4nq/projects/3). Return to [README](../../README.md).
Claim the issue when permitted; no teammate username is assumed.

## Read in order

1. [Interfaces](../interfaces.md): Encoder, evaluator, primary map and EncodedKB.
2. [Puzzle format](../puzzle-format.md): clue fields, parity and intersections.
3. `src/griductive/domain/models.py`, `domain/regions.py`, then `logic/encoder.py`
   and `logic/semantics.py`.
4. `tests/handoff/test_logic.py` and `examples/public_contracts.py`.

## Owned files and exact entry points

Implement `src/griductive/logic/encoder.py` and `logic/semantics.py`. Add focused
private helpers under `logic/` and tests under `tests/handoff/test_logic.py` or new
LOGIC test files. Shared types/schema/region resolution are leader-owned; coordinate
before changing them. Keep all six core kinds and the two fixed extensions.

```python
StudentEncoder.encode_public_state(self, state: PublicState) -> EncodedKB
StudentSemanticEvaluator.evaluate(
    self, clue: Clue, assignment: Mapping[str, bool], board_context: BoardMetadata
) -> bool
```

The [versioned contract](../interfaces.md) defines all invariants. In particular,
primary IDs remain row-major and known verdicts are units. No hidden clue enters
encoding. The direct evaluator must not call the encoder or solver.

## Input/output example and first deliverable

```sh
uv run python examples/public_contracts.py
uv run griductive inspect puzzles/tutorial-3x3.json
```

The initial state contains A1 INNOCENT and FACT B1 CRIMINAL. Primary map starts
`(("A1", 1), ("B1", 2), ("C1", 3))`. First deliverable: encode FACT and known units,
returning a CNF containing `(-1,)` and `(2,)`, active clue IDs `("clue-A1",)` and the
unchanged primary map. No auxiliary variable is needed for this first example.

For evaluator input, use the revealed FACT with a complete assignment mapping B1 to
True and all other cells to False. Expected output is True. Set B1 False and it is
False. These are expected acceptance values; the starter currently reports unavailable.

## Checks and acceptance

```sh
uv run ruff check .
uv run pytest tests/test_loader.py tests/test_regions.py -q
uv run pytest tests/handoff/test_logic.py -q
```

Loader/region checks are passing foundation checks. Handoff checks are future
acceptance tests and currently skip with a LOGIC TODO reason. They activate when
your implementations stop raising BackendNotReady.

For every primary assignment in small cases, compare direct expected truth and
evaluator output with the existence of an auxiliary assignment satisfying CNF.
Do not compare one arbitrary auxiliary assignment. The starter truth-table oracle
is test-only and caps auxiliary enumeration at 12; for larger encodings, coordinate
SAT-backed existential queries rather than weakening the check.

Cover FACT, SAME, DIFFERENT, all legal k boundaries for the three counting kinds,
empty regions, parity EVEN/ODD, neighbors excluding center and nested intersections.
Test k=0 and k=region size; no auxiliary ID may collide with a primary ID. Check
invalid assignments, deterministic encoding, known units and absence of hidden clues.
The supplied cases are a starting set, not a claim of complete algorithm validation.

## Dependencies and phases

1. Independently implement FACT and known units with fixtures; open a draft PR using `Refs #2`.
2. Add binary/counting types, direct evaluators and extensions, with truth-table tests.
3. Coordinate with SAT/AGENT to integrate one real accepted move early.
4. Complete all public-state tests and real puzzle checks; record counts and limits.
5. Final review, then the completion PR may use `Closes #2`.

You can start without SAT by exhaustively checking tiny CNFs in tests. Do not ship
that test oracle as a second solver. Use the leader's resolver rather than duplicating it.

## Future report notes

Own propositional mapping, clue semantics, at least one binary and one counting
derivation, extension definitions, encoding choices, variable/clause growth and
semantic validation evidence. Record actual examples now; write the report later.

## Finalization

Production retains the Sinz Sequential Counter. The benchmark-only
`CombinatorialEncoder` substitutes clauses over forbidden subsets, with
complemented literals for lower bounds. Both share clue validation, mapping,
region resolution, parity and known-verdict units. The baseline refuses a KB
over 50,000 clauses. Exhaustive tests compare the independent evaluator with
existential CNF truth for both encodings.
