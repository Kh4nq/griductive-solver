# Project instructions

- Use clear English in all repository and GitHub content. Keep identifiers and enum values stable.
- This is a five-person student project. Khang owns shared models, interfaces, Engine,
  puzzle IO, regions, Controller, fixtures, integration tests and benchmark/export tools.
- LOGIC owns CNF encodings, direct semantic evaluators and extensions. SAT owns DPLL.
  AGENT owns entailment, hints, query traces and offline uniqueness. GUI owns the GUI.
- During foundation work, do not implement a teammate's algorithm or full GUI unless
  the user explicitly reassigns it. Keep readable TODOs and exact public contracts.
- Read `docs/interfaces.md` and the relevant `docs/tasks/<role>.md` before editing.
  Coordinate public type/signature/schema changes with the leader and affected roles.
- The playing Agent receives only PublicState, Encoder and SATSolver. Never pass an
  Engine, Puzzle, hidden labels, unrevealed clues or private-data callbacks to it.
- Only Engine owns game mutations. Controller orchestrates. GUI calls Controller only.
  SAT code must accept CNF without importing game or UI modules.
- Use frozen values and tuples for public snapshots. Keep session/revision checks on
  every delayed operation. A rejection cannot reveal a card or increment a counter.
- Default wiring must report BACKEND_NOT_READY until student backends exist. Never
  substitute hidden-label truth checks or a development double for logical proof.
- Use `uv sync --locked`, `uv run ruff check .`, `uv run ruff format --check .`,
  `uv run pytest -m "not handoff" -q` and `uv run pytest -m handoff -q`.
  Skipped handoff checks are pending work, not passing algorithm tests.
- Keep runtime dependencies small. Do not select a GUI toolkit for Engine work.
- Never reset user history, force-push, delete remote resources, add unknown authors,
  collaborators, CODEOWNERS or a license. Use focused branches and reviewed squash PRs.
- Do not create report sections or experiment claims now. `report/README.md` records
  only future responsibilities. Record evidence and limits in module docs.
