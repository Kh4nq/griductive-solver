"""Drive the real Pygame launcher with pointer and keyboard events."""

import json
import os
from pathlib import Path
from threading import Event

import pytest

from griductive.agent.service import StudentLogicAgent
from griductive.application.controller import Controller
from griductive.cli import main
from griductive.development.doubles import tutorial_script
from griductive.domain.contracts import ReasoningStatus
from griductive.domain.models import BoardStatus, Verdict
from griductive.logic.encoder import StudentEncoder
from griductive.sat.models import SATOutcome, SATResult
from griductive.sat.solver import StudentDPLL

pytestmark = pytest.mark.handoff


@pytest.fixture
def pygame_session(monkeypatch, tmp_path):
    monkeypatch.setenv("LAST_LANTERN_PROGRESS", str(tmp_path / "progress.json"))
    monkeypatch.setenv("PYGAME_HIDE_SUPPORT_PROMPT", "1")
    monkeypatch.setenv("SDL_VIDEODRIVER", os.environ.get("SDL_VIDEODRIVER", "dummy"))
    pygame = pytest.importorskip("pygame", reason="Install the preview extra to run GUI tests.")
    from griductive.ui.app import Preview

    apps = []
    init = Preview.__init__

    def record(app, *args, **kwargs):
        init(app, *args, **kwargs)
        apps.append(app)

    monkeypatch.setattr(Preview, "__init__", record)

    def drive(route, start):
        def events():
            session = Session(pygame, apps[-1], monkeypatch)
            yield from route(session)
            yield pygame.event.Event(pygame.QUIT)

        frames = events()

        def get_events():
            pygame.event.pump()
            event = next(frames)
            return [event] if event else []

        monkeypatch.setattr(pygame.event, "get", get_events)
        start()

    return drive


class Session:
    def __init__(self, pygame, app, monkeypatch):
        self.pygame = pygame
        self.app = app
        self.monkeypatch = monkeypatch

    @property
    def state(self):
        return self.app.state

    @property
    def display(self):
        return self.pygame.display.get_surface()

    @property
    def references(self):
        focus = self.app.clue_focus
        if focus is None:
            return ()
        return tuple(
            cell for cell in self.state.board.cell_ids if cell in focus.direct | focus.members
        )

    def target(self, action, value=None):
        return next(
            (
                rect
                for rect, name, item in self.app.view.hits
                if name == action and (value is None or value == item)
            ),
            None,
        )

    def position(self, rect):
        canvas = self.app.view.canvas.get_rect()
        view = canvas.fit(self.display.get_rect())
        return (
            view.x + round(rect.centerx * view.width / canvas.width),
            view.y + round(rect.centery * view.height / canvas.height),
        )

    def click(self, action, value=None):
        rect = self.target(action, value)
        assert rect is not None, (self.app.screen, action, value)
        return self.pygame.event.Event(
            self.pygame.MOUSEBUTTONDOWN, button=1, pos=self.position(rect)
        )

    def select_case(self, index):
        from griductive.ui.cases import AREAS, CASES

        area = next(i for i, item in enumerate(AREAS) if item.art == CASES[index].art)
        if self.app.screen == "cases" and self.app.area != AREAS[area]:
            yield self.click("areas")
        if self.app.screen == "areas":
            yield self.click("area", area)
        yield self.click("case", index)

    def key(self, name):
        key = self.pygame.key.key_code(name)
        return self.pygame.event.Event(self.pygame.KEYDOWN, key=key)

    def wheel(self, amount):
        position = self.position(self.app.view.record_area)
        self.monkeypatch.setattr(self.pygame.mouse, "get_pos", lambda: position)
        return self.pygame.event.Event(self.pygame.MOUSEWHEEL, x=0, y=amount)

    def wait_until(self, predicate):
        for _ in range(150):
            if predicate():
                return
            yield None
        pytest.fail("Expected preview state was not reached.")

    def capture(self, name):
        destination = os.environ.get("LAST_LANTERN_SCREENSHOTS")
        if destination:
            path = Path(destination)
            path.mkdir(parents=True, exist_ok=True)
            self.pygame.image.save(self.display, path / f"{name}.png")


