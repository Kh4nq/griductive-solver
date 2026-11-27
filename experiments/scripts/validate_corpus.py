"""Validate and hash the fixed production and experimental puzzle corpus."""

import argparse
import json
from collections import Counter
from hashlib import sha256
from pathlib import Path

from jsonschema import Draft202012Validator

from griductive.benchmark.backends import build_student_backend
from griductive.benchmark.runner import run_benchmark
from griductive.benchmark.suite import PRODUCTION_CASES, validate_full_clues
from griductive.domain.models import ClueKind
from griductive.domain.regions import resolve_region
from griductive.game.puzzle import load_puzzle

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "experiments/manifest.json"
STUDY_CASES = tuple(
    f"experiments/corpus/{kind}-{size}x{size}.json"
    for size in (3, 4, 5)
    for kind in ("counting", "branching")
)


def digest(path):
    # Git may check out the same JSON with CRLF on Windows.
    return sha256(path.read_text(encoding="utf-8").encode("utf-8")).hexdigest()


def write_json(path, document):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(document, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def load_frozen_manifest():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    rows = manifest["puzzles"]
    if [row["path"] for row in rows] != list(PRODUCTION_CASES + STUDY_CASES):
        raise ValueError("The manifest no longer matches the 13 fixed puzzle paths.")
    for row in rows:
        if digest(ROOT / row["path"]) != row["sha256"]:
            raise ValueError(f"Corpus hash mismatch: {row['path']}")
    return manifest


def check_corpus(timeout_seconds):
    schema_file = ROOT / "puzzles/schema-v1.json"
    schema = Draft202012Validator(json.loads(schema_file.read_text(encoding="utf-8")))
    rows, verification = [], []
    for path in (*PRODUCTION_CASES, *STUDY_CASES):
        file = ROOT / path
        schema.validate(json.loads(file.read_text(encoding="utf-8")))
        puzzle = load_puzzle(file)
        stem = file.stem
        family = stem.split("-")[0]
        known = set(puzzle.initial_reveals)
        report = validate_full_clues(file, timeout_seconds=timeout_seconds)
        solve = run_benchmark(
            path, backend_factory=build_student_backend, timeout_seconds=timeout_seconds
        )
        if (
            report["status"] != "ONE"
            or report["false_clue_ids"]
            or not report["unique_solution_matches_labels"]
            or solve["terminal_state"] != "SOLVED"
        ):
            raise ValueError(
                f"Puzzle validation failed for {path}: {report}, {solve['terminal_state']}"
            )

        count_regions = [
            len(resolve_region(card.clue.region, puzzle.board))
            for card in puzzle.cards
            if card.clue.kind in (ClueKind.EXACTLY, ClueKind.AT_LEAST, ClueKind.AT_MOST)
            and 1 < card.clue.k < len(resolve_region(card.clue.region, puzzle.board)) - 1
        ]
        if family == "counting" and max(count_regions, default=0) < 9:
            raise ValueError(f"Counting study does not have a broad interior constraint: {path}")
        if family == "branching" and (not solve["decisions"] or not solve["backtracks"]):
            raise ValueError(
                f"Branching study did not exercise both decisions and backtracks: {path}"
            )

        lineage = (
            "Finalization. Two public clues jointly rule out the False branch; later "
            "relations, parity, and counts extend the deductions."
            if family == "branching"
            else "Finalization. Mixed known anchors make a broad count decisive; further "
            "overlapping counts, parity, and relations extend the deductions."
            if family == "counting"
            else "Finalization. Existing pier cast, original rows and linked verdicts."
            if stem == "riverside-pier-5x5"
            else "Existing production case from the published integration."
        )
        rows.append(
            {
                "id": stem,
                "path": path,
                "group": "production" if path in PRODUCTION_CASES else "benchmark-only",
                "design": family if path in STUDY_CASES else "production",
                "provenance": lineage,
                "seed": (
                    4800 + 10 * puzzle.board.size + (family == "branching")
                    if path in STUDY_CASES
                    else 4175
                    if stem == "riverside-pier-5x5"
                    else None
                ),
                "size": puzzle.board.size,
                "initial_revealed": len(known),
                "clue_templates": dict(
                    sorted(Counter(card.clue.kind for card in puzzle.cards).items())
                ),
                "largest_interior_count_region": max(count_regions, default=None),
                "sha256": digest(file),
                "validation": {
                    "schema": "valid",
                    "false_clues": 0,
                    "full_clue_primary_assignments": 1,
                    "matches_intended": True,
                    "public_progression": "SOLVED",
                },
            }
        )
        verification.append(
            {
                "id": stem,
                "offline": report,
                "terminal_state": solve["terminal_state"],
                "accepted_steps": solve["accepted_steps"],
                "decisions": solve["decisions"],
                "backtracks": solve["backtracks"],
            }
        )
    return {
        "hash_method": "SHA-256 over UTF-8 JSON with LF line endings",
        "puzzles": rows,
    }, verification


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--freeze", action="store_true", help="Write a new corpus manifest")
    parser.add_argument("--output", type=Path, help="Write detailed observed validation results")
    parser.add_argument("--timeout", type=float, default=30)
    args = parser.parse_args()
    if not args.freeze:
        load_frozen_manifest()
    manifest, checks = check_corpus(args.timeout)
    if args.freeze:
        write_json(MANIFEST, manifest)
    elif manifest != load_frozen_manifest():
        raise ValueError("The observed corpus metadata does not match the frozen manifest.")
    if args.output:
        write_json(args.output, checks)
    print(f"Validated {len(checks)} unique and progressively solvable cases.")


if __name__ == "__main__":
    main()
