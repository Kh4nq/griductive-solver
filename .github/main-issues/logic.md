## Goal and owner role

LOGIC owns automatic CNF encoding, direct semantic evaluation and the two fixed
extensions: Criminal-count parity and region intersection support.
Assign this issue to yourself when permitted. No teammate account is assumed.

## Scope, inputs and outputs

- [LOGIC guide](https://github.com/Kh4nq/griductive-solver/blob/main/docs/tasks/logic.md)
- [Canonical contracts and examples](https://github.com/Kh4nq/griductive-solver/blob/main/docs/interfaces.md)
- Files: src/griductive/logic/encoder.py and semantics.py; tests/handoff/test_logic.py.
- Input: PublicState for encoding; Clue, complete assignment and BoardMetadata for evaluation.
- Output: EncodedKB with stable primary mapping; direct Boolean clue truth.
- [Puzzle format](https://github.com/Kh4nq/griductive-solver/blob/main/docs/puzzle-format.md)
- Project: https://github.com/users/Kh4nq/projects/3

## Dependencies and acceptance

Start independently with public fixtures and the leader's region resolver. Coordinate
auxiliary allocation and metrics with SAT/AGENT. Encode every core clue, parity,
empty regions and intersections. Add known verdict units. Use only revealed clues.
Compare direct truth with CNF satisfiability for each fixed primary assignment;
existentially quantify auxiliary values. Never copy a hand-written puzzle CNF.
Run the guide's baseline and handoff commands. An early PR should encode FACT and
known units, with tests, before adding the remaining clues.

## Phase checklist

- [ ] Contract/examples understood.
- [ ] First usable implementation / mock integration: FACT and known units.
- [ ] Real integration: all clue types through a real Agent/Controller step.
- [ ] Tests and report section: semantic/encoding evidence and derivation notes.
- [ ] Final review.

## Report duties and linked PRs

Later: variables, clue semantics, binary/counting derivations, extensions and tests.
Keep technical notes in the guide until the report phase. Use `Refs #N` in
incremental PRs and `Closes #N` only when the whole issue is complete.
Record blockers and PR links here.
