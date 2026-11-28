"""Verify that every shipped experiment case is valid and progressively playable."""

import json
from dataclasses import replace
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from griductive.application.controller import Controller
from griductive.benchmark.suite import PRODUCTION_CASES, validate_full_clues
from griductive.domain.contracts import ReasoningStatus
from griductive.domain.models import BoardStatus, Verdict
from griductive.game.engine import SubmitStatus
from griductive.game.puzzle import load_puzzle
from griductive.ui.tabletop.wording import clue_text

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("filename", PRODUCTION_CASES)
def test_production_case_schema_truth_uniqueness_and_reveal_loop(filename):
    path = ROOT / filename
    schema = json.loads((ROOT / "puzzles/schema-v1.json").read_text(encoding="utf-8"))
    Draft202012Validator(schema).validate(json.loads(path.read_text(encoding="utf-8")))
    validation = validate_full_clues(path, timeout_seconds=10)
    assert validation["error"] is None
    assert validation["false_clue_ids"] == []
    assert validation["status"] == "ONE" and validation["unique_solution_matches_labels"]

    puzzle = load_puzzle(path)
    names = {cell.id: cell.name for cell in puzzle.board.cells}
    for card in puzzle.cards:
        # New cases display their structured clues. Only the tutorial has authored text.
        clue = card.clue
        assert not clue.text or clue.text == clue_text(replace(clue, text=""), names)

    controller = Controller()
    state = controller.load_puzzle(path)
    remaining = len(state.board.cells) - len(state.known)
    for _ in range(remaining):
        before = state
        result = controller.solve_one_step(timeout_seconds=5)
        assert result.reasoning.status == ReasoningStatus.READY
        assert result.submission.status == SubmitStatus.ACCEPTED
        event = result.submission.event
        state = result.submission.state
        assert event.step == state.accepted_steps == before.accepted_steps + 1
        assert set(state.known) - set(before.known) == {event.known}
        assert set(state.revealed_clues) - set(before.revealed_clues) == {event.clue}
        trace = controller.get_trace()[-1]
        assert trace.event == event
        assert trace.reasoning.active_clue_ids == tuple(clue.id for clue in before.revealed_clues)
        assert len(trace.reasoning.queries) == 2 * (
            1 + 2 * (len(before.board.cells) - len(before.known))
        )
    assert state.status == BoardStatus.SOLVED
    assert controller.solve_one_step().reasoning.status == ReasoningStatus.SOLVED


@pytest.mark.parametrize(
    ("filename", "uniqueness", "terminal", "submit_status"),
    [
        ("ambiguous.json", "MULTIPLE", ReasoningStatus.NO_FORCED_MOVE, SubmitStatus.NOT_PROVABLE),
        ("unique-stuck-3x3.json", "ONE", ReasoningStatus.NO_FORCED_MOVE, SubmitStatus.NOT_PROVABLE),
        ("inconsistent.json", "ONE", ReasoningStatus.INCONSISTENT, SubmitStatus.INCONSISTENT),
    ],
)
def test_diagnostic_cases_keep_public_and_offline_results_separate(
    filename, uniqueness, terminal, submit_status
):
    path = ROOT / "tests/fixtures" / filename
    offline = validate_full_clues(path, timeout_seconds=10)
    assert offline["status"] == uniqueness
    if filename == "inconsistent.json":
        assert offline["false_clue_ids"] == ["clue-A1"]
        assert offline["unique_solution_matches_labels"] is False
    elif filename == "unique-stuck-3x3.json":
        assert offline["unique_solution_matches_labels"] is True

    controller = Controller()
    initial = controller.load_puzzle(path)
    assert controller.request_hint().status == terminal
    step = controller.solve_one_step()
    assert step.reasoning.status == terminal and step.submission is None
    known = {item.cell_id for item in initial.known}
    unopened = next(cell for cell in initial.board.cell_ids if cell not in known)
    assert controller.submit_verdict(unopened, Verdict.CRIMINAL).status == submit_status
    assert controller.get_public_state() == initial
    assert controller.get_trace() == ()


def test_night_market_regions_match_notebook_references():
    controller = Controller()
    controller.load_puzzle(ROOT / "puzzles/night-market-4x4.json")
    assert controller.get_clue_cells("clue-A1") == ("B1", "C1", "B2")
    assert controller.submit_verdict("B1", Verdict.CRIMINAL).status == SubmitStatus.ACCEPTED
    assert controller.get_clue_cells("clue-B1") == ("B2", "C2")
    assert controller.submit_verdict("B2", Verdict.INNOCENT).status == SubmitStatus.ACCEPTED
    assert controller.get_clue_cells("clue-B2") == ("A1", "B1", "C1", "A2", "C2", "A3", "B3", "C3")
