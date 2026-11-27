"""Verify release documentation, the production case list, and frozen experiment records."""

import gzip
import json
import re
from collections import Counter
from hashlib import sha256
from pathlib import Path

from griductive.ui.cases import CASES

ROOT = Path(__file__).resolve().parents[1]
EXPERIMENTS = ROOT / "experiments"
RESULTS = EXPERIMENTS / "results"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def check_links():
    paths = (
        ROOT / "README.md",
        ROOT / "report/README.md",
        RESULTS / "README.md",
        *sorted((ROOT / "docs").rglob("*.md")),
    )
    for path in paths:
        text = path.read_text(encoding="utf-8")
        for target in re.findall(r"\[[^\]]*\]\(([^)]+)\)", text):
            local_path = target.split("#", 1)[0]
            if local_path and not local_path.startswith(("https://", "http://")):
                if not (path.parent / local_path).exists():
                    raise ValueError(f"{path.relative_to(ROOT)} has a broken link: {target}")


def check_corpus():
    entries = read_json(EXPERIMENTS / "manifest.json")["puzzles"]
    production = {f"puzzles/{case.puzzle}" for case in CASES}
    listed = {entry["path"] for entry in entries if entry["group"] == "production"}
    if len(production) != 7 or listed != production or len(entries) != 13:
        raise ValueError("The manifest must cover seven production cases and six studies.")

    checksums = {}
    for entry in entries:
        text = (ROOT / entry["path"]).read_text(encoding="utf-8")
        digest = sha256(text.encode("utf-8")).hexdigest()
        if digest != entry["sha256"]:
            raise ValueError(f"Frozen puzzle changed: {entry['path']}")
        checksums[entry["id"]] = digest
    if len(checksums) != len(entries):
        raise ValueError("Puzzle IDs must be unique.")
    return checksums


def check_results(checksums):
    environment = read_json(RESULTS / "environment.json")
    recorded_commit = environment["source_commit"]
    report = (RESULTS / "README.md").read_text(encoding="utf-8")
    if recorded_commit not in report or checksums != environment["corpus_hashes"]:
        raise ValueError("The results must identify their original source and corpus.")
    configurations = set(environment["configurations"])
    if configurations != {"A", "B", "C"}:
        raise ValueError("The recorded comparison must contain configurations A, B, and C.")

    with (RESULTS / "raw-runs.jsonl").open(encoding="utf-8") as stream:
        rows = [json.loads(line) for line in stream]
    schedule = {
        (case, config, mode, repeat)
        for case in checksums
        for config in configurations
        for mode, repeats in (("timing", 5), ("memory", 1))
        for repeat in range(1, repeats + 1)
    }
    runs = {(row["case"], row["configuration"], row["mode"], row["repeat"]) for row in rows}
    if runs != schedule or len(rows) != len(schedule):
        raise ValueError("The raw results must contain each scheduled run exactly once.")

    outcomes = Counter((row["mode"], row["terminal_state"]) for row in rows)
    if outcomes != {("timing", "SOLVED"): 195, ("memory", "SOLVED"): 37, ("memory", "TIMEOUT"): 2}:
        raise ValueError("The recorded outcomes differ from the completed experiment.")

    expected_steps = {row["run_id"]: row["accepted_steps"] for row in rows}
    with gzip.open(RESULTS / "traces/deductions.jsonl.gz", "rt", encoding="utf-8") as stream:
        for line in stream:
            trace = json.loads(line)
            if expected_steps.pop(trace["run_id"], None) != len(trace["accepted"]):
                raise ValueError("A deduction trace differs from the raw step count.")
    if expected_steps:
        raise ValueError("The deduction traces must cover all raw runs.")
    return len(rows)


if __name__ == "__main__":
    check_links()
    corpus = check_corpus()
    run_count = check_results(corpus)
    print(f"Release checks passed: documentation links, {len(corpus)} puzzles, {run_count} runs.")
