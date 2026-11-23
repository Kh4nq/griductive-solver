# Implementation status and evidence

This inventory describes the foundation delivered on 2026-11-23. It is not a report
or a claim that pending student algorithms passed. [Interfaces](interfaces.md) is
the contract source; [role guides](handoff.md) define the remaining work.

## Implemented foundation

| Area | Actual files | Evidence and limit |
| --- | --- | --- |
| Public models and backend contracts | `src/griductive/domain/models.py`, `domain/contracts.py`, `sat/models.py` | Frozen public values; separate enums; declared SAT universe/model checks. No solver implemented. |
| Puzzle IO/schema | `game/puzzle.py`, `puzzles/schema-v1.json` | Shape, board coverage, IDs, alphabetical names, bounds, region/k rules, duplicate keys/references; structural tests and JSON Schema sample checks. No semantic claim. |
| Regions/highlights | `domain/regions.py` | Row, column, 8-neighbors excluding center, distinct cells, bounded intersections and empty sets tested. Reference IDs expose no hidden clue. |
| Engine | `game/engine.py` | Initial/restart, forced public-verifier acceptance, all rejection paths, stored-label conflict, token guard and solved state tested using explicit doubles. |
| Controller | `application/controller.py` | Load/state/restart/verdict/highlight/hint/one-step, accepted trace ownership, prepared worker cancellation and stale-session tests. Toolkit-neutral. |
| CLI and public fixtures | `cli.py`, `development/doubles.py`, `development/gui_fixtures.py` | Headless public inspection and labeled demo; GUI responses for seven required states. Ordinary Controller has no development verifier. |
| Benchmark/export | `benchmark/runner.py`, `src/griductive/benchmark/backends.py` | Injected real-backend wiring, observed per-state/final/peak CNF sizes, query recording, explicit errors/unavailability, JSON/CSV tested. No real experiment measurements. |
| Team workflow | `.github/`, `docs/tasks/`, scripts | Five private issues and private Project; role/phase/status fields, onboarding briefs, templates and CI. See GitHub verification below. |

Paths in rows after the first are relative to `src/griductive/` unless explicitly
shown otherwise. Puzzle/example/docs paths are relative to the repository root.

## Deliberate stubs

| Role | Entry file and method | Current behavior |
| --- | --- | --- |
| LOGIC | `logic/encoder.py:StudentEncoder.encode_public_state` | Raises BackendNotReady |
| LOGIC | `logic/semantics.py:StudentSemanticEvaluator.evaluate` | Raises BackendNotReady |
| SAT | `sat/solver.py:StudentDPLL.solve` | Returns BACKEND_NOT_READY, no invented assignment |
| AGENT | `agent/service.py:StudentLogicAgent.classify_all`, `choose_next` | Returns BACKEND_NOT_READY with the input token |
| AGENT | `agent/service.py:StudentUniquenessChecker.check` | Returns BACKEND_NOT_READY |
| GUI | `ui/contract.py:launch` | Raises BackendNotReady; no toolkit chosen |

ScriptedPublicAgent is a development double that replays declared classifications
from public clue IDs. It never reads hidden labels or derives clue semantics. It is
used only in explicit demos/fixtures/tests. Benchmark size/stat doubles are test-only.
There is no hidden-label referee presented as a logical verifier.

## Verification evidence

On Windows, CPython 3.11.7 with uv 0.13.1:

- `uv sync --locked`: dependency environment reproduced from uv.lock.
- `uv run ruff check .` and `uv run ruff format --check .`: passed.
- `uv run pytest -m "not handoff" -q`: 106 implemented foundation cases passed.
- `uv run pytest -m handoff -q`: 30 future checks skipped with specific TODO reasons.
- `uv run pytest -q`: 106 passed, 30 skipped after the installed CLI regression check.
- `uv build --no-sources`: source distribution and wheel built successfully.
- [CI run for the foundation source](https://github.com/Kh4nq/griductive-solver/actions/runs/45155395795):
  all four jobs passed on Windows/Ubuntu with Python 3.11/3.14 at commit
  `ea44121a070594328b8c717abd7ec4d2347e8b68`.
- Headless inspect/demo/gui-fixtures/benchmark are covered by subprocess tests.
- JSON/CSV unavailable/error records and metered test-double runs are tested.

The 30 pending cases are LOGIC 10, SAT 12, AGENT 7 and GUI 1. Skips name their missing
implementation. They cover semantic/CNF existential truth checks, brute-force SAT
comparisons, assumptions, unknown/inconsistent states, real reveal loop, primary-only
uniqueness and GUI interactions. They are specifications, not completed features.

## Decisions and remaining validation

- Versioned schema 1.0; primary variables row-major; names sorted separately.
- PARITY and region INTERSECTION are the two fixed extensions. Region depth <=4.
- Engine owns all game changes. Public classification supplies proof; stored labels
  only detect an invalid puzzle/backend after proof. Rejections do not mutate.
- Session/revision checks reject delayed work; cancellation is cooperative.
- Automatic choices are re-verified. Recorded SAT costs include this work. Accepted
  traces combine investigation and verification but reveal a clue only once.
- No GUI runtime dependency. No production semantic evaluator, CNF encoder, DPLL,
  entailment or uniqueness algorithm is supplied by the leader foundation.
- Samples pass structural checks. Truth, uniqueness and real no-guess reveal
  solvability remain unverified by student algorithms, including the simple tutorial.
- Benchmark exports no invented CNF/SAT counters when unavailable. Offline uniqueness
  and animation are not part of solve timing. Hard process termination is out of scope.
- No report, experiment table or video has been created. `report/README.md` lists
  only future responsibilities. The assignment PDF was read locally and is not copied
  into the clean repository.

## Onboarding and remote evidence

Each of the four role guides was checked against README, canonical signatures and
its main issue for an entry file/method, input/output example, runnable fixture,
first deliverable and verification command. `scripts/check_onboarding.py` checks
local links and these required surfaces. No missing role-start dependency is hidden
in chat: fixtures allow all four roles to start independently.

The [private repo](https://github.com/Kh4nq/griductive-solver) and
[private Project](https://github.com/users/Kh4nq/projects/3) exist. All five role issues
are linked. Leader issue 1 remains In Progress/Integration, other roles Todo/Contract.
Remote head/file/privacy checks use `scripts/verify_delivery.py` after final push.
The setup script was rerun without duplicate issues, fields or Project membership.
The saved Team board layout and Status columns were read back. No manual GitHub
step remains. See [GitHub setup](github-setup.md) for URLs and recovery commands.
