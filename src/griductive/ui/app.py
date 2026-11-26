"""Pygame navigation and Controller work for the local preview."""

from dataclasses import dataclass
from functools import partial
from queue import Empty, SimpleQueue
from threading import Thread
from typing import Literal

import pygame

from griductive.application.controller import Controller, ReasoningWork, StepResult
from griductive.domain.contracts import NextMoveResult, ReasoningStatus
from griductive.domain.models import BoardStatus, PublicState, Verdict
from griductive.game.engine import SubmitResult, SubmitStatus
from griductive.ui.cases import CASES, PUZZLES, Case
from griductive.ui.dialogue import Speech
from griductive.ui.style import SIZE, font
from griductive.ui.view import PreviewView

WorkKind = Literal["check", "hint", "verdict", "auto"]
Response = NextMoveResult | SubmitResult | StepResult
REASONING_MESSAGES = {
    ReasoningStatus.BACKEND_NOT_READY: "Reasoning backend unavailable.",
    ReasoningStatus.NO_FORCED_MOVE: "No verdict follows from the visible clues.",
    ReasoningStatus.INCONSISTENT: "The visible clues conflict.",
    ReasoningStatus.TIMEOUT: "Reasoning timed out.",
    ReasoningStatus.CANCELLED: "Reasoning stopped.",
    ReasoningStatus.STALE: "The board changed. Try again.",
    ReasoningStatus.SOLVED: "Every card is open.",
}
BLOCKED_SUBMISSIONS = {
    SubmitStatus.BACKEND_NOT_READY: REASONING_MESSAGES[ReasoningStatus.BACKEND_NOT_READY],
    SubmitStatus.INCONSISTENT: REASONING_MESSAGES[ReasoningStatus.INCONSISTENT],
    SubmitStatus.TIMEOUT: REASONING_MESSAGES[ReasoningStatus.TIMEOUT],
}


@dataclass(frozen=True)
class Job:
    kind: WorkKind
    work: ReasoningWork


