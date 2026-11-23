"""Check clue meaning against CNF with existential auxiliary variables."""

import itertools
from dataclasses import replace

import pytest

from griductive.application.controller import Controller
from griductive.domain.models import BackendNotReady, ClueKind
from griductive.game.puzzle import parse_clue
from griductive.logic.encoder import StudentEncoder
from griductive.logic.semantics import StudentSemanticEvaluator

pytestmark = pytest.mark.handoff

CASES = [
    ({"kind": "FACT", "targets": ["B1"], "status": "CRIMINAL"}, lambda a: a["B1"]),
    ({"kind": "SAME", "targets": ["A1", "B1"]}, lambda a: a["A1"] == a["B1"]),
    ({"kind": "DIFFERENT", "targets": ["A1", "B1"]}, lambda a: a["A1"] != a["B1"]),
    (
        {"kind": "EXACTLY", "region": {"kind": "ROW", "row": 1}, "k": 1},
        lambda a: sum(a[cell] for cell in ("A1", "B1", "C1")) == 1,
    ),
    ({"kind": "AT_LEAST", "region": {"kind": "CELLS", "cells": []}, "k": 0}, lambda a: True),
    (
        {"kind": "AT_MOST", "region": {"kind": "CELLS", "cells": ["A1", "B1"]}, "k": 1},
        lambda a: sum(a[cell] for cell in ("A1", "B1")) <= 1,
    ),
    (
        {"kind": "PARITY", "region": {"kind": "CELLS", "cells": []}, "parity": "ODD"},
        lambda a: False,
    ),
    (
        {"kind": "PARITY", "region": {"kind": "ROW", "row": 1}, "parity": "EVEN"},
        lambda a: sum(a[cell] for cell in ("A1", "B1", "C1")) % 2 == 0,
    ),
    (
        {
            "kind": "EXACTLY",
            "region": {
                "kind": "INTERSECTION",
                "regions": [{"kind": "ROW", "row": 1}, {"kind": "COLUMN", "column": "B"}],
            },
            "k": 1,
        },
        lambda a: a["B1"],
    ),
]


@pytest.mark.parametrize(("data", "expected"), CASES)
def test_semantics_and_existential_cnf(puzzle_path, data, expected):
    state = Controller().load_puzzle(puzzle_path)
    clue = parse_clue({"id": "test-clue", **data}, state.board)
    state = replace(state, known=(), revealed_clues=(clue,))
    try:
        encoded = StudentEncoder().encode_public_state(state)
        evaluator = StudentSemanticEvaluator()
        evaluator.evaluate(clue, dict.fromkeys(state.board.cell_ids, False), state.board)
    except BackendNotReady:
        pytest.skip("LOGIC TODO: encoder and direct evaluator are not implemented.")
    assert encoded.primary_variables == state.board.primary_variables
    auxiliary_count = encoded.cnf.variable_count - len(state.board.cells)
    assert 0 <= auxiliary_count <= 12, "For larger encodings, use SAT-backed existential tests."
    for values in itertools.product((False, True), repeat=9):
        assignment = dict(zip(state.board.cell_ids, values, strict=True))
        expected_truth = expected(assignment)
        assert evaluator.evaluate(clue, assignment, state.board) is expected_truth
        cnf_truth = any(
            all(
                any(model[abs(lit) - 1] == (lit > 0) for lit in clause)
                for clause in encoded.cnf.clauses
            )
            for extra in itertools.product((False, True), repeat=auxiliary_count)
            for model in (values + extra,)
        )
        assert cnf_truth is expected_truth


def test_known_verdicts_are_units_and_hidden_clues_are_absent(puzzle_path):
    state = Controller().load_puzzle(puzzle_path)
    try:
        encoded = StudentEncoder().encode_public_state(state)
    except BackendNotReady:
        pytest.skip("LOGIC TODO: public-state encoding is not implemented.")
    assert encoded.active_clue_ids == ("clue-A1",)
    assert (-1,) in encoded.cnf.clauses
    assert state.revealed_clues[0].kind == ClueKind.FACT
