"""Offline uniqueness checks. Classes named TestDouble are test-only and prove nothing."""

import itertools
import random
from pathlib import Path

import pytest

from griductive.agent.service import StudentUniquenessChecker
from griductive.domain.contracts import EncodedKB, UniquenessStatus
from griductive.domain.models import (
    BackendNotReady,
    BoardMetadata,
    CellMetadata,
    Clue,
    ClueKind,
    IntegrationError,
    Parity,
    Region,
    RegionKind,
    Verdict,
)
from griductive.domain.regions import resolve_region
from griductive.game.puzzle import load_puzzle
from griductive.logic.encoder import StudentEncoder
from griductive.logic.semantics import StudentSemanticEvaluator
from griductive.sat.models import CNF, SATOutcome, SATResult
from griductive.sat.solver import StudentDPLL

ROOT = Path(__file__).resolve().parents[1]
SAT, UNSAT = SATOutcome.SAT, SATOutcome.UNSAT
ZERO, ONE, MULTIPLE = UniquenessStatus.ZERO, UniquenessStatus.ONE, UniquenessStatus.MULTIPLE

TWO_CELLS = BoardMetadata(
    "two-cell",
    "Two cells",
    2,
    (CellMetadata("A1", "Ann", "Cook"), CellMetadata("B1", "Bob", "Pilot")),
)


class AuxiliaryEncoderTestDouble:
    """Declare one free auxiliary variable after the primary variables."""

    def __init__(self, clauses=(), *, primary=None):
        self.clauses = clauses
        self.primary = primary

    def encode_public_state(self, state):
        primary = self.primary or state.board.primary_variables
        active = tuple(clue.id for clue in state.revealed_clues)
        return EncodedKB(CNF(len(primary) + 1, self.clauses), primary, active)


class RecordingSolverTestDouble:
    """Record each formula, then solve it with the real DPLL."""

    def __init__(self):
        self.formulas = []

    def solve(self, cnf, **options):
        self.formulas.append(cnf)
        return StudentDPLL().solve(cnf, **options)


class ScriptedOutcomeSolverTestDouble:
    """Return declared outcomes in order. Every SAT model is all False."""

    def __init__(self, *outcomes):
        self.outcomes = list(outcomes)

    def solve(self, cnf, *, assumptions=(), timeout_seconds=None, cancelled=None):
        outcome = self.outcomes.pop(0)
        model = (False,) * cnf.variable_count if outcome == SAT else None
        return SATResult(outcome, model)


def real_checker():
    return StudentUniquenessChecker(StudentEncoder(), StudentDPLL())


def full_clues(relative_path):
    puzzle = load_puzzle(ROOT / relative_path)
    return puzzle, tuple(card.clue for card in puzzle.cards)


def satisfies_every_clue(values, clues, board):
    """Judge a primary assignment without the encoder or any SAT solver."""
    assignment = dict(zip(board.cell_ids, values, strict=True))
    evaluator = StudentSemanticEvaluator()
    return all(evaluator.evaluate(clue, assignment, board) for clue in clues)


def test_tutorial_has_exactly_one_solution():
    puzzle, clues = full_clues("puzzles/tutorial-3x3.json")
    result = real_checker().check(clues, puzzle.board)
    assert result.status == ONE
    assert [query.assumptions for query in result.queries] == [(), ()]
    assert [query.result.outcome for query in result.queries] == [SAT, UNSAT]
    (witness,) = result.witnesses
    assert satisfies_every_clue(witness, clues, puzzle.board)
    # Only the test compares with stored labels. The checker never receives them.
    assert witness == tuple(card.solution == Verdict.CRIMINAL for card in puzzle.cards)


def test_ambiguous_fixture_returns_two_distinct_witnesses():
    puzzle, clues = full_clues("tests/fixtures/ambiguous.json")
    result = real_checker().check(clues, puzzle.board)
    assert result.status == MULTIPLE
    first, second = result.witnesses
    assert first != second
    assert all(satisfies_every_clue(item, clues, puzzle.board) for item in result.witnesses)


def test_contradictory_clues_have_no_solution():
    puzzle, _ = full_clues("puzzles/tutorial-3x3.json")
    clues = (
        Clue("yes", ClueKind.FACT, targets=("B1",), status=Verdict.CRIMINAL),
        Clue("no", ClueKind.FACT, targets=("B1",), status=Verdict.INNOCENT),
    )
    result = real_checker().check(clues, puzzle.board)
    assert result.status == ZERO
    assert result.witnesses == ()
    assert len(result.queries) == 1


def test_witness_comes_from_clues_not_stored_labels():
    # This fixture stores B1 as INNOCENT although clue-A1 says B1 is criminal.
    puzzle, clues = full_clues("tests/fixtures/inconsistent.json")
    result = real_checker().check(clues, puzzle.board)
    assert result.status == ONE
    b1 = puzzle.board.cell_ids.index("B1")
    assert result.witnesses[0][b1] is True
    assert puzzle.cards[b1].solution == Verdict.INNOCENT