@pytest.mark.parametrize("size", [(1280, 720), (1600, 900)])
def test_demo_launcher_through_case_closed_and_larger_layouts(pygame_session, size):
    def route(session):
        from griductive.ui.style import GREEN, PAPER, REGION_BLUE

        app = session.app
        assert app.demo and session.display.get_size() == size
        yield session.click("help")
        assert app.screen == "help"
        yield session.click("title")
        yield session.click("play")
        assert app.screen == "areas"
        yield from session.select_case(0)
        assert app.screen == "opening" and app.case.guide == "Mai"
        first_line = app.speech.line
        yield session.click("speech")
        assert app.speech.line == first_line and app.speech.count(app.now) == len(first_line)
        yield session.key("space")
        assert app.screen == "opening" and app.speech.index == 1
        yield session.click("board")
        initial = session.state
        assert initial.board.size == 3 and app.guide_step == 0 and app.speech is None
        assert tuple(clue.id for clue in initial.revealed_clues) == ("clue-A1",)

        yield session.click("clue-marker", "clue-A1")
        assert app.selected == "A1" and session.references == ("B1",) and app.guide_step == 1
        yield session.click("card", "B1")
        assert app.clue_focus is None and app.guide_step == 2 and app.action_card == "B1"
        rect = session.target("card", "B1")
        panel = session.target("panel")
        assert not panel.colliderect(rect) and app.view.canvas.get_rect().contains(panel)
        assert session.target("verdict", Verdict.CRIMINAL)
        yield session.key("escape")
        assert app.screen == "board" and app.action_card is None and app.guide_step == 1
        yield session.click("hint")
        assert app.speech.line == "Checking the clues…"
        yield from session.wait_until(lambda: app.hint_ready_at is None)
        assert app.hint_cell is None and app.hint_stage == 1
        assert app.hint_evidence.clue_ids == ("clue-A1",)
        assert session.state == initial and app.controller.get_trace() == ()
        assert not session.target("speech").colliderect(rect)
        yield session.key("space")
        assert app.speech.count(app.now) == len(app.hint_message)
        yield session.click("next-hint")
        assert app.hint_cell == "B1" and app.hint_stage == 2
        assert session.state == initial and app.controller.get_trace() == ()
        canvas = app.view.canvas
        yield session.key("escape")
        assert app.speech is None and app.screen == "board" and app.hint_cell is None
        yield session.click("card", "B1")
        yield session.click("verdict", Verdict.INNOCENT)
        yield from session.wait_until(lambda: app.pending is None)
        assert app.error and app.message == "The opposite verdict is forced."
        assert session.state == initial and app.controller.get_trace() == ()
        assert session.target("verdict", Verdict.CRIMINAL) and app.action_card == "B1"
        yield session.click("cancel-verdict")
        assert app.action_card is None and not app.error

        yield session.click("card", "C1")
        yield session.click("verdict", Verdict.INNOCENT)
        yield from session.wait_until(lambda: app.pending is None)
        assert app.error and app.message == "Neither verdict is forced."
        assert session.state == initial and app.controller.get_trace() == ()

        yield session.click("card", "B1")
        yield session.click("verdict", Verdict.CRIMINAL)
        yield from session.wait_until(lambda: app.pending is None)
        assert session.state.accepted_steps == session.state.token.revision == 1
        assert app.selected == "B1" and app.active_clue == "clue-B1"
        assert session.references == ("C1",) and app.guide_step == 3 and app.hint_cell is None
        assert app.action_card is None and session.target("clue", "clue-B1")
        assert [clue.text for clue in session.state.revealed_clues] == [
            "Ben is criminal.",
            "Clara is innocent.",
        ]
        yield session.key("c")
        assert len(app.controller.get_trace()) == 1 and session.state.accepted_steps == 1

        yield session.click("card", "A1")
        assert app.active_clue == "clue-A1" and session.references == ("B1",)
        yield session.click("clue-marker", "clue-B1")
        assert app.selected == "B1" and session.references == ("C1",) and app.guide_step == 4
        yield session.click("tab", "clues")
        yield session.click("clue", "clue-A1")
        assert app.selected == "A1" and session.references == ("B1",)
        yield session.click("tab", "clues")
        yield session.click("clue", "clue-B1")
        assert app.selected == "B1" and not app.guide_visible and app.speech is None
        if size == (1280, 720):
            session.capture("idle-village")

        played = session.state
        yield session.key("escape")
        assert app.dialog == "leave" and session.target("card", "B1") is None
        yield session.click("dismiss-dialog")
        assert app.screen == "board" and session.state == played and app.active_clue == "clue-B1"
        yield session.click("cases")
        assert app.dialog == "leave"
        yield session.key("escape")
        assert app.dialog is None and session.state == played
        yield session.click("auto")
        assert app.dialog == "auto" and not app.auto
        yield session.click("dismiss-dialog")
        assert app.dialog is None and app.pending is None and session.state == played

        yield session.click("tab", "history")
        assert app.tab == "history"
        yield session.click("guide")
        assert app.guide_visible and app.tab == "clues"
        yield session.click("guide")
        assert not app.guide_visible
        yield session.click("restart")
        assert session.state.token.session != initial.token.session
        assert session.state.known == initial.known and session.state.accepted_steps == 0
        assert not session.references and app.controller.get_trace() == ()

        if size[0] == 1280:
            for step, (_, move) in enumerate(tutorial_script(), 1):
                yield session.click("card", move.cell_id)
                assert not session.target("panel").colliderect(session.target("card", move.cell_id))
                yield session.click("verdict", move.verdict)
                yield from session.wait_until(lambda: app.pending is None)
                assert session.state.accepted_steps == step
        else:
            yield session.click("auto")
            yield session.click("start-auto")
            for step in range(1, 9):
                yield from session.wait_until(
                    lambda step=step: session.state.accepted_steps == step
                )
        assert not app.auto and app.pending is None
        assert len(app.controller.get_trace()) == 8
        assert session.state.status == BoardStatus.SOLVED and app.screen == "closed"
        assert app.speech.line == app.case.thanks
        yield session.key("space")
        yield session.click("speech")
        yield session.click("tab", "history")
        assert app.tab == "history" and app.view.scroll_limit > 0
        yield session.click("cases")
        yield session.click("leave")

        yield from session.select_case(1)
        assert app.screen == "opening" and app.case.guide == "Linh"
        yield session.click("board")
        assert session.state.board.size == 4
        assert session.state.board.puzzle_id == "night-market-4x4"
        assert sum(name == "card" for _, name, _ in app.view.hits) == 16
        assert session.target("hint") is None and session.target("auto") is None
        yield session.click("clue-marker", "clue-A1")
        assert session.references == ("B1", "C1", "B2")
        yield session.click("cases")

        yield from session.select_case(2)
        assert app.screen == "opening" and app.case.guide == "An"
        yield session.click("board")
        assert session.state.board.size == 5 and len(session.state.known) == 10
        assert sum(name == "card" for _, name, _ in app.view.hits) == 25
        assert {entry.verdict for entry in session.state.known} == set(Verdict)
        yield session.click("clue-marker", "clue-A1")
        assert app.selected == "A1" and app.active_clue == "clue-A1"
        assert session.references == ("A1", "B1", "C1", "D1", "E1")
        rect = session.target("card", "A1")
        member = session.target("card", "B1")
        assert canvas.get_at((member.centerx, member.y + 1))[:3] == REGION_BLUE
        assert canvas.get_at((rect.centerx, rect.y + 1))[:3] == PAPER
        assert session.target("clue-marker", "clue-A1")
        assert GREEN in {
            canvas.get_at((x, y))[:3]
            for x in range(rect.right - 80, rect.right - 65)
            for y in range(rect.y + 29, rect.y + 42)
        }
        if size == (1280, 720):
            session.capture("compact-riverside")
        yield session.click("tab", "clues")
        yield session.wheel(-2)
        assert 0 < app.scroll < app.view.scroll_limit
        yield session.click("card", "D5")
        assert app.active_clue == "clue-D5" and session.target("clue", "clue-D5")
        yield session.click("tab", "clues")
        yield session.key("page down")
        paged_down = app.scroll
        assert paged_down > 0
        yield session.key("page up")
        assert app.scroll == max(0, paged_down - app.view.record_area.height + 26)
        yield session.click("card", "A1")
        assert app.scroll == 0 and app.active_clue == "clue-A1"

    def start():
        assert main(["play", "--demo", "--window", *map(str, size)]) == 0

    pygame_session(route, start)


