## Goal

Khang owns the shared foundation and final integration. Keep this issue open until
real backends, the GUI and experiments have been integrated and reviewed.

## Owner role

LEADER. Assignee: Kh4nq.

## Scope and contracts

- [Leader guide](https://github.com/Kh4nq/griductive-solver/blob/main/docs/tasks/leader.md)
- [Interfaces](https://github.com/Kh4nq/griductive-solver/blob/main/docs/interfaces.md)
- Files: domain/, game/, application/, benchmark/, puzzles/, tests/, docs/ and .github/.
- Inputs: versioned puzzle JSON and public backend interfaces.
- Outputs: validated private puzzle, safe public state, accepted reveal events and measured exports.
- [Implementation evidence](https://github.com/Kh4nq/griductive-solver/blob/main/docs/implementation-status.md)
- Project: https://github.com/users/Kh4nq/projects/3

## Dependencies and acceptance

Foundation runs without student algorithms. Final integration depends on LOGIC,
SAT, AGENT and GUI. Require an early vertical slice: one real forced verdict
accepted through Controller and shown in the GUI. Then check the full no-guess
loop, public-data boundary, failure states, primary-only uniqueness and experiments.

## Phase checklist

- [x] Contract/examples understood: versioned public types and role guides prepared.
- [x] First usable implementation / mock integration: Engine and Controller development demo.
- [ ] Real integration: real Encoder/DPLL/Agent and GUI vertical slice.
- [ ] Tests and report section: foundation evidence exists; real experiment and report work remain.
- [ ] Final review: review all role PRs and verify the delivered application.

## Report duties and linked PRs

Later: planning, architecture, puzzle IO, state ownership, integration and experiments.
Write only implementation-backed descriptions. Do not write the report in this phase.
Use incremental PRs with `Refs #N`. Use `Closes #N` only after all phases pass.
Record blockers and PR links below as work proceeds.

Foundation evidence: 106 passing foundation tests; 30 pending student checks are
explicitly skipped. Lint, formatting and package build passed. The
[four-job CI run](https://github.com/Kh4nq/griductive-solver/actions/runs/45155395795)
passed on Windows/Ubuntu with Python 3.11/3.14. These checks do not complete the
pending real-backend integration, experiments or report work.
