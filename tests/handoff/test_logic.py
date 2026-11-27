"""Check clue meaning against CNF with existential auxiliary variables."""

import itertools
from dataclasses import replace

import pytest

from griductive.application.controller import Controller
from griductive.benchmark.variants.combinatorial_encoder import (
    CombinatorialEncoder,
    EncodingLimitExceeded,
)
from griductive.domain.models import BackendNotReady, Clue, ClueKind, Region, RegionKind, Verdict
from griductive.game.puzzle import parse_clue
from griductive.logic.encoder import StudentEncoder
from griductive.logic.semantics import StudentSemanticEvaluator

pytestmark = pytest.mark.handoff

CASES = [
    ({"kind": "FACT", "targets": ["B1"], "status": "CRIMINAL"}, lambda a: a["B1"]),
    ({"kind": "FACT", "targets": ["B1"], "status": "INNOCENT"}, lambda a: not a["B1"]),
    ({"kind": "SAME", "targets": ["A1", "B1"]}, lambda a: a["A1"] == a["B1"]),
    ({"kind": "DIFFERENT", "targets": ["A1", "B1"]}, lambda a: a["A1"] != a["B1"]),
    ({"kind": "EXACTLY", "region": {"kind": "CELLS", "cells": []}, "k": 0}, lambda a: True),
    (
        {"kind": "EXACTLY", "region": {"kind": "ROW", "row": 1}, "k": 0},
        lambda a: sum(a[cell] for cell in ("A1", "B1", "C1")) == 0,
    ),
    (
        {"kind": "EXACTLY", "region": {"kind": "ROW", "row": 1}, "k": 1},
        lambda a: sum(a[cell] for cell in ("A1", "B1", "C1")) == 1,
    ),
    (
        {"kind": "EXACTLY", "region": {"kind": "ROW", "row": 1}, "k": 2},
        lambda a: sum(a[cell] for cell in ("A1", "B1", "C1")) == 2,
    ),
    (
        {"kind": "EXACTLY", "region": {"kind": "ROW", "row": 1}, "k": 3},
        lambda a: sum(a[cell] for cell in ("A1", "B1", "C1")) == 3,
    ),
    ({"kind": "AT_LEAST", "region": {"kind": "CELLS", "cells": []}, "k": 0}, lambda a: True),
    (
        {"kind": "AT_LEAST", "region": {"kind": "ROW", "row": 1}, "k": 0},
        lambda a: True,
    ),
    (
        {"kind": "AT_LEAST", "region": {"kind": "ROW", "row": 1}, "k": 1},
        lambda a: sum(a[cell] for cell in ("A1", "B1", "C1")) >= 1,
    ),
    (
        {"kind": "AT_LEAST", "region": {"kind": "ROW", "row": 1}, "k": 2},
        lambda a: sum(a[cell] for cell in ("A1", "B1", "C1")) >= 2,
    ),
    (
        {"kind": "AT_LEAST", "region": {"kind": "ROW", "row": 1}, "k": 3},
        lambda a: sum(a[cell] for cell in ("A1", "B1", "C1")) >= 3,
    ),
    ({"kind": "AT_MOST", "region": {"kind": "CELLS", "cells": []}, "k": 0}, lambda a: True),
    (
        {"kind": "AT_MOST", "region": {"kind": "ROW", "row": 1}, "k": 0},
        lambda a: sum(a[cell] for cell in ("A1", "B1", "C1")) <= 0,
    ),
    (
        {"kind": "AT_MOST", "region": {"kind": "ROW", "row": 1}, "k": 1},
        lambda a: sum(a[cell] for cell in ("A1", "B1", "C1")) <= 1,
    ),
    (
        {"kind": "AT_MOST", "region": {"kind": "ROW", "row": 1}, "k": 2},
        lambda a: sum(a[cell] for cell in ("A1", "B1", "C1")) <= 2,
    ),
    (
        {"kind": "AT_MOST", "region": {"kind": "ROW", "row": 1}, "k": 3},
        lambda a: True,
    ),
    (
        {
            "kind": "AT_MOST",
            "region": {"kind": "CELLS", "cells": ["A1", "B1", "C1", "A2"]},
            "k": 2,
        },
        lambda a: sum(a[cell] for cell in ("A1", "B1", "C1", "A2")) <= 2,
    ),
    (
        {"kind": "PARITY", "region": {"kind": "CELLS", "cells": []}, "parity": "EVEN"},
        lambda a: True,
    ),
    (
        {"kind": "PARITY", "region": {"kind": "CELLS", "cells": []}, "parity": "ODD"},
        lambda a: False,
    ),
    (
        {"kind": "PARITY", "region": {"kind": "CELLS", "cells": ["A1"]}, "parity": "EVEN"},
        lambda a: not a["A1"],
    ),
    (
        {"kind": "PARITY", "region": {"kind": "CELLS", "cells": ["A1"]}, "parity": "ODD"},
        lambda a: a["A1"],
    ),
    (
        {"kind": "PARITY", "region": {"kind": "CELLS", "cells": ["A1", "B1"]}, "parity": "EVEN"},
        lambda a: a["A1"] == a["B1"],
    ),
    (
        {"kind": "PARITY", "region": {"kind": "CELLS", "cells": ["A1", "B1"]}, "parity": "ODD"},
        lambda a: a["A1"] != a["B1"],
    ),
    (
        {"kind": "PARITY", "region": {"kind": "ROW", "row": 1}, "parity": "EVEN"},
        lambda a: sum(a[cell] for cell in ("A1", "B1", "C1")) % 2 == 0,
    ),
    (
        {"kind": "PARITY", "region": {"kind": "ROW", "row": 1}, "parity": "ODD"},
        lambda a: sum(a[cell] for cell in ("A1", "B1", "C1")) % 2 == 1,
    ),
    (
        {
            "kind": "PARITY",
            "region": {"kind": "CELLS", "cells": ["A1", "B1", "C1", "A2"]},
            "parity": "ODD",
        },
        lambda a: sum(a[cell] for cell in ("A1", "B1", "C1", "A2")) % 2 == 1,
    ),
    (
        {"kind": "EXACTLY", "region": {"kind": "NEIGHBORS", "center": "A1"}, "k": 2},
        lambda a: sum(a[cell] for cell in ("B1", "A2", "B2")) == 2,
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
    (
        {
            "kind": "EXACTLY",
            "region": {
                "kind": "INTERSECTION",
                "regions": [{"kind": "ROW", "row": 1}, {"kind": "ROW", "row": 2}],
            },
            "k": 0,
        },
        lambda a: True,
    ),
    (
        {
            "kind": "EXACTLY",
            "region": {
                "kind": "INTERSECTION",
                "regions": [{"kind": "NEIGHBORS", "center": "B2"}, {"kind": "ROW", "row": 2}],
            },
            "k": 1,
        },
        lambda a: (a["A2"] + a["C2"]) == 1,
    ),
    (
        {
            "kind": "EXACTLY",
            "region": {
                "kind": "INTERSECTION",
                "regions": [
                    {
                        "kind": "INTERSECTION",
                        "regions": [
                            {"kind": "ROW", "row": 1},
                            {"kind": "NEIGHBORS", "center": "B2"},
                        ],
                    },
                    {"kind": "COLUMN", "column": "B"},
                ],
            },
            "k": 1,
        },
        lambda a: a["B1"],
    ),
]


@pytest.mark.parametrize(("data", "expected"), CASES)
@pytest.mark.parametrize("encoder_type", [StudentEncoder, CombinatorialEncoder])
def test_semantics_and_existential_cnf(puzzle_path, data, expected, encoder_type):
    state = Controller().load_puzzle(puzzle_path)
    clue = parse_clue({"id": "test-clue", **data}, state.board)
    state = replace(state, known=(), revealed_clues=(clue,))
    try:
        encoded = encoder_type().encode_public_state(state)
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
    encoded = StudentEncoder().encode_public_state(state)
    assert encoded.active_clue_ids == ("clue-A1",)
    assert encoded.cnf.variable_count == 9
    assert encoded.cnf.clauses == ((-1,), (2,))
    assert encoded.primary_variables == state.board.primary_variables
    assert state.revealed_clues[0].kind == ClueKind.FACT


def test_auxiliary_variables_never_collide_with_primary_ids(puzzle_path):
    state = Controller().load_puzzle(puzzle_path)
    clue = parse_clue(
        {
            "id": "aux-clue",
            "kind": "EXACTLY",
            "region": {"kind": "CELLS", "cells": ["A1", "B1", "C1", "A2"]},
            "k": 2,
        },
        state.board,
    )
    encoded = StudentEncoder().encode_public_state(replace(state, revealed_clues=(clue,)))
    primary_ids = {var_id for _, var_id in encoded.primary_variables}
    assert primary_ids == set(range(1, len(state.board.cells) + 1))
    assert encoded.cnf.variable_count > len(state.board.cells)


def test_malformed_clues_rejected(puzzle_path):
    state = Controller().load_puzzle(puzzle_path)
    board = state.board
    base_assignment = dict.fromkeys(board.cell_ids, False)
    encoder = StudentEncoder()
    evaluator = StudentSemanticEvaluator()

    bad_clues = [
        Clue(id="bad-fact", kind=ClueKind.FACT, targets=("Z9",), status=Verdict.CRIMINAL),
        Clue(
            id="bad-k",
            kind=ClueKind.EXACTLY,
            region=Region(kind=RegionKind.ROW, row=1),
            k=99,
        ),
        Clue(id="bad-parity", kind=ClueKind.PARITY, region=Region(kind=RegionKind.ROW, row=1)),
    ]
    for bad_clue in bad_clues:
        with pytest.raises(ValueError):
            evaluator.evaluate(bad_clue, base_assignment, board)
        with pytest.raises(ValueError):
            encoder.encode_public_state(replace(state, revealed_clues=(bad_clue,)))


def test_deterministic_encoding_and_regions_4x4():
    state = Controller().load_puzzle("puzzles/regions-4x4.json")
    encoder = StudentEncoder()
    first = encoder.encode_public_state(state)
    second = encoder.encode_public_state(state)
    assert first == second
    assert first.primary_variables == state.board.primary_variables
    assert first.active_clue_ids == tuple(clue.id for clue in state.revealed_clues)
    assert first.cnf.variable_count >= len(state.board.cells)


def test_invalid_assignments_rejected(puzzle_path):
    state = Controller().load_puzzle(puzzle_path)
    clue = state.revealed_clues[0]
    evaluator = StudentSemanticEvaluator()
    base = dict.fromkeys(state.board.cell_ids, False)

    missing = dict(base)
    del missing["A1"]
    with pytest.raises(ValueError):
        evaluator.evaluate(clue, missing, state.board)

    extra = dict(base)
    extra["Z9"] = False
    with pytest.raises(ValueError):
        evaluator.evaluate(clue, extra, state.board)

    non_bool_int = dict(base)
    non_bool_int["A1"] = 1  # type: ignore[assignment]
    with pytest.raises(ValueError):
        evaluator.evaluate(clue, non_bool_int, state.board)

    non_bool_none = dict(base)
    non_bool_none["A1"] = None  # type: ignore[assignment]
    with pytest.raises(ValueError):
        evaluator.evaluate(clue, non_bool_none, state.board)


def test_combinatorial_clause_limit_is_an_explicit_failure(puzzle_path):
    state = Controller().load_puzzle(puzzle_path)
    clue = parse_clue(
        {
            "id": "limit",
            "kind": "EXACTLY",
            "k": 4,
            "region": {"kind": "CELLS", "cells": list(state.board.cell_ids)},
        },
        state.board,
    )
    with pytest.raises(EncodingLimitExceeded):
        CombinatorialEncoder(clause_limit=20).encode_public_state(
            replace(state, revealed_clues=(clue,))
        )