@pytest.mark.parametrize("size", [(1280, 720), (1600, 900)])
def test_normal_launcher_uses_real_reasoning_through_completion(pygame_session, size):
    def route(session):
        app = session.app
        assert not app.demo and session.display.get_size() == size
        yield session.key("return")
        yield session.click("area", 0)
        if size[0] == 1280:
            session.capture("01-case-selection")
        yield from session.select_case(0)
        yield session.click("board")
        yield from session.wait_until(lambda: app.pending is None)
        initial = session.state
        assert app.backend == ReasoningStatus.READY and session.target("auto")
        if size[0] == 1280:
            session.capture("02-initial-village")
        yield session.click("clue-marker", "clue-A1")
        assert session.references == ("B1",)
        yield session.click("hint")
        assert app.speech.line == "Checking the clues…"
        yield from session.wait_until(lambda: app.hint_ready_at is None)
        assert app.hint_cell is None and app.hint_stage == 1
        assert app.hint_evidence.clue_ids == ("clue-A1",)
        assert app.hint_evidence.known == ()
        assert app.speech.line == "Look at Alice's statement."
        assert session.state == initial and app.controller.get_trace() == ()
        yield session.click("next-hint")
        assert app.hint_cell == "B1" and app.hint_stage == 2
        assert session.state == initial
        yield session.click("dismiss-hint")
        assert app.hint_stage == 0 and app.hint_cell is None

        yield session.click("card", "C1")
        yield session.click("verdict", Verdict.INNOCENT)
        yield from session.wait_until(lambda: app.pending is None)
        assert session.state == initial and app.message == "Neither verdict is forced."
        yield session.click("cancel-verdict")
        yield session.click("card", "B1")
        yield session.click("verdict", Verdict.INNOCENT)
        yield from session.wait_until(lambda: app.pending is None)
        assert session.state == initial and app.message == "The opposite verdict is forced."
        yield session.click("card", "B1")
        yield session.click("verdict", Verdict.CRIMINAL)
        yield from session.wait_until(lambda: app.pending is None)
        assert session.state.accepted_steps == 1 and app.active_clue == "clue-B1"
        assert len(session.state.known) == len(initial.known) + 1
        assert session.references == ("C1",)
        assert len(app.controller.get_trace()[0].reasoning.queries) == 17
        if size[0] == 1280:
            session.capture("03-open-card")
        played = session.state
        yield session.click("card", "C1")
        yield session.click("mark", "C1")
        yield session.click("mark-color", "Sky")
        assert session.state == played and app.marks == {"C1": "Sky"}
        if size[0] == 1280:
            session.capture("07-marked-card")
        yield session.click("clue-marker", "clue-B1")
        assert app.selected == "B1" and session.references == ("C1",)
        if size[0] == 1280:
            session.capture("04-selected-clue")
        yield session.click("hint")
        yield from session.wait_until(lambda: app.hint_stage == 1)
        assert app.hint_cell is None and app.hint_evidence.clue_ids == ("clue-B1",)
        assert session.state == played and app.marks == {"C1": "Sky"}
        yield session.key("space")
        if size[0] == 1280:
            session.capture("05-hint-evidence")
        yield session.click("next-hint")
        yield session.key("space")
        assert app.hint_cell == "C1" and app.hint_stage == 2
        assert app.selected == "B1" and session.references == ("C1",)
        assert session.state == played and app.marks == {"C1": "Sky"}
        if size[0] == 1280:
            session.capture("06-hint-next-step")
        yield session.click("dismiss-hint")
        assert app.hint_evidence is None and app.marks == {"C1": "Sky"}

        yield session.click("auto")
        yield session.click("start-auto")
        for step in range(2, 9):
            yield from session.wait_until(lambda step=step: session.state.accepted_steps == step)
        assert session.state.status == BoardStatus.SOLVED and app.screen == "closed"
        assert len(app.controller.get_trace()) == 8 and not app.auto
        assert app.completed_cases == {"tutorial-3x3"}
        assert json.loads(app.progress_path.read_text(encoding="utf-8")) == {
            "completed": ["tutorial-3x3"]
        }
        assert app.marks == {"C1": "Sky"}
        yield session.click("cases")
        yield session.click("leave")

        yield from session.select_case(1)
        yield session.click("board")
        yield from session.wait_until(lambda: app.pending is None)
        initial_market = session.state
        assert initial_market.board.puzzle_id == "night-market-4x4" and not app.marks
        assert app.backend == ReasoningStatus.READY and session.target("hint")
        yield session.click("clue-marker", "clue-A1")
        assert session.references == ("B1", "C1", "B2")
        yield session.click("card", "B1")
        yield session.click("verdict", Verdict.CRIMINAL)
        yield from session.wait_until(lambda: app.pending is None)
        assert session.state.accepted_steps == 1
        assert app.active_clue == "clue-B1" and session.references == ("B2", "C2")
        session.capture(f"08-night-market-{size[0]}")
        yield session.click("mark", "B1")
        yield session.click("mark-color", "Mint")
        assert app.marks == {"B1": "Mint"}
        yield session.click("mark", "B1")
        yield session.click("clear-mark")
        assert not app.marks
        yield session.click("mark", "B1")
        yield session.click("mark-color", "Gold")
        assert app.marks == {"B1": "Gold"}
        yield session.click("restart")
        yield from session.wait_until(lambda: app.pending is None)
        assert session.state.known == initial_market.known and not app.marks
        assert session.state.token.session != initial_market.token.session
        yield session.click("cases")
        yield from session.select_case(2)
        yield session.click("board")
        assert not app.layout_only and session.state.board.size == 5
        yield from session.wait_until(lambda: app.pending is None)
        assert session.target("hint") and session.target("auto")

    def start():
        args = [] if size == (1280, 720) else ["--window", *map(str, size)]
        assert main(["play", *args]) == 0

    pygame_session(route, start)


