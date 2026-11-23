import copy
import json
from pathlib import Path

import jsonschema
import pytest

from griductive.domain.models import PuzzleValidationError
from griductive.game.puzzle import load_puzzle, parse_puzzle

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("name", ["tutorial-3x3.json", "regions-4x4.json"])
def test_samples_match_schema_and_loader(name):
    data = json.loads((ROOT / "puzzles" / name).read_text())
    schema = json.loads((ROOT / "puzzles/schema-v1.json").read_text())
    jsonschema.Draft202012Validator.check_schema(schema)
    jsonschema.validate(data, schema)
    puzzle = parse_puzzle(data)
    assert len(puzzle.cards) == puzzle.board.size**2


@pytest.mark.parametrize(
    "change",
    [
        lambda d: d.update(schema_version="2.0"),
        lambda d: d.update(size=True),
        lambda d: d.update(size=0),
        lambda d: d.update(size=27),
        lambda d: d.update(extra="bad"),
        lambda d: d.update(cards=d["cards"][:-1]),
        lambda d: d["cards"][1].update(id="A1"),
        lambda d: d["cards"][1].update(name="Alice"),
        lambda d: d["cards"][1].update(name="Aaron"),
        lambda d: d["cards"][1].update(occupation=""),
        lambda d: d["cards"][1].update(solution="UNKNOWN"),
        lambda d: d.update(initial_reveals=["A1", "A1"]),
        lambda d: d.update(initial_reveals=["D1"]),
        lambda d: d["cards"][1]["clue"].update(id="clue-A1"),
        lambda d: d["cards"][0]["clue"].update(targets=["D1"]),
        lambda d: d["cards"][0]["clue"].update(targets=["A1", "A1"]),
        lambda d: d["cards"][0]["clue"].update(k=1),
        lambda d: d["cards"][0]["clue"].update(kind="NO"),
        lambda d: d["cards"][0].update(clue=None),
        lambda d: d.update(initial_reveals="A1"),
    ],
)
def test_malformed_puzzles_rejected(puzzle_data, change):
    data = copy.deepcopy(puzzle_data)
    change(data)
    with pytest.raises(PuzzleValidationError):
        parse_puzzle(data)


@pytest.mark.parametrize("k", [-1, 1, True, 0.0, "0"])
def test_empty_count_only_allows_integer_zero(puzzle_data, k):
    puzzle_data["cards"][0]["clue"] = {
        "id": "empty",
        "kind": "EXACTLY",
        "k": k,
        "region": {"kind": "CELLS", "cells": []},
    }
    with pytest.raises(PuzzleValidationError):
        parse_puzzle(puzzle_data)


def test_structural_validation_is_not_semantic_validation():
    for name in ("ambiguous.json", "inconsistent.json"):
        assert load_puzzle(ROOT / "tests/fixtures" / name)
    with pytest.raises(PuzzleValidationError):
        load_puzzle(ROOT / "tests/fixtures/invalid-duplicates.json")


def test_json_errors_and_duplicates(tmp_path):
    path = tmp_path / "bad.json"
    for text in ('{"size":3,"size":4}', '{"size":', "[]"):
        path.write_text(text)
        with pytest.raises(PuzzleValidationError):
            load_puzzle(path)


def test_input_lists_are_detached(puzzle_data):
    puzzle = parse_puzzle(puzzle_data)
    puzzle_data["cards"][0]["clue"]["targets"][0] = "C3"
    puzzle_data["cards"][1]["name"] = "Changed"
    assert puzzle.cards[0].clue.targets == ("B1",)
    assert puzzle.board.cells[1].name == "Ben"
