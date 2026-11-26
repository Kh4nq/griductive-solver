"""Hint evidence uses public clues and retains known verdicts needed for proof."""

from dataclasses import replace
from pathlib import Path

import pytest

from griductive.agent.explain import HintExplanation
from griductive.agent.service import StudentLogicAgent
from griductive.application.controller import Controller
from griductive.development.doubles import ScriptedPublicAgent, tutorial_script
from griductive.domain.contracts import Move, ReasoningStatus
from griductive.domain.models import KnownVerdict, Verdict
from griductive.logic.encoder import StudentEncoder
from griductive.sat.models import SATOutcome
from griductive.sat.solver import StudentDPLL

PUZZLES = Path(__file__).resolve().parents[1] / "puzzles"


def test_evidence_with_known_verdicts_is_sufficient_and_public():
    controller = Controller()
    initial = controller.load_puzzle(PUZZLES / "orchard-gate-3x3.json")
    evidence = controller.request_hint_evidence()
    assert evidence.status == ReasoningStatus.READY
    assert evidence.move == Move("B2", Verdict.CRIMINAL)
    assert evidence.clue_ids == ("clue-A1",)
    assert evidence.known == (KnownVerdict("A1", Verdict.INNOCENT),)
    assert controller.get_trace() == () and controller.get_public_state() == initial

    clauses = tuple(clue for clue in initial.revealed_clues if clue.id in evidence.clue_ids)
    reduced = replace(initial, known=evidence.known, revealed_clues=clauses)
    variable = dict(initial.board.primary_variables)[evidence.move.cell_id]
    encoder, solver = StudentEncoder(), StudentDPLL()
    formula = encoder.encode_public_state(reduced).cnf
    assert solver.solve(formula).outcome == SATOutcome.SAT
    assert solver.solve(formula, assumptions=(-variable,)).outcome == SATOutcome.UNSAT
    without_verdict = encoder.encode_public_state(replace(reduced, known=())).cnf
    assert solver.solve(without_verdict, assumptions=(-variable,)).outcome == SATOutcome.SAT


def test_extraction_timeout_keeps_proven_full_public_evidence():
    class TimeoutExtraction(StudentLogicAgent):
        def explain_move(self, state, move, **options):
            return HintExplanation(state.token, ReasoningStatus.TIMEOUT)

    controller = Controller(TimeoutExtraction(StudentEncoder(), StudentDPLL()))
    state = controller.load_puzzle(PUZZLES / "tutorial-3x3.json")
    evidence = controller.request_hint_evidence()
    assert evidence.status == ReasoningStatus.READY and evidence.full_public_evidence
    assert evidence.clue_ids == tuple(clue.id for clue in state.revealed_clues)
    assert evidence.known == state.known
    assert controller.get_public_state() == state


def test_extraction_timeout_with_no_real_proof_does_not_offer_a_move():
    class TimeoutExtraction(ScriptedPublicAgent):
        def explain_move(self, state, move, **options):
            return HintExplanation(state.token, ReasoningStatus.TIMEOUT)

    controller = Controller(TimeoutExtraction(tutorial_script()))
    controller.load_puzzle(PUZZLES / "tutorial-3x3.json")
    evidence = controller.request_hint_evidence()
    assert evidence.status == ReasoningStatus.TIMEOUT
    assert evidence.move is None and not evidence.clue_ids and not evidence.known


@pytest.mark.parametrize(
    ("fixture", "status"),
    [
        ("inconsistent.json", ReasoningStatus.INCONSISTENT),
        ("ambiguous.json", ReasoningStatus.NO_FORCED_MOVE),
    ],
)
def test_hint_evidence_is_absent_for_blocked_public_knowledge(fixture, status):
    controller = Controller()
    state = controller.load_puzzle(PUZZLES.parent / "tests" / "fixtures" / fixture)
    evidence = controller.request_hint_evidence()
    assert evidence.status == status and evidence.move is None and not evidence.clue_ids
    assert controller.get_public_state() == state
