"""Public GUI fixtures built through Controller calls with labeled doubles."""

from dataclasses import asdict
from pathlib import Path

from griductive.application.controller import Controller
from griductive.development.doubles import ScriptedPublicAgent, tutorial_script
from griductive.domain.contracts import ReasoningStatus
from griductive.domain.models import BoardStatus, Verdict


def public_scenarios(puzzle_path: str | Path) -> dict:
    """Return initial, accepted, rejected, blocked and solved public responses.

    Use puzzles/tutorial-3x3.json. These values model UI states, not solver evidence.
    """
    controller = Controller(ScriptedPublicAgent(tutorial_script()))
    scenarios = {"label": "DEVELOPMENT DOUBLE: no SAT reasoning"}
    scenarios["initial"] = asdict(controller.load_puzzle(puzzle_path))
    scenarios["not_provable"] = asdict(controller.submit_verdict("C1", Verdict.INNOCENT))
    scenarios["contradicted"] = asdict(controller.submit_verdict("B1", Verdict.INNOCENT))
    scenarios["accepted"] = asdict(controller.submit_verdict("B1", Verdict.CRIMINAL))
    for _ in range(8):
        if controller.get_public_state().status == BoardStatus.SOLVED:
            break
        controller.solve_one_step()
    scenarios["solved"] = asdict(controller.get_public_state())
    blocked = Controller(ScriptedPublicAgent(status=ReasoningStatus.INCONSISTENT))
    blocked.load_puzzle(puzzle_path)
    scenarios["inconsistent"] = asdict(blocked.submit_verdict("B1", Verdict.CRIMINAL))
    unavailable = Controller(ScriptedPublicAgent(status=ReasoningStatus.BACKEND_NOT_READY))
    unavailable.load_puzzle(puzzle_path)
    scenarios["backend_not_ready"] = asdict(unavailable.submit_verdict("B1", Verdict.CRIMINAL))
    return scenarios
