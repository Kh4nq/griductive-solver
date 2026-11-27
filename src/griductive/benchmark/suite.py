"""Fixed experiment inputs and separate full-clue validation."""

import json
from math import isfinite
from pathlib import Path
from time import perf_counter

from griductive.agent.service import StudentUniquenessChecker
from griductive.benchmark.backends import build_student_backend
from griductive.benchmark.runner import export_results, run_benchmark, summary_record, write_summary
from griductive.domain.contracts import UniquenessStatus
from griductive.domain.models import Verdict
from griductive.game.puzzle import load_puzzle
from griductive.logic.encoder import StudentEncoder
from griductive.logic.semantics import StudentSemanticEvaluator
from griductive.sat.solver import StudentDPLL

PRODUCTION_CASES = (
    "puzzles/tutorial-3x3.json",
    "puzzles/watchmakers-row-3x3.json",
    "puzzles/orchard-gate-3x3.json",
    "puzzles/night-market-4x4.json",
    "puzzles/granary-crossing-4x4.json",
    "puzzles/canal-watch-4x4.json",
    "puzzles/riverside-pier-5x5.json",
)
DIAGNOSTIC_CASES = (
    "tests/fixtures/ambiguous.json",
    "tests/fixtures/inconsistent.json",
    "tests/fixtures/unique-stuck-3x3.json",
    "tests/fixtures/invalid-duplicates.json",
    "puzzles/regions-4x4.json",
)
LAYOUT_PREVIEWS = ("puzzles/riverside-preview-5x5.json",)


def validate_full_clues(path: str | Path, *, timeout_seconds: float) -> dict:
    """Use private data only in this offline validation, outside the gameplay timer."""
    report = {
        "timeout_seconds": timeout_seconds,
        "false_clue_ids": None,
        "status": "ERROR",
        "unique_solution_matches_labels": None,
        "uniqueness_sat_calls": None,
        "uniqueness_runtime_seconds": None,
        "error": None,
    }
    try:
        puzzle = load_puzzle(path)
        intended = {card.cell.id: card.solution == Verdict.CRIMINAL for card in puzzle.cards}
        clues = tuple(card.clue for card in puzzle.cards)
        evaluator = StudentSemanticEvaluator()
        report["false_clue_ids"] = [
            clue.id for clue in clues if not evaluator.evaluate(clue, intended, puzzle.board)
        ]
        checker = StudentUniquenessChecker(StudentEncoder(), StudentDPLL())
        started = perf_counter()
        try:
            result = checker.check(clues, puzzle.board, timeout_seconds=timeout_seconds)
        finally:
            report["uniqueness_runtime_seconds"] = perf_counter() - started
        report["status"] = result.status.value
        report["uniqueness_sat_calls"] = len(result.queries)
        if result.status == UniquenessStatus.ONE:
            expected = tuple(intended[cell] for cell in puzzle.board.cell_ids)
            report["unique_solution_matches_labels"] = result.witnesses[0] == expected
    except Exception as error:
        report["error"] = {"type": type(error).__name__, "message": str(error)}
    return report


def run_suite(
    output: str | Path, *, timeout_seconds: float, uniqueness_timeout_seconds: float, seed: int = 0
) -> list[dict]:
    """Write every outcome, including diagnostics that fail by design."""
    if not isfinite(uniqueness_timeout_seconds) or uniqueness_timeout_seconds <= 0:
        raise ValueError("Uniqueness timeout must be positive and finite.")
    destination = Path(output)
    summaries = []
    for group, inputs in (
        ("production", PRODUCTION_CASES),
        ("diagnostic", DIAGNOSTIC_CASES),
        ("layout_preview", LAYOUT_PREVIEWS),
    ):
        for path in inputs:
            record = run_benchmark(
                path,
                backend_factory=build_student_backend,
                seed=seed,
                timeout_seconds=timeout_seconds,
            )
            offline = validate_full_clues(path, timeout_seconds=uniqueness_timeout_seconds)
            record["suite_group"] = group
            record["offline_uniqueness"] = offline["status"]
            record["offline_validation"] = offline
            case_directory = Path(group) / Path(path).stem
            export_results(record, destination / case_directory)
            summaries.append(
                {
                    **summary_record(record),
                    "result_path": (case_directory / "result.json").as_posix(),
                }
            )
    (destination / "suite.json").write_text(
        json.dumps(summaries, indent=2) + "\n",
        encoding="utf-8",
    )
    write_summary(summaries, destination / "suite.csv")
    return summaries
