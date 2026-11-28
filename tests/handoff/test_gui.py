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
from griductive.ui.cases import AREAS

pytestmark = pytest.mark.handoff


@pytest.fixture
def pygame_session(monkeypatch, tmp_path):
    monkeypatch.setenv("GRIDUCTIVE_PROGRESS", str(tmp_path / "progress.json"))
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

    def when(self, action, value=None):
        """Click a target once the board's motion has put it on screen (cards are dealt
        before their clues turn over; the hint slip waits for the hinted card)."""
        yield from self.wait_until(lambda: self.target(action, value) is not None)
        yield self.click(action, value)

    def select_case(self, index):
        from griductive.ui.cases import AREAS, CASES

        area = next(i for i, item in enumerate(AREAS) if item.art == CASES[index].art)
        if self.app.screen == "cases" and self.app.area != AREAS[area]:
            yield self.click("areas")
        if self.app.screen in ("title", "areas"):
            # the title doubles as the area picker: choose a chip, then Deal
            if self.app.title_area != area:
                yield self.click("pick-area", area)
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
        # 300 frames (5 s at the active rate) covers the longest motion: a solved board's
        # wave and accepted slip before the guide's thanks
        for _ in range(300):
            if predicate():
                return
            yield None
        pytest.fail("Expected preview state was not reached.")

    def settle(self):
        """Wait for the board to stop moving: a 5×5 deal turns ten open cards over one
        after another, which takes about 8 s."""
        for _ in range(900):
            if not self.app.animating:
                return
            yield None
        pytest.fail("The board kept moving.")

    def capture(self, name):
        destination = os.environ.get("GRIDUCTIVE_SCREENSHOTS")
        if destination:
            path = Path(destination)
            path.mkdir(parents=True, exist_ok=True)
            self.pygame.image.save(self.display, path / f"{name}.png")


@pytest.mark.parametrize("size", [(1280, 720), (1600, 900)])
def test_demo_launcher_through_case_closed_and_larger_layouts(pygame_session, size):
    def route(session):
        from griductive.ui.tabletop.cards import CARD
        from griductive.ui.tabletop.view import GREEN, RUST

        app = session.app
        assert app.demo and session.display.get_size() == size
        yield session.click("help")
        assert app.screen == "help"
        yield session.click("title")
        assert app.screen == "title"
        yield from session.select_case(0)
        assert app.screen == "opening" and app.case.guide == "Mai"
        first_line = app.speech.line
        yield from session.when("speech")
        assert app.speech.line == first_line and app.speech.count(app.now) == len(first_line)
        yield session.key("space")
        assert app.screen == "opening" and app.speech.index == 1
        yield session.click("board")
        initial = session.state
        assert initial.board.size == 3 and app.guide_step == 0 and app.speech is None
        assert tuple(clue.id for clue in initial.revealed_clues) == ("clue-A1",)

        yield from session.when("clue-marker", "clue-A1")
        assert app.selected == "A1" and app.references == ("B1",) and app.guide_step == 1
        yield session.click("card", "B1")
        assert app.active_clue == "clue-A1" and app.guide_step == 2 and app.action_card == "B1"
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
        # the refusal slip covers the verdict pair; the card stays selected for another try
        assert app.action_card == "B1" and session.target("verdict", Verdict.CRIMINAL) is None
        yield session.key("escape")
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
        assert app.references == ("C1",) and app.guide_step == 3 and app.hint_cell is None
        assert app.action_card is None
        # the new clue can be selected on the card once it has turned over
        yield from session.wait_until(lambda: session.target("clue-marker", "clue-B1"))
        assert [clue.text for clue in session.state.revealed_clues] == [
            "Ben is criminal.",
            "Clara is innocent.",
        ]
        yield session.key("c")
        assert len(app.controller.get_trace()) == 1 and session.state.accepted_steps == 1

        yield session.click("card", "A1")
        assert app.active_clue == "clue-A1" and app.references == ("B1",)
        yield from session.when("clue-marker", "clue-B1")
        assert app.selected == "B1" and app.references == ("C1",) and app.guide_step == 4
        yield session.click("tab", "clues")
        yield session.click("clue", "clue-A1")
        assert app.selected == "A1" and app.references == ("B1",)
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
        assert not app.references and app.controller.get_trace() == ()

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
        yield from session.when("speech")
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
        yield from session.when("clue-marker", "clue-A1")
        assert app.references == ("B1", "C1", "B2")
        yield session.click("cases")

        yield from session.select_case(2)
        assert app.screen == "opening" and app.case.guide == "An"
        yield session.click("board")
        assert session.state.board.size == 5 and len(session.state.known) == 10
        assert sum(name == "card" for _, name, _ in app.view.hits) == 25
        assert {entry.verdict for entry in session.state.known} == set(Verdict)
        yield from session.when("clue-marker", "clue-A1")
        assert app.selected == "A1" and app.active_clue == "clue-A1"
        assert app.references == ("A1", "B1", "C1", "D1", "E1")
        assert session.target("clue-marker", "clue-A1")
        # once the deal has turned every open card over, each shows its verdict tab
        # (A1 innocent, B1 criminal) on a cream face
        yield from session.settle()
        for cell, colour in (("A1", GREEN), ("B1", RUST)):
            rect = session.target("card", cell)
            colours = {
                canvas.get_at((x, y))[:3]
                for x in range(rect.x, rect.x + 30)
                for y in range(rect.y - 10, rect.y + 50)
            }
            assert colour in colours and CARD in colours
        if size == (1280, 720):
            session.capture("compact-riverside")
        yield session.click("tab", "clues")
        yield session.wheel(-2)
        assert 0 < app.scroll < app.view.scroll_limit
        yield session.click("card", "D5")
        # the inspector turns back to the Card tab with D5's clue on it
        assert app.active_clue == "clue-D5" and app.selected == "D5" and app.tab == "details"
        yield session.click("tab", "clues")
        yield session.key("page down")
        assert app.scroll > 0
        yield session.key("page up")
        assert app.scroll == 0

    def start():
        assert main(["play", "--demo", "--window", *map(str, size)]) == 0

    pygame_session(route, start)


