"""Drive the real Pygame launcher with pointer and keyboard events."""

import os
from pathlib import Path
from threading import Event

import pytest

from griductive.application.controller import Controller
from griductive.cli import main
from griductive.development.doubles import ScriptedPublicAgent, tutorial_script
from griductive.domain.contracts import ReasoningStatus
from griductive.domain.models import BoardStatus, Verdict

pytestmark = pytest.mark.handoff


@pytest.fixture
def pygame_session(monkeypatch):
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
        from griductive.ui.style import AMBER, GREEN, PAPER
        from griductive.ui.view import HINT

        app = session.app
        assert app.demo and session.display.get_size() == size
        yield session.click("help")
        assert app.screen == "help"
        yield session.click("title")
        yield session.click("play")
        assert app.screen == "cases"
        yield session.click("case", 0)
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

        yield session.click("clue", "clue-A1")
        assert app.selected == "A1" and app.references == ("B1",) and app.guide_step == 1
        yield session.click("card", "B1")
        assert app.active_clue == "clue-A1" and app.guide_step == 2 and app.action_card == "B1"
        rect = session.target("card", "B1")
        portrait_pixel = (rect.x + 30, rect.y + 55)
        portrait_before = app.view.canvas.get_at(portrait_pixel)
        panel = session.target("panel")
        assert not panel.colliderect(rect) and app.view.canvas.get_rect().contains(panel)
        assert session.target("verdict", Verdict.CRIMINAL)
        yield session.key("escape")
        assert app.screen == "board" and app.action_card is None and app.guide_step == 1
        yield session.click("hint")
        assert app.speech.line == "Checking the clues…"
        yield from session.wait_until(lambda: app.hint_ready_at is None)
        assert app.hint_cell == "B1" and app.hint_message == "Try B1 as Criminal."
        assert session.state == initial and app.controller.get_trace() == ()
        assert not session.target("speech").colliderect(rect)
        yield session.key("space")
        assert app.speech.count(app.now) == len(app.hint_message)
        canvas = app.view.canvas
        assert canvas.get_at((rect.right - 13, rect.y + 11))[:3] == AMBER
        assert canvas.get_at((rect.x + 5, rect.y + 5))[:3] == PAPER
        assert canvas.get_at((rect.centerx - 25, rect.y + 7))[:3] == HINT
        if size == (1280, 720):
            session.capture("hint-with-mai")
        yield session.key("escape")
        assert app.speech is None and app.screen == "board" and app.hint_cell == "B1"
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
        assert app.references == ("C1",) and app.guide_step == 3 and app.hint_cell is None
        assert app.action_card is None and session.target("clue", "clue-B1")
        assert canvas.get_at(portrait_pixel) == portrait_before
        assert [clue.text for clue in session.state.revealed_clues] == [
            "Ben is criminal.",
            "Clara is innocent.",
        ]
        yield session.key("c")
        assert len(app.controller.get_trace()) == 1 and session.state.accepted_steps == 1

        yield session.click("card", "A1")
        assert app.active_clue == "clue-A1" and app.references == ("B1",)
        yield session.click("clue-marker", "clue-B1")
        assert app.selected == "B1" and app.references == ("C1",) and app.guide_step == 4
        yield session.click("clue", "clue-A1")
        assert app.selected == "A1" and app.references == ("B1",)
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
        yield session.click("speech")
        yield session.click("tab", "history")
        assert app.tab == "history" and app.view.scroll_limit > 0
        yield session.click("cases")
        yield session.click("leave")

        yield session.click("case", 1)
        assert app.screen == "opening" and app.case.guide == "Linh"
        yield session.click("board")
        assert session.state.board.size == 4
        assert session.state.board.puzzle_id == "regions-4x4"
        assert sum(name == "card" for _, name, _ in app.view.hits) == 16
        assert session.target("hint") is None and session.target("auto") is None
        yield session.click("clue", "clue-A1")
        assert app.references == ("B1",)
        yield session.click("cases")

        yield session.click("case", 2)
        assert app.screen == "opening" and app.case.guide == "An"
        yield session.click("board")
        assert session.state.board.size == 5 and len(session.state.known) == 10
        assert sum(name == "card" for _, name, _ in app.view.hits) == 25
        assert {entry.verdict for entry in session.state.known} == set(Verdict)
        yield session.click("clue-marker", "clue-A1")
        assert app.selected == "A1" and app.active_clue == "clue-A1"
        assert app.references == ("A1", "B1", "C1", "D1", "E1")
        rect = session.target("card", "A1")
        assert canvas.get_at((rect.right - 13, rect.y + 11))[:3] == AMBER
        assert canvas.get_at((rect.x + 5, rect.y + 5))[:3] == PAPER
        assert session.target("clue-marker", "clue-A1")
        assert GREEN in {
            canvas.get_at((x, y))[:3]
            for x in range(rect.x + 56, rect.x + 70)
            for y in range(rect.y + 47, rect.y + 64)
        }
        if size == (1280, 720):
            session.capture("compact-riverside")
        yield session.wheel(-2)
        assert 0 < app.scroll < app.view.scroll_limit
        yield session.click("card", "D5")
        assert app.active_clue == "clue-D5" and session.target("clue", "clue-D5")
        yield session.key("page up")
        assert app.scroll < app.view.scroll_limit
        yield session.key("page down")
        assert session.target("clue", "clue-D5")

    def start():
        assert main(["play", "--demo", "--window", *map(str, size)]) == 0

    pygame_session(route, start)


