"""Check local onboarding links and each role's concrete starting surface."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ROLE_STARTS = {
    "logic": ("src/griductive/logic/encoder.py", "encode_public_state", "test_logic.py"),
    "sat": ("src/griductive/sat/solver.py", "solve", "test_sat.py"),
    "agent": ("src/griductive/agent/service.py", "classify_all", "test_agent.py"),
    "gui": ("src/griductive/ui/contract.py", "launch", "test_gui.py"),
}


def check() -> list[str]:
    errors = []
    markdown = [
        ROOT / "README.md",
        ROOT / "CONTRIBUTING.md",
        ROOT / "AGENTS.md",
        *sorted((ROOT / "docs").rglob("*.md")),
        *sorted((ROOT / ".github").rglob("*.md")),
        ROOT / "report/README.md",
    ]
    for path in markdown:
        if not path.exists():
            errors.append(f"Missing document: {path.relative_to(ROOT)}")
            continue
        text = path.read_text(encoding="utf-8")
        for target in re.findall(r"\[[^\]]*\]\(([^)]+)\)", text):
            if target.startswith(("https://", "http://", "#")):
                prefix = "https://github.com/Kh4nq/griductive-solver/blob/main/"
                if (
                    target.startswith(prefix)
                    and not (ROOT / target[len(prefix) :].split("#")[0]).exists()
                ):
                    errors.append(f"Broken repository link in {path.name}: {target}")
                continue
            if not (path.parent / target.split("#")[0]).resolve().exists():
                errors.append(f"Broken local link in {path.relative_to(ROOT)}: {target}")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    for heading in (
        "Quick start",
        "How the system works",
        "Start your task",
        "Module handoff",
        "Current status",
    ):
        if f"## {heading}" not in readme:
            errors.append(f"README lacks {heading}.")
    for role, (entry, method, test) in ROLE_STARTS.items():
        guide = (ROOT / f"docs/tasks/{role}.md").read_text(encoding="utf-8")
        issue = (ROOT / f".github/main-issues/{role}.md").read_text(encoding="utf-8")
        run = "uv run --locked --extra preview" if role == "gui" else "uv run"
        for label, found in (
            ("entry file", (ROOT / entry).exists()),
            ("method", method in guide and f"def {method}(" in (ROOT / entry).read_text()),
            ("input/output example", "## Input/output example and first deliverable" in guide),
            ("read order", "## Read in order" in guide),
            ("contract link", "../interfaces.md" in guide and "docs/interfaces.md" in issue),
            ("test command", f"{run} pytest tests/handoff/{test} -q" in guide),
            ("test file", (ROOT / f"tests/handoff/{test}").exists()),
            ("report notes", "## Future report notes" in guide),
            ("issue links guide", f"docs/tasks/{role}.md" in issue),
            ("phase checklist", "## Phase checklist" in issue),
        ):
            if not found:
                errors.append(f"{role.upper()} onboarding lacks {label}.")
    return errors


if __name__ == "__main__":
    problems = check()
    for problem in problems:
        print(problem)
    if problems:
        raise SystemExit(1)
    print(
        "Onboarding check passed: four roles, entry files, contracts, examples, checks and links."
    )
