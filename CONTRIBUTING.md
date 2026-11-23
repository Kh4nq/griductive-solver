# Contributing

Use English for code, comments, messages, docs, issues and PRs. Keep sentences short.
Read [README](README.md), your [role guide](docs/handoff.md), and
[interfaces](docs/interfaces.md) before changing code.

## Setup and baseline

Python 3.11 or later is required. The baseline uses CPython 3.11.7 and uv 0.13.1.

```sh
uv sync --locked
uv run ruff check .
uv run ruff format --check .
uv run pytest -m "not handoff" -q
uv run pytest -m handoff -q
```

The last command reports student acceptance checks separately. Skips have named
reasons. A skip is pending work. Do not skip foundation failures to make CI pass.

Without uv, create a venv and activate it. On Windows PowerShell:

```powershell
py -3.11 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e . pytest==8.4.2 ruff==0.14.6 jsonschema==4.25.1
python -m pytest -m "not handoff" -q
python -m ruff check .
```

On Linux/WSL, use `python3 -m venv .venv` and `source .venv/bin/activate`, then
the same pip/test commands. The pip path pins direct tools; use `uv sync --locked`
for the complete transitive dependency lock. No GUI toolkit is needed for baseline checks.

## Workflow

1. Choose your main issue in the [Project](https://github.com/users/Kh4nq/projects/3).
   Assign it to yourself when permitted. Keep other roles' issues unassigned.
2. Read its role guide and contracts. Run the baseline.
3. Create a branch named `<name>/<short-task>`, for example `khang/bootstrap-engine`.
4. Implement one useful deliverable. Add meaningful tests and short technical notes.
5. Open an early draft PR. A draft shares work before it is ready to merge.
6. Mark it ready when the checks pass. Link the issue, explain remaining work and ask
   for review. The leader reviews and merges.

One main issue covers several phases. Use several small PRs. Write `Refs #2` for
partial work on issue 2. Use `Closes #2` only when every phase of that issue is done.
Do not close an issue after its first usable example.

The early integration checkpoint is one real forced verdict from Encoder/DPLL/Agent,
accepted through Controller and shown in the GUI. Do this before final polishing.
Then complete the reveal loop, negative cases and experiments.

We use squash merge. The repository enables squash merge and disables merge commits
and rebase merge. Branch protection and required approvals are not configured.
Review remains a team workflow; do not claim GitHub enforces it.

Examples of small Conventional Commits:

```text
feat: add puzzle loader
fix: keep state unchanged on rejected verdict
test: compare DPLL with small truth tables
docs: explain temporary assumptions
```

Coordinate changes to `domain/models.py`, `domain/contracts.py`, `sat/models.py`,
the schema or Controller signatures with the leader and affected roles first.
Update contract examples, role checks and integration tests in the same PR.
Private helpers are your choice. Do not introduce a general framework for a small task.

Never commit secrets, venvs, caches, generated exports or personal logs. Keep
development doubles under `development/` or `tests/`. Do not enable one as a real backend.
Only the Engine applies reveals. Active clue IDs are context, not a minimal proof.

Report writing starts later. Keep implementation notes and actual check results in
the role guide. See [report responsibilities](report/README.md).