@pytest.mark.parametrize("size", [(1280, 720), (1600, 900)])
def test_normal_launcher_uses_real_reasoning_through_completion(pygame_session, size):
    def route(session):
        app = session.app
        assert not app.demo and session.display.get_size() == size
        yield session.key("return")
        assert app.screen == "cases" and app.area == AREAS[1]
        if size[0] == 1280:
            session.capture("01-case-selection")
        yield from session.select_case(0)
        yield session.click("board")
        yield from session.wait_until(lambda: app.pending is None)
        initial = session.state
        assert app.backend == ReasoningStatus.READY and session.target("auto")
        if size[0] == 1280:
            session.capture("02-initial-village")
        yield from session.when("clue-marker", "clue-A1")
        assert app.references == ("B1",)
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
        yield from session.when("dismiss-hint")
        assert app.hint_stage == 0 and app.hint_cell is None

        yield session.click("card", "C1")
        yield session.click("verdict", Verdict.INNOCENT)
        yield from session.wait_until(lambda: app.pending is None)
        assert session.state == initial and app.message == "Neither verdict is forced."
        yield session.key("escape")
        yield session.click("card", "B1")
        yield session.click("verdict", Verdict.INNOCENT)
        yield from session.wait_until(lambda: app.pending is None)
        assert session.state == initial and app.message == "The opposite verdict is forced."
        yield session.click("card", "B1")
        yield session.click("verdict", Verdict.CRIMINAL)
        yield from session.wait_until(lambda: app.pending is None)
        assert session.state.accepted_steps == 1 and app.active_clue == "clue-B1"
        assert len(session.state.known) == len(initial.known) + 1
        assert app.references == ("C1",)
        assert len(app.controller.get_trace()[0].reasoning.queries) == 17
        if size[0] == 1280:
            session.capture("03-open-card")
        played = session.state
        yield session.click("card", "C1")
        yield session.click("mark")
        yield session.click("mark-color", "Sky")
        assert session.state == played and app.marks == {"C1": "Sky"}
        if size[0] == 1280:
            session.capture("07-marked-card")
        yield from session.when("clue-marker", "clue-B1")
        assert app.selected == "B1" and app.references == ("C1",)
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
        assert app.selected == "B1" and app.references == ("C1",)
        assert session.state == played and app.marks == {"C1": "Sky"}
        if size[0] == 1280:
            session.capture("06-hint-next-step")
        yield from session.when("dismiss-hint")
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
        yield from session.when("clue-marker", "clue-A1")
        assert app.references == ("B1", "C1", "B2")
        yield session.click("card", "B1")
        yield session.click("verdict", Verdict.CRIMINAL)
        yield from session.wait_until(lambda: app.pending is None)
        assert session.state.accepted_steps == 1
        assert app.active_clue == "clue-B1" and app.references == ("B2", "C2")
        session.capture(f"08-night-market-{size[0]}")
        yield session.click("mark")
        yield session.click("mark-color", "Mint")
        assert app.marks == {"B1": "Mint"}
        yield session.click("mark")
        yield session.click("clear-mark")
        assert not app.marks
        yield session.click("mark")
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
        assert app.screen == "cases" and app.area == AREAS[1]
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
        assert app.screen == "cases" and app.area == AREAS[1]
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
        assert app.tab == "history" and app.pending is None
        # the notebook swaps cards, then the board idles again
        yield from session.wait_until(lambda: not app.animating)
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
        assert app.active_clue == ("clue-B1" if interrupt == "stop" else None)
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
            yield from session.when("dismiss-hint")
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
        yield from session.select_case(2)
        yield session.click("board")
        yield from session.wait_until(lambda: app.pending is None)
        assert session.display.get_size() == size
        initial = session.state
        assert app.knowledge == app.controller.knowledge_counts(initial)
        assert app.knowledge.primary_variables == 25 and app.knowledge.active_clues == 3
        yield session.click("card", "A1")
        assert app.references == ("A1", "B1", "C1", "D1", "E1")
        session.capture(f"riverside-board-{size[0]}")
        yield session.click("hint")
        yield from session.wait_until(lambda: app.hint_stage == 1)
        assert app.hint_cell is None and session.state == initial
        yield session.click("next-hint")
        assert app.hint_cell == "B1" and session.state == initial
        yield from session.when("dismiss-hint")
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
        yield from session.when("speech")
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