def test_accepted_verdict_flips_the_card_and_restart_clears_it(pygame_session):
    def route(session):
        app = session.app
        yield session.key("return")
        yield session.click("area", 0)
        yield from session.select_case(0)
        yield session.click("board")
        yield from session.wait_until(lambda: app.pending is None)
        assert app.flip is None
        yield session.click("card", "B1")
        yield session.key("c")
        yield from session.wait_until(lambda: session.state.accepted_steps == 1)
        assert app.flip is not None and app.flip[0] == "B1"
        yield None
        assert session.target("card", "B1")
        yield session.click("restart")
        assert app.flip is None
        yield from session.wait_until(lambda: app.pending is None)
        assert session.state.accepted_steps == 0 and app.flip is None

    pygame_session(route, lambda: main(["play"]))


def test_idle_board_slows_down_and_history_reads_cached_trace(pygame_session):
    def route(session):
        app = session.app
        yield session.key("return")
        yield session.click("area", 0)
        yield from session.select_case(0)
        yield session.click("board")
        yield from session.wait_until(lambda: app.pending is None)
        yield from session.wait_until(lambda: not app.animating)
        assert app.trace == ()
        yield session.click("card", "B1")
        yield session.key("c")
        yield from session.wait_until(lambda: session.state.accepted_steps == 1)
        assert app.animating and app.flip[0] == "B1"
        assert app.trace == app.controller.get_trace() and len(app.trace) == 1
        yield from session.wait_until(lambda: not app.animating)
        yield session.click("tab", "history")
        assert app.tab == "history" and not app.animating
        yield session.click("restart")
        assert app.trace == ()

    pygame_session(route, lambda: main(["play"]))


@pytest.mark.parametrize(
    ("outcome", "message"),
    [
        (SATOutcome.TIMEOUT, "Reasoning timed out."),
        (None, "Reasoning failed. Try again."),
    ],
)
def test_hint_reports_timeout_and_error_without_reveal(pygame_session, outcome, message):
    from griductive.ui.contract import launch

    class InterruptedSolver(StudentDPLL):
        def solve(self, cnf, **kwargs):
            if outcome is None:
                raise RuntimeError("Solver failed")
            return SATResult(outcome)

    controller = Controller(StudentLogicAgent(StudentEncoder(), InterruptedSolver()))

    def route(session):
        app = session.app
        yield session.click("play")
        yield from session.select_case(0)
        yield session.click("board")
        yield from session.wait_until(lambda: app.pending is None)
        initial = session.state
        yield session.click("hint")
        yield from session.wait_until(lambda: app.hint_ready_at is None)
        assert app.hint_cell is None and app.speech.line == message
        assert session.state == initial and controller.get_trace() == ()

    pygame_session(route, lambda: launch(controller))


