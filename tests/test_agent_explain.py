"""Hint explanation checks. Classes named TestDouble are test-only and prove nothing."""

import itertools
import random
from dataclasses import replace
from pathlib import Path

import pytest

from griductive.agent.service import StudentLogicAgent
from griductive.application.controller import Controller
from griductive.domain.contracts import Move, ReasoningStatus
from griductive.domain.models import (
    BoardStatus,
    Classification,
    Clue,
    ClueKind,
    KnownVerdict,
    PublicState,
    Region,
    RegionKind,
    StateToken,
    Verdict,
)
from griductive.game.puzzle import load_puzzle
from griductive.logic.encoder import StudentEncoder
from griductive.logic.semantics import StudentSemanticEvaluator
from griductive.sat.models import SATOutcome, SATResult
from griductive.sat.solver import StudentDPLL

ROOT = Path(__file__).resolve().parents[1]
TUTORIAL = ROOT / "puzzles/tutorial-3x3.json"
CRIMINAL, INNOCENT = Verdict.CRIMINAL, Verdict.INNOCENT
READY = ReasoningStatus.READY
NO_FORCED_MOVE = ReasoningStatus.NO_FORCED_MOVE
INCONSISTENT = ReasoningStatus.INCONSISTENT


class TimeoutAfterTestDouble:
    """Solve normally for a declared number of calls, then report TIMEOUT."""

    def __init__(self, completed_calls):
        self.remaining = completed_calls

    def solve(self, cnf, **options):
        if self.remaining == 0:
            return SATResult(SATOutcome.TIMEOUT)
        self.remaining -= 1
        return StudentDPLL().solve(cnf, **options)


def real_agent():
    return StudentLogicAgent(StudentEncoder(), StudentDPLL())


def tutorial_start():
    return Controller(real_agent()).load_puzzle(TUTORIAL)


def synthetic_state(*clues, known=()):
    board = load_puzzle(TUTORIAL).board
    return PublicState(board, StateToken("explain", 0), known, clues, BoardStatus.ACTIVE, 0)


def fact(clue_id, cell, verdict):
    return Clue(clue_id, ClueKind.FACT, targets=(cell,), status=verdict)


def pair(clue_id, kind, first, second):
    return Clue(clue_id, kind, targets=(first, second))


def chain_state():
    """C1 is innocent only through three clues together. The A3 clue is irrelevant."""
    return synthetic_state(
        fact("fact-a1", "A1", CRIMINAL),
        fact("noise", "A3", INNOCENT),
        pair("same", ClueKind.SAME, "A1", "B1"),
        pair("differ", ClueKind.DIFFERENT, "B1", "C1"),
    )


def classification(state, cell_id, clues):
    batch = real_agent().classify_all(replace(state, revealed_clues=clues))
    return next(item.classification for item in batch.cells if item.cell_id == cell_id)


def assert_irreducible(state, move, clue_ids):
    support = tuple(clue for clue in state.revealed_clues if clue.id in clue_ids)
    assert classification(state, move.cell_id, support) == Classification(move.verdict.value)
    for removed in support:
        rest = tuple(clue for clue in support if clue != removed)
        assert classification(state, move.cell_id, rest) == Classification.UNKNOWN


def test_tutorial_start_is_explained_by_the_only_clue():
    state = tutorial_start()
    move = Move("B1", CRIMINAL)
    result = real_agent().explain_move(state, move)
    assert (result.token, result.status, result.move) == (state.token, READY, move)
    assert result.supporting_clue_ids == ("clue-A1",)
    # Base check, negated move, then the single clue.
    assert [query.assumptions for query in result.queries] == [(), (-2,), (-2,)]


def test_each_tutorial_hint_is_explained_by_the_previous_clue():
    agent = real_agent()
    controller = Controller(agent)
    state = controller.load_puzzle(TUTORIAL)
    previous = "A1"
    while state.status != BoardStatus.SOLVED:
        move = controller.request_hint().move
        result = agent.explain_move(state, move)
        assert result.supporting_clue_ids == (f"clue-{previous}",)
        assert_irreducible(state, move, result.supporting_clue_ids)
        assert controller.get_public_state() == state  # Explaining never applies a move.
        controller.solve_one_step()
        state = controller.get_public_state()
        previous = move.cell_id
    assert previous == "C3"


@pytest.mark.parametrize(
    "clues",
    itertools.permutations(
        (
            fact("direct", "B1", CRIMINAL),
            fact("fact-a1", "A1", CRIMINAL),
            pair("link", ClueKind.SAME, "A1", "B1"),
        )
    ),
    ids=lambda clues: "-".join(clue.id for clue in clues),
)
def test_one_sufficient_clue_beats_a_longer_chain(clues):
    result = real_agent().explain_move(synthetic_state(*clues), Move("B1", CRIMINAL))
    assert result.supporting_clue_ids == ("direct",)


def test_chain_keeps_every_needed_clue_and_drops_noise():
    state = chain_state()
    move = Move("C1", INNOCENT)
    result = real_agent().explain_move(state, move)
    assert result.status == READY
    assert result.supporting_clue_ids == ("fact-a1", "same", "differ")
    # Base, negation, four single clues, then four removals: 2 + 2n.
    assert [query.assumptions for query in result.queries] == [(), *[(3,)] * 9]
    assert_irreducible(state, move, result.supporting_clue_ids)


def test_counting_clue_needs_its_companion():
    state = synthetic_state(
        Clue("two-in-row", ClueKind.EXACTLY, region=Region(RegionKind.ROW, row=1), k=2),
        fact("noise", "A3", CRIMINAL),
        fact("clear-a1", "A1", INNOCENT),
    )
    move = Move("B1", CRIMINAL)
    result = real_agent().explain_move(state, move)
    assert result.supporting_clue_ids == ("two-in-row", "clear-a1")
    assert_irreducible(state, move, result.supporting_clue_ids)


