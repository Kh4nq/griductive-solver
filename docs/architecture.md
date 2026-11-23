# Architecture notes

These notes describe the implemented foundation and the contracts for pending
student modules. [Implementation status](implementation-status.md) separates them.

## Data and state flow

```text
GUI -> Controller -> Engine [private Puzzle: all labels and clues]
                        |
                        +-> PublicState [metadata, known labels, revealed clues]
                                     |
                                     v
                            Agent -> Encoder -> CNF -> DPLL
                                     |
                              public classification
                                     |
Controller -> Engine acceptance -> RevealEvent -> public refresh and trace -> GUI

Offline full clues -> UniquenessChecker    (never a playing hint source)
```

`domain/models.py` holds immutable public values. `domain/contracts.py` holds
backend Protocols and reasoning results. `sat/models.py` holds formula/result values
without game imports. `game/puzzle.py` holds private cards and structural IO.
The import direction is toward these shared values, not from them toward services.

The loader converts input lists/dicts to frozen dataclasses and tuples. Board metadata
contains no card objects or clue references. Engine builds each PublicState from
only the visible cards. Sharing frozen metadata is safe; snapshots have no callback
or reference to the Engine. A highlighted cell exposes its ID, not its hidden clue.

## Mutation and evidence

Engine owns reveals, accepted step count, solved state and session/revision tokens.
Controller owns accepted trace entries and cancellation of its latest prepared work.
Agent owns investigation and query evidence. GUI owns presentation and animation.
No role increments another role's counters.

A verifier implements the public classification contract. Engine requests a complete
classification of all unresolved cells. UNKNOWN rejects as NOT_PROVABLE; a forced
opposite rejects as CONTRADICTED; an inconsistent KB blocks all verdicts. A hidden
label match alone never accepts a verdict. If a supposedly proved verdict differs
from the stored solution, Engine returns INVALID_PUZZLE without exposing that label.
Backend contract violations raise IntegrationError and leave the game unchanged.

An accepted Engine event contains the before/after tokens, one known verdict, that
card's clue and the accepted step number. Controller adds trace content from this
event only. Automatic steps keep both investigation and verification queries. Active
clue IDs describe context; they are not automatically a minimal proof or an unsat core.

## Delayed work

`prepare_reasoning()` captures public state and a cancellation Event. A GUI worker
calls `request_hint(work=work)` or `solve_one_step(work=work)`. Stop calls
`cancel_pending_work()`. Load and Restart cancel prepared work and create a new
session. Accepted moves increment revision. Hint results are checked again after
reasoning; Engine checks the token again before mutation. Even a backend that ignores
cancellation cannot apply an old result to a new session.

Reasoning runs outside the state lock. Engine guards atomic transitions with a lock.
Controller does not implement a thread pool or event loop. GUI schedules at most one
step at a time and checks response tokens before rendering. A long manual submission
should use prepared work too. Time limits and cancellation are cooperative backend
contracts, not a process-killing job framework.

## Independent work and integration

LOGIC starts with public snapshots and resolved regions. SAT starts with CNF only.
AGENT starts with abstract backends and public fixtures. GUI starts with Controller
and development responses. Only explicit demo/test wiring uses ScriptedPublicAgent;
ordinary wiring reports BACKEND_NOT_READY.

The first real integration checkpoint is one forced B1 verdict through the complete
reasoning path, then one accepted reveal in the GUI. Full no-guess play, offline
uniqueness and experiments remain pending. See [handoff](handoff.md).