class Preview:
    def __init__(self, controller: Controller, *, demo: bool):
        self.controller = controller
        self.demo = demo
        self.view = PreviewView()
        self.screen = "title"
        self.case: Case = CASES[0]
        self.state: PublicState | None = None
        self.selected: str | None = None
        self.action_card: str | None = None
        self.active_clue: str | None = None
        self.references: tuple[str, ...] = ()
        self.hint_cell: str | None = None
        self.hint_message = ""
        self.hint_ready_at: int | None = None
        self.speech: Speech | None = None
        self.dialog: Literal["leave", "auto"] | None = None
        self.now = 0
        self.message = ""
        self.error = False
        self.tab = "clues"
        self.scroll = 0
        self.focus_record = False
        self.guide_visible = False
        self.guide_step = 0
        self.backend: ReasoningStatus | None = None
        self.pending: Job | None = None
        self.completed: SimpleQueue[tuple[Job, Response | Exception]] = SimpleQueue()
        self.auto = False
        self.next_step_at = 0

    @property
    def tutorial(self) -> bool:
        return self.demo and self.case == CASES[0]

    def _load(self, index: int) -> None:
        case = CASES[index]
        try:
            state = self.controller.load_puzzle(PUZZLES / case.puzzle)
        except (OSError, ValueError) as error:
            self.message = f"Could not open {case.title}. {error}"
            self.error = True
            return
        self.case = case
        self._reset_board(state)
        self.screen = "opening"
        self.speech = Speech(case.opening, self.now)

    def _reset_board(self, state: PublicState) -> None:
        self.state = state
        self.pending = None
        self.auto = False
        self.action_card = self.speech = self.dialog = None
        self.hint_ready_at = None
        self.selected = self.active_clue = self.hint_cell = None
        self.references = ()
        self.tab, self.scroll, self.focus_record = "clues", 0, False
        self.message, self.error = "", False
        self.backend = None
        self.hint_message = ""
        self.guide_visible = self.tutorial
        self.guide_step = 0

    def _open_board(self) -> None:
        self.speech = None
        self.screen = "board"
        if not self.case.layout_only and not self.tutorial and self.backend is None:
            self._begin("check")

    def _focus_clue(self, clue_id: str) -> None:
        self.active_clue = clue_id
        self.references = self.controller.get_clue_cells(clue_id)
        self.tab = "clues"
        self.focus_record = True

    def _select_card(self, cell_id: str) -> None:
        if self.pending and self.pending.kind == "verdict":
            return
        if self.selected != cell_id:
            self.message, self.error = "", False
        self.selected = cell_id
        for known, clue in zip(self.state.known, self.state.revealed_clues, strict=True):
            if known.cell_id == cell_id:
                self._select_clue(clue.id)
                return
        if self.case.layout_only or self.auto:
            return
        self._close_action()
        self.action_card = cell_id
        if self.tutorial and self.guide_step == 1 and cell_id == "B1":
            self.guide_step = 2

    def _select_clue(self, clue_id: str) -> None:
        if self.pending and self.pending.kind == "verdict":
            return
        self._close_action()
        for known, clue in zip(self.state.known, self.state.revealed_clues, strict=True):
            if clue.id == clue_id:
                if self.selected != known.cell_id:
                    self.message, self.error = "", False
                self.selected = known.cell_id
                self._focus_clue(clue_id)
                if self.tutorial and self.guide_step == 0 and known.cell_id == "A1":
                    self.guide_step = 1
                if self.tutorial and self.guide_step == 3 and known.cell_id == "B1":
                    self.guide_step = 4
                    self.guide_visible = False
                return

    def _close_action(self) -> None:
        self.action_card = None
        if self.guide_step == 2:
            self.guide_step = 1

    def _dismiss_action(self) -> None:
        if self.pending and self.pending.kind == "verdict":
            self._stop()
        self._close_action()
        if self.error:
            self.message, self.error = "", False

    def _begin(self, kind: WorkKind, verdict: Verdict | None = None) -> None:
        if self.pending or self.case.layout_only or self.state.status == BoardStatus.SOLVED:
            return
        job = Job(kind, self.controller.prepare_reasoning())
        self.pending = job
        kwargs = {"work": job.work, "timeout_seconds": 5.0}
        if kind == "auto":
            call = partial(self.controller.solve_one_step, **kwargs)
        elif kind == "verdict":
            call = partial(self.controller.submit_verdict, self.selected, verdict, **kwargs)
        else:
            call = partial(self.controller.request_hint, **kwargs)

        def run() -> None:
            try:
                response = call()
            except Exception as error:
                response = error
            self.completed.put((job, response))

        Thread(target=run, daemon=True).start()

    def _cancel(self) -> None:
        self.controller.cancel_pending_work()
        self.pending = None
        self.auto = False

    def _stop(self) -> None:
        hint_waiting = self.hint_ready_at is not None
        self._cancel()
        current = self.controller.get_public_state()
        if current.token != self.state.token:
            previously_known = {item.cell_id for item in self.state.known}
            for known, clue in zip(current.known, current.revealed_clues, strict=True):
                if known.cell_id not in previously_known:
                    self._show_reveal(current, known.cell_id, clue.id)
                    break
        if self.screen == "board":
            self.message, self.error = "Reasoning stopped.", False
            if hint_waiting:
                self.hint_message = "Hint stopped."
                self.hint_ready_at = self.now

    def _show_reveal(self, state: PublicState, cell_id: str, clue_id: str) -> None:
        self.state = state
        self._close_action()
        self.selected = cell_id
        self._focus_clue(clue_id)
        self.backend = ReasoningStatus.READY
        self.hint_cell = None
        self.hint_message = ""
        self.hint_ready_at = None
        self.speech = None
        if self.tutorial:
            self.guide_step = 3 if state.accepted_steps == 1 else 4
        if state.status == BoardStatus.SOLVED:
            self.auto = False
            self.screen = "closed"
            self.speech = Speech((self.case.thanks,), self.now)

    def _show_submission(self, result: SubmitResult) -> None:
        self.message = BLOCKED_SUBMISSIONS.get(result.status, result.message)
        self.error = result.status != SubmitStatus.ACCEPTED
        if self.error:
            self.auto = False
            if result.status == SubmitStatus.BACKEND_NOT_READY:
                self.backend = ReasoningStatus.BACKEND_NOT_READY
            return
        self._show_reveal(result.state, result.event.known.cell_id, result.event.clue.id)
        self.message = f"{result.event.known.cell_id} opened. New clue in the notebook."

    def _show_reasoning(self, result: NextMoveResult, kind: WorkKind) -> None:
        self.backend = result.status
        if kind == "hint":
            self.hint_cell = None
            if result.status == ReasoningStatus.READY:
                self.hint_cell = result.move.cell_id
                self.hint_message = (
                    f"Try {result.move.cell_id} as {result.move.verdict.value.title()}."
                )
            else:
                self.hint_message = REASONING_MESSAGES[result.status]
        if kind == "auto" and result.status != ReasoningStatus.READY:
            self.message, self.error = REASONING_MESSAGES[result.status], True
            self.auto = False

    def tick(self, now: int) -> None:
        self.now = now
        if self.dialog == "leave":
            return
        while True:
            try:
                job, response = self.completed.get_nowait()
            except Empty:
                break
            if job is not self.pending:
                continue
            self.pending = None
            current = self.controller.get_public_state()
            if current.token.session != job.work.state.token.session:
                continue
            if isinstance(response, Exception):
                if current.token == job.work.state.token:
                    self.message = "Reasoning failed. Try again."
                    self.error = True
                    self.auto = False
                    if job.kind == "hint":
                        self.hint_message = self.message
                continue
            submission = response.submission if isinstance(response, StepResult) else response
            if isinstance(submission, SubmitResult):
                expected = submission.event.after if submission.event else job.work.state.token
                if expected == submission.state.token == current.token:
                    self._show_submission(submission)
            else:
                reasoning = response.reasoning if isinstance(response, StepResult) else response
                if reasoning.token == job.work.state.token == current.token:
                    self._show_reasoning(reasoning, job.kind)
            self.next_step_at = now + 480
        if self.hint_ready_at is not None and self.hint_message and now >= self.hint_ready_at:
            self.speech.replace(self.hint_message, now)
            self.hint_ready_at = None
        if self.auto and self.pending is None and self.dialog is None and now >= self.next_step_at:
            self._begin("auto")

    def _choose_verdict(self, verdict: Verdict) -> None:
        if self.action_card and not self.auto and self.pending is None:
            self.error, self.message = False, ""
            self._begin("verdict", verdict)

    def _show_hint(self) -> None:
        if (
            self.pending
            or self.auto
            or self.case.layout_only
            or self.state.status == BoardStatus.SOLVED
        ):
            return
        self._close_action()
        self.hint_cell, self.hint_message = None, ""
        self.hint_ready_at = self.now + 480
        self.speech = Speech(("Checking the clues…",), self.now)
        self._begin("hint")

    def _dismiss_hint(self) -> None:
        if self.pending and self.pending.kind == "hint":
            self._cancel()
        self.speech, self.hint_ready_at = None, None

    def _advance_speech(self) -> None:
        if self.speech and self.speech.advance(self.now):
            if self.screen != "board":
                self._open_board()
            elif self.hint_ready_at is None:
                self._dismiss_hint()

    def _back_to_cases(self) -> None:
        playable = self.screen in ("board", "closed") and not self.case.layout_only
        if playable and (self.state.accepted_steps or self.pending or self.auto):
            self.dialog = "leave"
        else:
            self._leave()

    def _leave(self) -> None:
        self._cancel()
        self.action_card = self.dialog = self.speech = None
        self.hint_ready_at = None
        self.message = ""
        self.screen = "cases"

    def act(self, action: str, value=None) -> None:
        match action:
            case "play":
                self.message = ""
                self.screen = "cases"
            case "help":
                self.screen = "help"
            case "title":
                self.screen = "title"
            case "case":
                self._load(value)
            case "board":
                self._open_board()
            case "cases":
                self._back_to_cases()
            case "leave":
                self._leave()
            case "dismiss-dialog":
                self.dialog = None
            case "restart":
                self._reset_board(self.controller.restart())
                self._open_board()
            case "card":
                self._select_card(value)
            case "clue" | "clue-marker":
                self._select_clue(value)
            case "tab":
                if not (self.pending and self.pending.kind == "verdict"):
                    self._close_action()
                self.tab, self.scroll, self.focus_record = value, 0, False
            case "guide":
                self.guide_visible = not self.guide_visible
                if self.guide_visible:
                    self.tab = "clues"
                    self.focus_record = True
            case "verdict":
                self._choose_verdict(value)
            case "cancel-verdict":
                self._dismiss_action()
            case "hint":
                self._show_hint()
            case "dismiss-hint":
                self._dismiss_hint()
            case "speech":
                self._advance_speech()
            case "auto":
                if not self.pending and self.backend != ReasoningStatus.BACKEND_NOT_READY:
                    self.dialog = "auto"
            case "start-auto":
                self.dialog = None
                self._close_action()
                self._dismiss_hint()
                self.auto = True
                self._begin("auto")
            case "stop":
                self._stop()

    def handle(self, event: pygame.event.Event, viewport: pygame.Rect) -> None:
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            pos = self._canvas_pos(event.pos, viewport)
            for rect, action, value in reversed(self.view.hits):
                if rect.collidepoint(pos):
                    self.act(action, value)
                    # The next draw builds hit targets for the current screen and state.
                    self.view.hits.clear()
                    break
        elif event.type == pygame.MOUSEWHEEL and self.screen == "board" and self.dialog is None:
            pos = self._canvas_pos(pygame.mouse.get_pos(), viewport)
            if self.view.record_area.collidepoint(pos):
                self.scroll -= event.y * 54
        elif event.type == pygame.KEYDOWN:
            previous = self.screen, self.dialog, self.action_card, self.speech is not None
            self._key(event.key)
            if previous != (self.screen, self.dialog, self.action_card, self.speech is not None):
                self.view.hits.clear()

    def _key(self, key: int) -> None:
        if self.dialog:
            if key == pygame.K_ESCAPE:
                self.act("dismiss-dialog")
            return
        if key == pygame.K_ESCAPE and self.screen == "board" and self.action_card:
            self.act("cancel-verdict")
        elif key == pygame.K_ESCAPE and self.screen == "board" and self.speech:
            self._dismiss_hint()
        elif key == pygame.K_ESCAPE and self.screen != "title":
            self.act("title" if self.screen in ("cases", "help") else "cases")
        elif self.screen == "title" and key == pygame.K_RETURN:
            self.act("play")
        elif key in (pygame.K_RETURN, pygame.K_SPACE) and self.speech:
            self.act("speech")
        elif self.screen == "board":
            if key == pygame.K_PAGEUP:
                self.scroll -= self.view.record_area.height - 26
            elif key == pygame.K_PAGEDOWN:
                self.scroll += self.view.record_area.height - 26
            elif key == pygame.K_h:
                self.act("hint")
            elif key in (pygame.K_c, pygame.K_i):
                self.act("verdict", Verdict.CRIMINAL if key == pygame.K_c else Verdict.INNOCENT)

    @staticmethod
    def _canvas_pos(position: tuple[int, int], viewport: pygame.Rect) -> tuple[int, int]:
        x, y = position
        return (
            (x - viewport.x) * SIZE[0] // viewport.width,
            (y - viewport.y) * SIZE[1] // viewport.height,
        )


def run_preview(
    controller: Controller, *, demo: bool = False, window_size: tuple[int, int] = SIZE
) -> None:
    """Run the resizable Pygame preview until the window closes."""
    pygame.display.init()
    pygame.font.init()
    app = None
    try:
        pygame.display.set_mode(window_size, pygame.RESIZABLE)
        pygame.display.set_caption("The Last Lantern")
        app = Preview(controller, demo=demo)
        clock = pygame.time.Clock()
        while True:
            screen = pygame.display.get_surface()
            viewport = app.view.canvas.get_rect().fit(screen.get_rect())
            app.tick(pygame.time.get_ticks())
            if viewport.width and viewport.height:
                mouse = app._canvas_pos(pygame.mouse.get_pos(), viewport)
                app.view.draw(app, mouse)
                screen.fill((9, 13, 18))
                canvas = app.view.canvas
                if viewport.size != SIZE:
                    canvas = pygame.transform.smoothscale(canvas, viewport.size)
                screen.blit(canvas, viewport)
                pygame.display.flip()
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    return
                if viewport.width and viewport.height:
                    app.handle(event, viewport)
            clock.tick(60)
    finally:
        if app is not None:
            app._cancel()
        font.cache_clear()
        pygame.quit()
