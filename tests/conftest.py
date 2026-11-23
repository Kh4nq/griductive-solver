import json
from pathlib import Path

import pytest

from griductive.game.puzzle import load_puzzle

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def puzzle_path():
    return ROOT / "puzzles/tutorial-3x3.json"


@pytest.fixture
def puzzle(puzzle_path):
    return load_puzzle(puzzle_path)


@pytest.fixture
def puzzle_data(puzzle_path):
    return json.loads(puzzle_path.read_text(encoding="utf-8"))
