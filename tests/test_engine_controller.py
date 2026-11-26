import json
from concurrent.futures import ThreadPoolExecutor
from dataclasses import FrozenInstanceError, asdict
from threading import Event

import pytest

from griductive.application.controller import Controller
from griductive.development.doubles import ScriptedPublicAgent, tutorial_script
from griductive.development.gui_fixtures import public_scenarios
from griductive.domain.contracts import ClassificationBatch, Move, ReasoningStatus
from griductive.domain.models import BoardStatus, IntegrationError, Verdict
from griductive.game.engine import GameEngine, SubmitStatus


def demo(puzzle_path):
    controller = Controller(ScriptedPublicAgent(tutorial_script()))
    controller.load_puzzle(puzzle_path)
    return controller


def assert_initial_privacy(state):
    public = json.dumps(asdict(state))
    assert "solution" not in public
    assert "clue-B1" not in public
    assert "Clara is innocent" not in public
    assert "PrivateCard" not in public
    assert tuple(item.cell_id for item in state.known) == ("A1",)
    assert tuple(clue.id for clue in state.revealed_clues) == ("clue-A1",)


def test_snapshot_privacy_and_immutability(puzzle_path):
    controller = demo(puzzle_path)
    state = controller.get_public_state()
    assert_initial_privacy(state)
    with pytest.raises(FrozenInstanceError):
        state.accepted_steps = 20
    with pytest.raises(FrozenInstanceError):
        state.board.cells[0].name = "Changed"
    with pytest.raises(TypeError):
        state.revealed_clues[0].targets[0] = "C3"
    exported = asdict(state)
    exported["board"]["cells"][0]["name"] = "Changed"
    assert controller.get_public_state() == state
    assert controller.get_clue_cells("clue-A1") == ("B1",)
    assert_initial_privacy(controller.get_public_state())
    with pytest.raises(ValueError, match="revealed"):
        controller.get_clue_cells("clue-B1")


@pytest.mark.parametrize(
    ("cell", "verdict", "status"),
    [
        ("C1", Verdict.INNOCENT, SubmitStatus.NOT_PROVABLE),
        ("B1", Verdict.INNOCENT, SubmitStatus.CONTRADICTED),
        ("A1", Verdict.INNOCENT, SubmitStatus.ALREADY_REVEALED),
        ("Z1", Verdict.CRIMINAL, SubmitStatus.INVALID_INPUT),
        ("B1", "CRIMINAL", SubmitStatus.INVALID_INPUT),
    ],
)
def test_rejections_leave_state_unchanged(puzzle_path, cell, verdict, status):
    controller = demo(puzzle_path)
    before = controller.get_public_state()
    result = controller.submit_verdict(cell, verdict)
    assert result.status == status
    assert result.event is None
    assert result.state == before == controller.get_public_state()
    assert controller.get_trace() == ()


@pytest.mark.parametrize(
    "status",
    [
        ReasoningStatus.INCONSISTENT,
        ReasoningStatus.BACKEND_NOT_READY,
        ReasoningStatus.TIMEOUT,
        ReasoningStatus.CANCELLED,
    ],
)
def test_blocked_backend_cannot_reveal(puzzle_path, status):
    controller = Controller(ScriptedPublicAgent(status=status))
    before = controller.load_puzzle(puzzle_path)
    result = controller.submit_verdict("B1", Verdict.CRIMINAL)
    assert result.status.value == status.value
    assert controller.get_public_state() == before


def test_accepted_reveal_restart_and_stale_token(puzzle_path):
    controller = demo(puzzle_path)
    before = controller.get_public_state()
    hint = controller.request_hint()
    assert hint.move == Move("B1", Verdict.CRIMINAL)
    assert controller.get_public_state() == before
    result = controller.submit_verdict("B1", Verdict.CRIMINAL, expected=before.token)
    assert result.status == SubmitStatus.ACCEPTED
    assert result.state.token.revision == 1
    assert result.state.accepted_steps == 1
    assert len(result.state.known) == len(result.state.revealed_clues) == 2
    assert result.event.clue.id == "clue-B1"
    assert "clue-B1" not in result.trace.active_clue_ids
    assert controller.get_trace()[0].event == result.event
    assert_initial_privacy(before)
    restarted = controller.restart()
    assert restarted.token.session != before.token.session
    assert restarted.token.revision == 0
    assert_initial_privacy(restarted)
    assert controller.get_trace() == ()
    stale = controller.submit_verdict("B1", Verdict.CRIMINAL, expected=before.token)
    assert stale.status == SubmitStatus.STALE
    assert stale.state == restarted


def test_proof_conflicting_with_solution_has_no_public_label(puzzle):
    scripted = ScriptedPublicAgent((("clue-A1", Move("C1", Verdict.CRIMINAL)),))
    engine = GameEngine(puzzle, scripted)
    before = engine.get_public_state()
    result = engine.submit_verdict("C1", Verdict.CRIMINAL, expected=before.token)
    assert result.status == SubmitStatus.INVALID_PUZZLE
    assert result.state == before
    assert result.event is None
    assert "INNOCENT" not in result.message
    assert "clue-C1" not in json.dumps(asdict(result))