@pytest.mark.parametrize("interrupt", ["stop", "restart", "load"])
def test_auto_step_and_interruption_through_launcher(pygame_session, interrupt):
    from griductive.ui.contract import launch

    entered, release, returned = Event(), Event(), Event()

    class SlowAfterFirstMove(StudentLogicAgent):
        def choose_next(self, state, **kwargs):
            if state.accepted_steps != 1:
                return super().choose_next(state, **kwargs)
            entered.set()
            assert release.wait(4)
            # Deliberately ignore cancellation, so Controller and UI must discard the result.
            result = super().choose_next(state)
            returned.set()
            return result

    controller = Controller(SlowAfterFirstMove(StudentEncoder(), StudentDPLL()))

    def route(session):
        app = session.app
        yield session.click("play")
        yield from session.select_case(0)
        yield session.click("board")
        yield from session.wait_until(lambda: app.pending is None)
        yield session.click("auto")
        yield session.click("start-auto")
        yield from session.wait_until(lambda: session.state.accepted_steps == 1)
        assert not entered.is_set() and len(controller.get_trace()) == 1
        yield from session.wait_until(entered.is_set)
        assert session.state.accepted_steps == 1
        if interrupt == "load":
            yield session.click("cases")
            assert app.dialog == "leave" and app.pending
            before = session.state
            yield session.click("dismiss-dialog")
            assert session.state == before and app.auto and app.pending
            yield session.key("escape")
            yield session.click("leave")
            yield from session.select_case(1)
            yield session.click("board")
        else:
            yield session.click(interrupt)
        expected = session.state
        release.set()
        yield from session.wait_until(returned.is_set)
        yield from session.wait_until(lambda: app.pending is None)
        assert not app.auto and app.pending is None
        assert session.state == expected == controller.get_public_state()
        assert expected.accepted_steps == (1 if interrupt == "stop" else 0)
        assert len(controller.get_trace()) == expected.accepted_steps
        assert app.active_clue is None
        if interrupt == "stop":
            yield from session.wait_until(lambda: app.stopped_auto is None)
            assert app.auto_stats.status == "Stopped" and app.auto_stats.accepted == 1
            verified = len(controller.get_trace()[0].reasoning.queries)
            assert app.auto_stats.sat_calls > verified
        else:
            assert app.auto_stats is None and app.stopped_auto is None

    pygame_session(route, lambda: launch(controller))


def test_all_production_cases_load_from_their_areas(pygame_session):
    from griductive.benchmark.suite import PRODUCTION_CASES
    from griductive.ui.cases import CASES

    files = {Path(path).name for path in PRODUCTION_CASES}
    assert {case.puzzle for case in CASES if not case.layout_only} == files

    def route(session):
        yield session.click("play")
        for index, case in enumerate(CASES):
            if case.layout_only:
                continue
            yield from session.select_case(index)
            assert session.app.screen == "opening"
            assert session.state.board.puzzle_id == case.id
            assert session.state.board.size == case.size
            yield session.click("board")
            yield from session.wait_until(lambda: session.app.pending is None)
            assert not session.app.layout_only and session.target("hint")
            yield session.click("cases")
            assert session.app.screen == "cases"
            assert session.app.area.art == case.art

    pygame_session(route, lambda: main(["play"]))


@pytest.mark.parametrize("interrupt", ["close", "restart", "leave", "load", "auto"])
def test_inflight_hint_cannot_restore_obsolete_overlays(pygame_session, interrupt):
    from griductive.ui.contract import launch

    entered, release, returned = Event(), Event(), Event()

    class SlowProofAgent(StudentLogicAgent):
        def explain_move(self, state, move, **options):
            entered.set()
            assert release.wait(4.0)
            result = super().explain_move(state, move)
            returned.set()
            return result

    def route(session):
        app = session.app
        yield session.click("play")
        yield from session.select_case(0)
        yield session.click("board")
        yield from session.wait_until(lambda: app.pending is None)
        initial = session.state
        yield session.click("hint")
        yield from session.wait_until(entered.is_set)
        job = app.pending
        assert job.kind == "hint"
        yield session.key("h")
        assert app.pending is job
        if interrupt == "close":
            yield session.click("dismiss-hint")
        elif interrupt == "restart":
            yield session.click("restart")
        elif interrupt == "auto":
            yield session.click("auto")
            yield session.click("start-auto")
        else:
            yield session.click("cases")
            yield session.click("leave")
            assert app.screen == "cases"
            if interrupt == "load":
                yield from session.select_case(1)
                yield session.click("board")
        assert job.work.cancelled()
        release.set()
        yield from session.wait_until(returned.is_set)
        assert app.hint_evidence is None and app.hint_cell is None and app.hint_stage == 0
        if interrupt == "close":
            assert session.state == initial
        elif interrupt == "restart":
            assert session.state.token.session != initial.token.session
            assert session.state.known == initial.known
        elif interrupt == "load":
            assert session.state.board.puzzle_id == "night-market-4x4"
        elif interrupt == "auto":
            yield from session.wait_until(lambda: session.state.accepted_steps >= 1)
            yield session.click("stop")
            assert app.hint_evidence is None and app.hint_stage == 0

    controller = Controller(SlowProofAgent(StudentEncoder(), StudentDPLL()))
    try:
        pygame_session(route, lambda: launch(controller))
    finally:
        release.set()


