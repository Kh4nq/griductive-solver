# Griductive Solver

A Python learning project for no-guess grid deduction. This repository is being
bootstrapped for a five-person team. The shared contracts, puzzle loader, regions,
Engine and Controller are implemented. Student reasoning backends and GUI are stubs.

## Quick start

Use Python 3.11 or later and uv. Run commands from the repository root.

```sh
uv sync --locked
uv run python -c "from griductive.application.controller import Controller; print(Controller)"
uv run ruff check .
```

Detailed onboarding, runnable fixtures and foundation tests are being added in the
next foundation commit. No solver or semantic results are claimed in this commit.