def test_normal_launcher_reports_unavailable_backend(pygame_session):
    def route(session):
        app = session.app
        assert not app.demo
        yield session.key("return")
        yield session.click("case", 0)
        yield session.click("board")
        yield from session.wait_until(lambda: app.pending is None)
        initial = session.state
        assert app.backend == ReasoningStatus.BACKEND_NOT_READY
        assert not session.target("auto")
        yield session.click("hint")
        assert app.speech.line == "Checking the clues…"
        yield from session.wait_until(lambda: app.hint_ready_at is None)
        assert app.hint_cell is None and "unavailable" in app.hint_message
        assert app.speech.line == app.hint_message
        yield session.key("escape")
        yield session.click("card", "B1")
        yield session.click("verdict", Verdict.CRIMINAL)
        yield from session.wait_until(lambda: app.pending is None)
        assert session.state == initial and app.error and "unavailable" in app.message

    def start():
        assert main(["play"]) == 0

    pygame_session(route, start)


@pytest.mark.parametrize("interrupt", ["stop", "restart", "load"])
def test_auto_step_and_interruption_through_launcher(pygame_session, interrupt):
    from griductive.ui.contract import launch_preview

    entered, release, returned = Event(), Event(), Event()

    class SlowAfterFirstMove(ScriptedPublicAgent):
        def choose_next(self, state, **kwargs):
            if state.accepted_steps != 1:
                return super().choose_next(state, **kwargs)
            entered.set()
            assert release.wait(4)
            # Deliberately ignore cancellation, so Controller and UI must discard the result.
            result = super().choose_next(state)
            returned.set()
            return result

    controller = Controller(SlowAfterFirstMove(tutorial_script()))

    def route(session):
        app = session.app
        yield session.click("play")
        yield session.click("case", 0)
        yield session.click("board")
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
            yield session.click("case", 1)
            yield session.click("board")
        else:
            yield session.click(interrupt)
        expected = session.state
        release.set()
        yield from session.wait_until(returned.is_set)
        yield None
        assert not app.auto and app.pending is None
        assert session.state == expected == controller.get_public_state()
        assert expected.accepted_steps == (1 if interrupt == "stop" else 0)
        assert len(controller.get_trace()) == expected.accepted_steps
        assert app.active_clue == ("clue-B1" if interrupt == "stop" else None)

    pygame_session(route, lambda: launch_preview(controller, demo=True))