def test_known_verdicts_stay_in_the_knowledge_base():
    known = (KnownVerdict("A1", CRIMINAL),)
    state = synthetic_state(pair("link", ClueKind.SAME, "A1", "B1"), known=known)
    result = real_agent().explain_move(state, Move("B1", CRIMINAL))
    assert result.supporting_clue_ids == ("link",)


@pytest.mark.parametrize(
    "move",
    [Move("C1", CRIMINAL), Move("B1", INNOCENT)],
    ids=["unforced", "contradicted"],
)
def test_unproved_move_has_no_explanation(move):
    result = real_agent().explain_move(tutorial_start(), move)
    assert result.status == NO_FORCED_MOVE
    assert result.move is None
    assert result.supporting_clue_ids == ()


def test_inconsistent_knowledge_has_no_explanation():
    state = synthetic_state(fact("yes", "B1", CRIMINAL), fact("no", "B1", INNOCENT))
    result = real_agent().explain_move(state, Move("C1", CRIMINAL))
    assert result.status == INCONSISTENT
    assert result.supporting_clue_ids == ()
    assert len(result.queries) == 1


@pytest.mark.parametrize(
    "move",
    [Move("A1", INNOCENT), Move("Z9", CRIMINAL), Move("B1", "CRIMINAL")],
    ids=["already-known", "off-board", "not-a-verdict"],
)
def test_invalid_move_is_rejected(move):
    with pytest.raises(ValueError):
        real_agent().explain_move(tutorial_start(), move)


@pytest.mark.parametrize(
    ("options", "status"),
    [
        ({"timeout_seconds": 0}, ReasoningStatus.TIMEOUT),
        ({"cancelled": lambda: True}, ReasoningStatus.CANCELLED),
    ],
)
def test_interrupted_before_work_makes_no_query(options, status):
    result = real_agent().explain_move(tutorial_start(), Move("B1", CRIMINAL), **options)
    assert result.status == status
    assert result.queries == ()


def test_interruption_during_reduction_returns_no_partial_support():
    agent = StudentLogicAgent(StudentEncoder(), TimeoutAfterTestDouble(completed_calls=7))
    result = agent.explain_move(chain_state(), Move("C1", INNOCENT))
    assert result.status == ReasoningStatus.TIMEOUT
    assert result.move is None
    assert result.supporting_clue_ids == ()
    assert len(result.queries) == 8


def test_missing_backend_reports_not_ready():
    result = StudentLogicAgent().explain_move(synthetic_state(), Move("B1", CRIMINAL))
    assert result.status == ReasoningStatus.BACKEND_NOT_READY
    assert result.move is None


# Four cells keep exhaustive enumeration tiny while clues still interact.
GRID = ("A1", "B1", "C1", "A2")
ASSIGNMENTS = tuple(itertools.product((False, True), repeat=len(GRID)))


def models_of(clue, board):
    """Assignments of the four cells satisfying one clue, judged without the encoder."""
    evaluator = StudentSemanticEvaluator()
    others = dict.fromkeys(board.cell_ids, False)
    return frozenset(
        values
        for values in ASSIGNMENTS
        if evaluator.evaluate(clue, others | dict(zip(GRID, values, strict=True)), board)
    )


def random_clue(rng, index):
    clue_id = f"random-{index}"
    first, second, third = rng.sample(GRID, 3)
    kind = rng.choice((ClueKind.FACT, ClueKind.SAME, ClueKind.DIFFERENT, ClueKind.EXACTLY))
    if kind == ClueKind.FACT:
        return fact(clue_id, first, rng.choice(tuple(Verdict)))
    if kind == ClueKind.EXACTLY:
        region = Region(RegionKind.CELLS, cells=(first, second, third))
        return Clue(clue_id, kind, region=region, k=rng.randint(0, 3))
    return pair(clue_id, kind, first, second)


def test_explanations_agree_with_exhaustive_enumeration():
    rng = random.Random(0)
    board = synthetic_state().board
    agent = real_agent()
    statuses, sizes = set(), set()
    for _ in range(60):
        clues = tuple(random_clue(rng, i) for i in range(rng.randint(2, 6)))
        models = {clue.id: models_of(clue, board) for clue in clues}

        def allowed(subset, models=models):
            return set(ASSIGNMENTS).intersection(*(models[clue.id] for clue in subset))

        def entails(subset, position, value, allowed=allowed):
            return all(values[position] is value for values in allowed(subset))

        for position, value in itertools.product(range(len(GRID)), (False, True)):
            move = Move(GRID[position], CRIMINAL if value else INNOCENT)
            result = agent.explain_move(synthetic_state(*clues), move)
            statuses.add(result.status)
            if not allowed(clues):
                assert result.status == INCONSISTENT, clues
            elif not entails(clues, position, value):
                assert result.status == NO_FORCED_MOVE, clues
            else:
                assert result.status == READY, clues
                support = tuple(c for c in clues if c.id in result.supporting_clue_ids)
                sizes.add(len(support))
                assert entails(support, position, value), clues
                for removed in support:
                    rest = tuple(c for c in support if c != removed)
                    assert not entails(rest, position, value), clues
                if any(entails((clue,), position, value) for clue in clues):
                    assert len(support) == 1, clues
    # Guard against a vacuous sample.
    assert statuses == {READY, NO_FORCED_MOVE, INCONSISTENT}
    assert 1 in sizes and max(sizes) >= 3
