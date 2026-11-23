from pathlib import Path

import pytest

from griductive.agent.service import StudentLogicAgent, StudentUniquenessChecker
from griductive.application.controller import Controller
from griductive.domain.contracts import EncodedKB, ReasoningStatus, UniquenessStatus
from griductive.domain.models import BackendNotReady, BoardMetadata, BoardStatus, CellMetadata
from griductive.game.puzzle import load_puzzle
from griductive.logic.encoder import StudentEncoder
from griductive.sat.models import CNF
from griductive.sat.solver import StudentDPLL

pytestmark = pytest.mark.handoff
ROOT = Path(__file__).resolve().parents[2]


def real_controller(path):
    agent = StudentLogicAgent(StudentEncoder(), StudentDPLL())
    controller = Controller(agent)
    state = controller.load_puzzle(path)
    try:
        batch = agent.classify_all(state)
    except BackendNotReady:
        pytest.skip("AGENT integration TODO: LOGIC/SAT/AGENT backends are not implemented.")
    if batch.status == ReasoningStatus.BACKEND_NOT_READY:
        pytest.skip("AGENT TODO: public entailment classification is not implemented.")
    return agent, controller


def test_ambiguous_cell_stays_unknown():
    agent, controller = real_controller(ROOT / "tests/fixtures/ambiguous.json")
    before = controller.get_public_state()
    batch = agent.classify_all(before)
    assert len(batch.cells) == 8
    assert all(cell.classification.value == "UNKNOWN" for cell in batch.cells)
    assert controller.solve_one_step().reasoning.status == ReasoningStatus.NO_FORCED_MOVE
    assert controller.get_public_state() == before


def test_inconsistency_has_priority():
    agent, controller = real_controller(ROOT / "tests/fixtures/inconsistent.json")
    batch = agent.classify_all(controller.get_public_state())
    assert batch.status == ReasoningStatus.INCONSISTENT
    assert batch.cells == ()
    assert controller.solve_one_step().submission is None


def test_real_no_guess_reveal_loop(puzzle_path):
    _, controller = real_controller(puzzle_path)
    for _ in range(8):
        step = controller.solve_one_step()
        assert step.submission is not None
        assert step.submission.status.value == "ACCEPTED"
    assert controller.get_public_state().status == BoardStatus.SOLVED
    assert len(controller.get_trace()) == 8
    for entry in controller.get_trace():
        assert entry.reasoning.queries
        assert entry.event.clue.id not in entry.reasoning.active_clue_ids


@pytest.mark.parametrize(
    ("clauses", "expected"),
    [
        (((),), UniquenessStatus.ZERO),
        (((1,),), UniquenessStatus.ONE),
        ((), UniquenessStatus.MULTIPLE),
    ],
)
def test_uniqueness_blocks_primary_values_only(clauses, expected):
    board = BoardMetadata(
        "one-cell", "Auxiliary projection test", 1, (CellMetadata("A1", "Alice", "Teacher"),)
    )

    class FreeAuxiliaryTestEncoder:
        def encode_public_state(self, state):
            return EncodedKB(CNF(2, clauses), board.primary_variables, ())

    checker = StudentUniquenessChecker(FreeAuxiliaryTestEncoder(), StudentDPLL())
    result = checker.check((), board)
    if result.status == UniquenessStatus.BACKEND_NOT_READY:
        pytest.skip("AGENT TODO: offline primary-only uniqueness is not implemented.")
    assert result.status == expected
    assert all(len(witness) == 1 for witness in result.witnesses)
    assert len(set(result.witnesses)) == len(result.witnesses)


def test_full_clue_set_is_offline_only(puzzle_path):
    puzzle = load_puzzle(puzzle_path)
    checker = StudentUniquenessChecker(StudentEncoder(), StudentDPLL())
    result = checker.check(tuple(card.clue for card in puzzle.cards), puzzle.board)
    if result.status == UniquenessStatus.BACKEND_NOT_READY:
        pytest.skip("AGENT TODO: full-clue uniqueness has no backend yet.")
    assert result.status == UniquenessStatus.ONE