@pytest.mark.parametrize("size", [(1280, 720), (1600, 900)])
def test_riverside_live_stats_exact_through_completion(pygame_session, size, monkeypatch):
    from griductive.ui import app as frontend

    monkeypatch.setattr(frontend, "AUTO_STEP_DELAY_MS", 100)

    def route(session):
        app = session.app
        yield session.click("play")
        yield from session.select_case(2)
        yield session.click("board")
        yield from session.wait_until(lambda: app.pending is None)
        assert session.display.get_size() == size
        initial = session.state
        assert app.knowledge == app.controller.knowledge_counts(initial)
        assert app.knowledge.primary_variables == 25 and app.knowledge.active_clues == 3
        yield session.click("card", "A1")
        assert session.references == ("A1", "B1", "C1", "D1", "E1")
        session.capture(f"riverside-board-{size[0]}")
        yield session.click("hint")
        yield from session.wait_until(lambda: app.hint_stage == 1)
        assert app.hint_cell is None and session.state == initial
        yield session.click("next-hint")
        assert app.hint_cell == "B1" and session.state == initial
        yield session.click("dismiss-hint")
        yield session.click("card", "B1")
        yield session.key("i")
        yield from session.wait_until(lambda: app.pending is None)
        assert app.error and session.state == initial
        yield session.key("c")
        yield from session.wait_until(lambda: session.state.accepted_steps == 1)
        assert app.auto_stats is None and app.knowledge.active_clues == 4
        yield session.click("auto")
        yield session.click("start-auto")
        assert app.tab == "stats"
        yield from session.wait_until(lambda: app.auto_stats.accepted >= 1)
        assert app.tab == "stats" and app.selected == "B1" and app.active_clue == "clue-B1"
        session.capture(f"riverside-stats-running-{size[0]}")
        yield session.click("tab", "history")
        yield from session.wait_until(lambda: app.auto_stats.accepted >= 2)
        assert app.tab == "history"
        yield session.click("tab", "stats")
        while app.auto:
            revision = app.state.token.revision
            yield from session.wait_until(
                lambda revision=revision: not app.auto or app.state.token.revision > revision
            )
        assert app.screen == "closed" and app.auto_stats.status == "Solved"
        assert "riverside-pier-5x5" in app.completed_cases
        yield session.key("space")
        yield session.click("speech")
        assert app.tab == "stats" and app.knowledge.active_clues == 25
        yield from session.wait_until(lambda: not app.animating)
        session.capture(f"riverside-stats-solved-{size[0]}")
        run = app.auto_stats
        queries = [query for entry in app.trace[1:] for query in entry.reasoning.queries]
        assert run.accepted == run.remaining_at_start == 21
        assert not run.partial_sat and not run.partial_reasoning
        assert run.sat_calls == len(queries)
        for field in ("decisions", "propagations", "backtracks"):
            assert getattr(run, field) == sum(
                getattr(query.result.stats, field) for query in queries
            )
        assert run.sat_seconds == pytest.approx(
            sum(query.result.stats.runtime_seconds for query in queries)
        )
        assert run.reasoning_seconds >= run.sat_seconds > 0

        yield session.click("card", "E5")
        assert app.tab == "clues" and app.active_clue == "clue-E5" and app.scroll > 0
        assert session.target("clue", "clue-E5") and session.target("mark", "E5")
        session.capture(f"riverside-many-clues-{size[0]}")
        yield session.click("clue", "clue-E5")
        assert app.selected == "E5"
        yield session.click("card", "A1")
        assert app.scroll == 0 and app.active_clue == "clue-A1"
        yield session.click("restart")
        assert app.auto_stats is None and app.knowledge == app.controller.knowledge_counts(initial)

    pygame_session(route, lambda: main(["play", "--window", *map(str, size)]))


def test_stats_keep_terminal_verification_queries(pygame_session):
    from griductive.sat.models import SolverStats
    from griductive.ui.contract import launch

    class TimeoutOnVerification(StudentLogicAgent):
        def classify_all(self, state, **kwargs):
            result = super().classify_all(state, **kwargs)
            if not self.in_verification:
                return result
            from dataclasses import replace

            query = result.trace.queries[0]
            timeout = SATResult(SATOutcome.TIMEOUT, stats=SolverStats(2, 3, 1, 0.002))
            trace = replace(result.trace, queries=(replace(query, result=timeout),))
            return replace(result, trace=trace, cells=(), status=ReasoningStatus.TIMEOUT)

        in_verification = True

        def choose_next(self, state, **kwargs):
            self.in_verification = False
            try:
                return super().choose_next(state, **kwargs)
            finally:
                self.in_verification = True

    encoder = StudentEncoder()
    controller = Controller(
        TimeoutOnVerification(encoder, StudentDPLL()), encoder=encoder, solver_name="Recursive DPLL"
    )

    def route(session):
        app = session.app
        yield session.click("play")
        yield from session.select_case(0)
        yield session.click("board")
        yield from session.wait_until(lambda: app.pending is None)
        before = session.state
        yield session.click("auto")
        yield session.click("start-auto")
        yield from session.wait_until(lambda: not app.auto)
        assert app.auto_stats.status == "Timeout" and app.auto_stats.accepted == 0
        assert app.auto_stats.sat_calls == 18  # 17 investigation queries, one terminal recheck
        assert app.auto_stats.decisions == 2 and app.auto_stats.backtracks == 1
        assert session.state == before and not app.trace
        assert not app.auto_stats.partial_sat and not app.auto_stats.partial_reasoning

    pygame_session(route, lambda: launch(controller))