def test_only_primary_values_are_blocked():
    solver = RecordingSolverTestDouble()
    checker = StudentUniquenessChecker(AuxiliaryEncoderTestDouble(((1,), (-2,))), solver)
    result = checker.check((), TWO_CELLS)
    # Variable 3 is free, yet its two values are not two board solutions.
    assert result.status == ONE
    assert result.witnesses == ((True, False),)
    first, second = solver.formulas
    assert second.variable_count == first.variable_count == 3
    assert second.clauses == (*first.clauses, (-1, 2))


def random_clue(rng, board, index):
    clue_id = f"random-{index}"
    cells = board.cell_ids
    kind = rng.choice(tuple(ClueKind))
    if kind == ClueKind.FACT:
        return Clue(clue_id, kind, targets=(rng.choice(cells),), status=rng.choice(tuple(Verdict)))
    if kind in (ClueKind.SAME, ClueKind.DIFFERENT):
        return Clue(clue_id, kind, targets=tuple(rng.sample(cells, 2)))
    region = rng.choice(
        (
            Region(RegionKind.ROW, row=rng.randint(1, 3)),
            Region(RegionKind.COLUMN, column=rng.choice("ABC")),
            Region(RegionKind.NEIGHBORS, center=rng.choice(cells)),
            Region(RegionKind.CELLS, cells=tuple(rng.sample(cells, rng.randint(1, 5)))),
        )
    )
    if kind == ClueKind.PARITY:
        return Clue(clue_id, kind, region=region, parity=rng.choice(tuple(Parity)))
    return Clue(clue_id, kind, region=region, k=rng.randint(0, len(resolve_region(region, board))))


def test_status_matches_brute_force_on_random_clue_sets():
    board = load_puzzle(ROOT / "puzzles/tutorial-3x3.json").board
    rng = random.Random(0)
    seen, used_auxiliary = set(), False
    for _ in range(100):
        clues = tuple(random_clue(rng, board, i) for i in range(rng.randint(2, 9)))
        solutions = {
            values
            for values in itertools.product((False, True), repeat=9)
            if satisfies_every_clue(values, clues, board)
        }
        result = real_checker().check(clues, board)
        assert result.status == {0: ZERO, 1: ONE}.get(len(solutions), MULTIPLE), clues
        assert len(set(result.witnesses)) == len(result.witnesses) == min(len(solutions), 2)
        assert set(result.witnesses) <= solutions
        seen.add(result.status)
        model = result.queries[0].result.assignment
        used_auxiliary = used_auxiliary or (model is not None and len(model) > 9)
    # Guard against a vacuous sample.
    assert seen == {ZERO, ONE, MULTIPLE}
    assert used_auxiliary


@pytest.mark.parametrize(
    ("outcome", "status"),
    [
        (SATOutcome.TIMEOUT, UniquenessStatus.TIMEOUT),
        (SATOutcome.CANCELLED, UniquenessStatus.CANCELLED),
        (SATOutcome.BACKEND_NOT_READY, UniquenessStatus.BACKEND_NOT_READY),
    ],
)
def test_interrupted_second_query_makes_no_partial_claim(outcome, status):
    solver = ScriptedOutcomeSolverTestDouble(SAT, outcome)
    result = StudentUniquenessChecker(AuxiliaryEncoderTestDouble(), solver).check((), TWO_CELLS)
    assert result.status == status
    assert result.witnesses == ()
    assert len(result.queries) == 2


@pytest.mark.parametrize(
    ("options", "status"),
    [
        ({"timeout_seconds": 0}, UniquenessStatus.TIMEOUT),
        ({"cancelled": lambda: True}, UniquenessStatus.CANCELLED),
    ],
)
def test_interrupted_before_work_makes_no_query(options, status):
    puzzle, clues = full_clues("puzzles/tutorial-3x3.json")
    result = real_checker().check(clues, puzzle.board, **options)
    assert result.status == status
    assert result.witnesses == ()
    assert result.queries == ()


def test_missing_backend_reports_not_ready():
    class MissingEncoderTestDouble:
        def encode_public_state(self, state):
            raise BackendNotReady("No encoder.")

    for checker in (
        StudentUniquenessChecker(),
        StudentUniquenessChecker(MissingEncoderTestDouble(), StudentDPLL()),
    ):
        result = checker.check((), TWO_CELLS)
        assert result.status == UniquenessStatus.BACKEND_NOT_READY
        assert result.witnesses == ()


def test_encoder_with_a_wrong_primary_map_is_rejected():
    encoder = AuxiliaryEncoderTestDouble(primary=(("A1", 2), ("B1", 1)))
    with pytest.raises(IntegrationError):
        StudentUniquenessChecker(encoder, StudentDPLL()).check((), TWO_CELLS)


def test_solver_repeating_a_blocked_model_is_a_contract_failure():
    solver = ScriptedOutcomeSolverTestDouble(SAT, SAT)
    with pytest.raises(IntegrationError):
        StudentUniquenessChecker(AuxiliaryEncoderTestDouble(), solver).check((), TWO_CELLS)
