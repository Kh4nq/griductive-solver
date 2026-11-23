# Team handoff

Start at [README](../README.md) and the
[private Project](https://github.com/users/Kh4nq/projects/3).

| Role | Main issue | Implementation guide | Start without other algorithms |
| --- | --- | --- | --- |
| LEADER | [#1](https://github.com/Kh4nq/griductive-solver/issues/1) | [leader](tasks/leader.md) | Engine/Controller development demo |
| LOGIC | [#2](https://github.com/Kh4nq/griductive-solver/issues/2) | [logic](tasks/logic.md) | Public snapshot and region fixtures |
| SAT | [#3](https://github.com/Kh4nq/griductive-solver/issues/3) | [sat](tasks/sat.md) | Tiny CNFs and exhaustive test oracle |
| AGENT | [#4](https://github.com/Kh4nq/griductive-solver/issues/4) | [agent](tasks/agent.md) | Public snapshots and injected response doubles |
| GUI | [#5](https://github.com/Kh4nq/griductive-solver/issues/5) | [gui](tasks/gui.md) | Public response scenarios and Controller |

The leader issue stays In Progress because real runtime integration and experiments
depend on the other roles. Other issues start Todo. A role assignment is not a
completion percentage. Unknown teammate assignees are intentionally unset.

## One source of truth

- Code models, schema and [interfaces](interfaces.md): versioned contracts/invariants/examples.
- Role guides: implementation order, files, exact checks, dependencies and report notes.
- Main issues: owner, phase checklist, current blockers, acceptance progress and linked PRs.
- Project: overview with Role, Phase and Status. Essential instructions never live only there.

Keep phase checkboxes honest. Contract understanding is checked by the role after
reading examples. Tests/report phase is not complete because a starter skip exists.
Record passing algorithm evidence after implementation, and write the report later.

## Early integration checkpoint

1. LOGIC encodes initial FACT B1 CRIMINAL and known A1 INNOCENT.
2. SAT answers the base check and temporary assumption queries.
3. AGENT classifies every unresolved cell and chooses B1 CRIMINAL.
4. Engine accepts it and reveals clue-B1 through Controller.
5. GUI renders one flip, updated known status and the accepted trace event.

Do this before completing visual polish or performance comparisons. Then finish all
clues, public ambiguity/inconsistency, full reveal loop, cancellation and offline
uniqueness. Incremental draft/normal PRs use `Refs #N`; the final complete task uses
`Closes #N`. Review and squash merge are the agreed workflow.

## Onboarding review

Each role guide links its issue and the canonical contract, identifies actual entry
files/methods, gives a runnable fixture/example and expected input/output, defines the
first deliverable, names checks and records future report responsibility. The local
check `python scripts/check_onboarding.py` verifies links, entry files and documented
commands. Human review also compares the guide's examples against code and main
issues. [Implementation status](implementation-status.md) records the result and limits.

Current unavoidable implementation dependencies are explicit: real AGENT integration
needs LOGIC and SAT; GUI real play needs AGENT. All four roles can begin with the
delivered fixtures. No chat history or private leader explanation is required.