def test_clue_focus_uses_structured_roles_and_exact_intersections(puzzle_path):
    from griductive.domain.models import Clue, ClueKind, Parity, Region, RegionKind
    from griductive.game.puzzle import load_puzzle
    from griductive.ui.interaction import ClueFocus

    board = load_puzzle(puzzle_path).board
    for kind in (ClueKind.FACT, ClueKind.SAME, ClueKind.DIFFERENT):
        targets = ("A1",) if kind == ClueKind.FACT else ("A1", "C3")
        focus = ClueFocus.from_clue("A1", Clue("choice", kind, targets=targets), board)
        assert focus.role("A1") == "owner"
        assert focus.direct == set(targets) and not focus.members
        assert focus.role("C3") == ("unrelated" if len(targets) == 1 else "direct")

    row = Region(RegionKind.ROW, row=2)
    column = Region(RegionKind.COLUMN, column="C")
    cells = Region(RegionKind.CELLS, cells=("A2", "B2", "C2"))
    for region, expected in (
        (row, {"A2", "B2", "C2"}),
        (column, {"C1", "C2", "C3"}),
        (cells, {"A2", "B2", "C2"}),
    ):
        focus = ClueFocus.from_clue(
            "A1", Clue("count", ClueKind.EXACTLY, region=region, k=1), board
        )
        assert not focus.direct and focus.members == expected
        assert all(focus.role(cell) == "member" for cell in expected)

    neighbor_pair = Region(
        RegionKind.INTERSECTION,
        regions=(
            Region(RegionKind.NEIGHBORS, center="A1"),
            Region(RegionKind.NEIGHBORS, center="C1"),
        ),
    )
    intersection = Region(RegionKind.INTERSECTION, regions=(neighbor_pair, row))
    for kind in (ClueKind.EXACTLY, ClueKind.AT_LEAST, ClueKind.AT_MOST, ClueKind.PARITY):
        focus = ClueFocus.from_clue(
            "A1", Clue("overlap", kind, region=intersection, parity=Parity.ODD), board
        )
        assert focus.direct == {"A1", "C1"}
        assert focus.members == {"B2"}
        assert [focus.role(id_) for id_ in ("A1", "C1", "B2", "B1")] == [
            "owner",
            "direct",
            "member",
            "unrelated",
        ]


@pytest.mark.parametrize("demo", [False, True])
def test_launch_modes_label_only_demo_and_layout(pygame_session, monkeypatch, demo):
    from griductive.ui.view import PreviewView

    labels = []
    draw, text, pill = PreviewView.draw, PreviewView.text, PreviewView.pill

    def draw_labels(view, app, mouse):
        labels.clear()
        draw(view, app, mouse)

    def note_text(view, value, *args, **kwargs):
        labels.append(value)
        return text(view, value, *args, **kwargs)

    def note_pill(view, value, *args, **kwargs):
        labels.append(value)
        return pill(view, value, *args, **kwargs)

    monkeypatch.setattr(PreviewView, "draw", draw_labels)
    monkeypatch.setattr(PreviewView, "text", note_text)
    monkeypatch.setattr(PreviewView, "pill", note_pill)

    def route(session):
        assert ("Demo mode" in labels) == demo
        assert "Normal mode" not in labels
        yield session.click("play")
        assert ("Demo mode" in labels) == demo
        assert "Normal mode" not in labels
        yield session.click("area", 2)
        assert not any("Normal mode" in label for label in labels)
        yield session.click("case", 2)
        assert ("Layout preview" in labels) == demo
        assert "Normal mode" not in labels
        yield session.click("board")
        subtitle = "5 × 5  ·  Layout preview" if demo else "5 × 5"
        assert subtitle in labels
        assert not any("Normal mode" in label for label in labels)

    pygame_session(route, lambda: main(["play", "--demo"] if demo else ["play"]))