def test_wrong_batch_is_integration_error(puzzle):
    class BadVerifier:
        def classify_all(self, state, **kwargs):
            return ClassificationBatch(state.token, ReasoningStatus.READY)

    engine = GameEngine(puzzle, BadVerifier())
    state = engine.get_public_state()
    with pytest.raises(IntegrationError, match="cover"):
        engine.submit_verdict("B1", Verdict.CRIMINAL, expected=state.token)
    assert engine.get_public_state() == state


def test_auto_step_and_default_backend(puzzle_path):
    controller = demo(puzzle_path)
    result = controller.solve_one_step()
    assert result.submission.status == SubmitStatus.ACCEPTED
    assert controller.get_public_state().accepted_steps == 1
    for _ in range(7):
        assert controller.solve_one_step().submission.status == SubmitStatus.ACCEPTED
    assert controller.get_public_state().status == BoardStatus.SOLVED
    assert len(controller.get_trace()) == 8
    assert controller.solve_one_step().reasoning.status == ReasoningStatus.SOLVED
    ordinary = Controller()
    initial = ordinary.load_puzzle(puzzle_path)
    hint = ordinary.request_hint()
    assert hint.status == ReasoningStatus.READY
    assert hint.move == Move("B1", Verdict.CRIMINAL)
    assert len(hint.trace.queries) == 17
    assert ordinary.get_public_state() == initial
    assert ordinary.submit_verdict("B1", Verdict.CRIMINAL).status == SubmitStatus.ACCEPTED


def test_auto_step_shares_deadline_with_verdict(puzzle_path, monkeypatch):
    from griductive.application import controller as controller_module

    times = iter((0.0, 1.0))
    monkeypatch.setattr(controller_module, "perf_counter", lambda: next(times))
    controller = demo(puzzle_path)
    state = controller.get_public_state()
    result = controller.solve_one_step(timeout_seconds=0.5)
    assert result.reasoning.status == ReasoningStatus.TIMEOUT
    assert result.submission is None
    assert controller.get_public_state() == state


@pytest.mark.parametrize("action", ["restart", "load"])
@pytest.mark.parametrize("operation", ["hint", "step", "verdict"])
def test_background_result_cannot_mutate_new_session(puzzle_path, action, operation):
    entered, release = Event(), Event()

    class SlowPublicDouble(ScriptedPublicAgent):
        def classify_all(self, state, **kwargs):
            entered.set()
            assert release.wait(5)
            # Deliberately ignore cancellation to test the Controller/Engine guard.
            return super().classify_all(state)

    controller = Controller(SlowPublicDouble(tutorial_script()))
    controller.load_puzzle(puzzle_path)
    work = controller.prepare_reasoning()
    with ThreadPoolExecutor(max_workers=1) as pool:
        if operation == "hint":
            future = pool.submit(controller.request_hint, work=work)
        elif operation == "step":
            future = pool.submit(controller.solve_one_step, work=work)
        else:
            future = pool.submit(controller.submit_verdict, "B1", Verdict.CRIMINAL, work=work)
        try:
            assert entered.wait(5)
            new = (
                controller.restart() if action == "restart" else controller.load_puzzle(puzzle_path)
            )
        finally:
            release.set()
        result = future.result(timeout=5)
    assert work.cancelled()
    status = result.reasoning.status if operation == "step" else result.status
    assert status.value == "STALE"
    assert controller.get_public_state() == new
    assert controller.get_trace() == ()


def test_cancel_and_failed_load(puzzle_path, tmp_path):
    controller = demo(puzzle_path)
    state = controller.get_public_state()
    work = controller.prepare_reasoning()
    controller.cancel_pending_work()
    assert controller.solve_one_step(work=work).reasoning.status == ReasoningStatus.CANCELLED
    assert controller.get_public_state() == state
    bad = tmp_path / "bad.json"
    bad.write_text("{}")
    with pytest.raises(ValueError):
        controller.load_puzzle(bad)
    assert controller.get_public_state() == state


def test_gui_public_fixtures(puzzle_path):
    scenarios = public_scenarios(puzzle_path)
    assert scenarios["accepted"]["status"] == "ACCEPTED"
    assert scenarios["not_provable"]["status"] == "NOT_PROVABLE"
    assert scenarios["contradicted"]["status"] == "CONTRADICTED"
    assert scenarios["inconsistent"]["status"] == "INCONSISTENT"
    assert scenarios["backend_not_ready"]["status"] == "BACKEND_NOT_READY"
    assert scenarios["solved"]["status"] == "SOLVED"
    for key in ("initial", "not_provable", "contradicted", "inconsistent", "backend_not_ready"):
        assert "clue-B1" not in json.dumps(scenarios[key])
    assert "solution" not in json.dumps(scenarios)