@pytest.mark.parametrize("size", [(1280, 720), (1600, 900)])
def test_polished_clue_focus_and_shared_annotations(pygame_session, size):
    from griductive.ui.interaction import MARK_COLORS, REVIEWED
    from griductive.ui.style import AMBER, PAPER, REGION_BLUE
    from griductive.ui.view import NOTEBOOK, REVIEW_COLOR

    def route(session):
        app = session.app
        width = size[0]
        session.capture(f"title-{width}")
        yield session.click("play")
        session.capture(f"areas-{width}")
        yield session.click("area", 0)
        session.capture(f"cases-{width}")
        yield session.click("case", 0)
        yield session.click("board")
        yield from session.wait_until(lambda: app.pending is None)
        before = session.state
        board = app.view.canvas

        def pixel(cell, top=False):
            rect = app.view.card_rects[cell]
            pos = (rect.centerx, rect.y + 1) if top else (rect.right - 12, rect.bottom - 14)
            return board.get_at(pos)[:3]

        def badge(cell):
            rect = app.view.card_rects[cell]
            return board.get_at((rect.right - 30, rect.y + 10))[:3]

        def notebook_mark(cell):
            rects = [
                r for r, action, target in app.view.hits if action == "mark" and target == cell
            ]
            rect = next(r for r in rects if r.x >= NOTEBOOK.x)
            return board.get_at((rect.x + 9, rect.centery - 2))[:3]

        def click_mark(cell, *, sidebar):
            rect = next(
                r
                for r, name, target in app.view.hits
                if name == "mark" and target == cell and (r.x >= NOTEBOOK.x) == sidebar
            )
            return session.pygame.event.Event(
                session.pygame.MOUSEBUTTONDOWN, button=1, pos=session.position(rect)
            )

        assert app.tab == "clues" and session.target("clue", "clue-A1")
        assert not session.target("tab", "details") and not session.target("clue", "clue-B1")
        before_dim = pixel("C1")
        yield session.click("tab", "history")
        yield session.click("card", "A1")
        assert app.tab == "clues" and app.selected == "A1" and app.active_clue == "clue-A1"
        assert pixel("A1", top=True) == PAPER and pixel("B1", top=True) == AMBER
        assert sum(pixel("C1")) < sum(before_dim) and session.target("card", "C1")
        session.capture(f"fact-clue-sync-{width}")

        yield session.click("clear-focus")
        assert app.clue_focus is None and pixel("C1") == before_dim
        yield session.click("clue", "clue-A1")
        assert app.selected == "A1" and app.active_clue == "clue-A1"
        for color in MARK_COLORS:
            yield click_mark("A1", sidebar=True)
            assert app.mark_target == "A1" and session.target("mark-reviewed")
            if color == "Plum":
                session.capture(f"mark-palette-{width}")
            yield session.click("mark-color", color)
            assert app.marks == {"A1": color}
            assert badge("A1") == notebook_mark("A1") == MARK_COLORS[color]
        session.capture(f"color-mark-both-{width}")

        yield click_mark("A1", sidebar=False)
        yield session.click("mark-reviewed")
        assert app.marks == {"A1": REVIEWED} and app.active_clue == "clue-A1"
        assert badge("A1") == notebook_mark("A1") == REVIEW_COLOR
        session.capture(f"reviewed-both-{width}")

        yield session.click("card", "B1")
        assert app.clue_focus is None and session.target("verdict", Verdict.CRIMINAL)
        yield click_mark("B1", sidebar=False)
        assert app.action_card is None and not session.target("mark-reviewed")
        yield session.click("mark-color", "Gold")
        assert not session.target("clue", "clue-B1") and session.state == before and not app.trace
        yield session.click("tab", "stats")
        assert app.marks == {"A1": REVIEWED, "B1": "Gold"}
        yield session.click("card", "B1")
        yield session.click("verdict", Verdict.CRIMINAL)
        yield from session.wait_until(lambda: app.pending is None and not app.animating)
        assert session.state.accepted_steps == 1 and app.marks["B1"] == "Gold"
        assert app.trace[-1].reasoning.active_clue_ids == ("clue-A1",)
        assert app.tab == "clues" and app.selected == "B1" and session.target("clue", "clue-B1")
        assert badge("B1") == notebook_mark("B1") == MARK_COLORS["Gold"]
        session.capture(f"open-and-closed-portraits-{width}")

        yield click_mark("A1", sidebar=True)
        assert app.selected == "B1" and app.active_clue == "clue-B1"
        yield session.click("mark-color", "Mint")
        assert app.marks["A1"] == "Mint"
        yield click_mark("A1", sidebar=True)
        yield session.click("clear-mark")
        assert "A1" not in app.marks
        yield session.click("cases")
        yield session.click("leave")
        assert not app.marks
        yield from session.select_case(6)
        yield session.click("board")
        yield from session.wait_until(lambda: app.pending is None)
        assert not app.marks and session.state.board.puzzle_id == "canal-watch-4x4"
        yield session.click("card", "A1")
        assert app.clue_focus.role("A1") == "owner"
        assert app.clue_focus.role("B1") == "direct"
        assert app.clue_focus.role("C2") == "member"
        assert app.clue_focus.role("D4") == "unrelated"
        assert [pixel(cell, top=True) for cell in ("A1", "B1", "C2")] == [PAPER, AMBER, REGION_BLUE]
        session.capture(f"neighbor-clue-roles-{width}")
        yield session.click("card", "D4")
        assert app.clue_focus is None and session.target("verdict", Verdict.INNOCENT)

    pygame_session(route, lambda: main(["play", "--window", *map(str, size)]))


def test_villager_cache_preserves_alpha_at_open_and_closed_card_sizes(pygame_session):
    from griductive.ui.style import atlas, villager

    def route(session):
        assert atlas("cast-lantern").get_size() == atlas("cast-lantern-cutouts").get_size()
        for index in range(16):
            for size in (26, 73):
                cutout = villager(index, size)
                assert cutout.get_size() == (size, size) and cutout is villager(index, size)
                filled = session.pygame.mask.from_surface(cutout, 10).count()
                assert 0 < filled < size**2

        yield session.click("play")

    pygame_session(route, lambda: main(["play"]))
