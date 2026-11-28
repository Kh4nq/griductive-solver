"""Pygame navigation and Controller work for the local preview."""

import os
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from queue import Empty, SimpleQueue
from threading import Thread
from typing import Literal

import pygame

from griductive.application.controller import (
    Controller,
    HintEvidence,
    ReasoningWork,
    StepResult,
    TraceEntry,
)
from griductive.domain.contracts import NextMoveResult, ReasoningStatus
from griductive.domain.models import BoardStatus, PublicState, Verdict
from griductive.game.engine import SubmitResult, SubmitStatus
from griductive.ui.cases import AREAS, CASES, PUZZLES, Case
from griductive.ui.dialogue import SLIDE_MS, Speech
from griductive.ui.progress import read_completed, write_completed
from griductive.ui.stats import AutoSolveStats
from griductive.ui.tabletop.view import SIZE, TabletopView

FLIP_MS = 320  # a card turning over; the view reports its longer motion through animating()
PROGRESS = PUZZLES.parent / ".local/griductive-progress.json"
LEGACY_PROGRESS = PUZZLES.parent / ".local/last-lantern-progress.json"


WorkKind = Literal["check", "hint", "verdict", "auto"]
Response = NextMoveResult | SubmitResult | StepResult | HintEvidence
REASONING_MESSAGES = {
    ReasoningStatus.BACKEND_NOT_READY: "Reasoning backend unavailable.",
    ReasoningStatus.NO_FORCED_MOVE: "No verdict follows from the visible clues.",
    ReasoningStatus.INCONSISTENT: "The visible clues conflict.",
    ReasoningStatus.TIMEOUT: "Reasoning timed out.",
    ReasoningStatus.RECURSION_LIMIT: "Reasoning reached the solver depth limit.",
    ReasoningStatus.CANCELLED: "Reasoning stopped.",
    ReasoningStatus.STALE: "The board changed. Try again.",
    ReasoningStatus.SOLVED: "Every card is open.",
}
ACTIVE_FPS, IDLE_FPS = 60, 30
AUTO_STEP_DELAY_MS = 480
BLOCKED_SUBMISSIONS = {
    SubmitStatus.BACKEND_NOT_READY: REASONING_MESSAGES[ReasoningStatus.BACKEND_NOT_READY],
    SubmitStatus.INCONSISTENT: REASONING_MESSAGES[ReasoningStatus.INCONSISTENT],
    SubmitStatus.TIMEOUT: REASONING_MESSAGES[ReasoningStatus.TIMEOUT],
    SubmitStatus.RECURSION_LIMIT: REASONING_MESSAGES[ReasoningStatus.RECURSION_LIMIT],
}


@dataclass(frozen=True)
class Job:
    kind: WorkKind
    work: ReasoningWork


class Preview:
    def __init__(self, controller: Controller, *, demo: bool):
        self.controller = controller
        self.demo = demo
        self.view = TabletopView()
        self.screen = "title"
        self.case: Case = CASES[0]
        self.area: Case = AREAS[0]
        custom = os.environ.get("GRIDUCTIVE_PROGRESS")
        self.progress_path = Path(custom) if custom else PROGRESS
        self.completed_cases = read_completed(self.progress_path)
        if not custom:
            # cases solved before the game was renamed still count
            self.completed_cases |= read_completed(LEGACY_PROGRESS)
        self.state: PublicState | None = None
        self.trace: tuple[TraceEntry, ...] = ()
        self.selected: str | None = None
        self.marks: dict[str, str] = {}
        self.mark_palette = False
        self.action_card: str | None = None
        self.active_clue: str | None = None
        self.references: tuple[str, ...] = ()
        self.hint_cell: str | None = None
        self.hint_evidence: HintEvidence | None = None
        self.hint_stage = 0
        self.hint_message = ""
        self.hint_ready_at: int | None = None
        self.speech: Speech | None = None
        self.dialog: Literal["leave", "auto"] | None = None
        self.now = 0
        self.flip: tuple[str, int] | None = None
        self.message = ""
        self.error = False
        self.tab = "details"
        self.scroll = 0
        self.focus_record = False
        self.guide_visible = False
        self.guide_step = 0
        self.backend: ReasoningStatus | None = None
        self.pending: Job | None = None
        self.completed: SimpleQueue[tuple[Job, Response | Exception]] = SimpleQueue()
        self.auto = False
        self.next_step_at = 0
        self.knowledge = None
        self.auto_stats = None
        self.stopped_auto: Job | None = None
        # Area chip selected on the title screen; the Deal button follows it.
        self.title_area = 0 if demo else 1
        self.hint_select_at: int | None = None
        # Why the last verdict was refused, and which verdict it was, for the result slip.
        self.rejection: SubmitStatus | None = None
        self.submitted: Verdict | None = None

    @property
    def tutorial(self) -> bool:
        return self.demo and self.case == CASES[0]

    @property
    def layout_only(self) -> bool:
        return self.case.is_layout_preview(self.demo)

    @property
    def animating(self) -> bool:
        """Whether the next frames change without input, so the loop needs full speed."""
        speech = self.speech
        return bool(
            self.view.animating(self.now)
            or self.pending
            or self.auto
            or self.hint_ready_at is not None
            or (self.flip and self.now - self.flip[1] < FLIP_MS)
            or (
                speech
                and (
                    speech.count(self.now) < len(speech.line)
                    or self.now - speech.entered_at < SLIDE_MS
                )
            )
        )

    def _load(self, index: int) -> None:
        case = CASES[index]
        try:
            filename = case.demo_puzzle if self.demo and case.demo_puzzle else case.puzzle
            state = self.controller.load_puzzle(PUZZLES / filename)
        except (OSError, ValueError) as error:
            self.message = f"Could not open {case.title}. {error}"
            self.error = True
            return
        self.case = case
        self.area = next(area for area in AREAS if area.art == case.art)
        self._reset_board(state)
        self.screen = "opening"
        self.speech = Speech(case.opening, self.now)

    def _reset_board(self, state: PublicState) -> None:
        self.state = state
        self.knowledge = self.controller.knowledge_counts(state) if not self.demo else None
        self.auto_stats = self.stopped_auto = None
        self.trace = self.controller.get_trace()
        self.flip = None
        self.pending = None
        self.auto = False
        self.action_card = self.speech = self.dialog = None
        self.hint_ready_at = None
        self.hint_evidence, self.hint_stage = None, 0
        self.selected = self.active_clue = self.hint_cell = None
        self.marks.clear()
        self.mark_palette = False
        self.references = ()
        self.tab, self.scroll, self.focus_record = "details", 0, False
        self.message, self.error = "", False
        self.backend = None
        self.hint_message = ""
        self.guide_visible = self.tutorial
        self.guide_step = 0

    def _open_board(self) -> None:
        self.speech = None
        self.screen = "board"
        if not self.layout_only and not self.tutorial and self.backend is None:
            self._begin("check")

    def _focus_clue(self, clue_id: str) -> None:
        self.active_clue = clue_id
        self.references = self.controller.get_clue_cells(clue_id)
        self.tab, self.scroll, self.focus_record = "details", 0, True

    def _select_card(self, cell_id: str) -> None:
        if self.pending and self.pending.kind == "verdict":
            return
        if self.selected != cell_id:
            self.mark_palette = False
        # selecting a card, even the same one again, puts a refusal slip away
        self.message, self.error = "", False
        self.selected = cell_id
        for known, clue in zip(self.state.known, self.state.revealed_clues, strict=True):
            if known.cell_id == cell_id:
                self._select_clue(clue.id)
                return
        if self.layout_only or self.auto:
            return
        self._close_action()
        self.mark_palette = False
        self.action_card = cell_id
        if self.tutorial and self.guide_step == 1 and cell_id == "B1":
            self.guide_step = 2

    def _select_clue(self, clue_id: str) -> None:
        if self.pending and self.pending.kind == "verdict":
            return
        self._close_action()
        self.mark_palette = False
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
        if self.pending or self.layout_only or self.state.status == BoardStatus.SOLVED:
            return
        job = Job(kind, self.controller.prepare_reasoning())
        self.pending = job
        kwargs = {"work": job.work, "timeout_seconds": 5.0}
        if kind == "auto":
            call = partial(self.controller.solve_one_step, **kwargs)
        elif kind == "verdict":
            call = partial(self.controller.submit_verdict, self.selected, verdict, **kwargs)
        elif kind == "hint":
            call = partial(self.controller.request_hint_evidence, **kwargs)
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
        if self.auto:
            self.auto_stats.status = "Stopped"
            self.stopped_auto = self.pending
        self._cancel()
        self._dismiss_hint()
        current = self.controller.get_public_state()
        if current.token != self.state.token:
            previously_known = {item.cell_id for item in self.state.known}
            for known, clue in zip(current.known, current.revealed_clues, strict=True):
                if known.cell_id not in previously_known:
                    self._show_reveal(
                        current, known.cell_id, clue.id, keep_tab=self.stopped_auto is not None
                    )
                    break
        if self.screen == "board":
            self.message, self.error = "Reasoning stopped.", False

    def _show_reveal(
        self, state: PublicState, cell_id: str, clue_id: str, *, keep_tab: bool = False
    ) -> None:
        self.state = state
        self.knowledge = self.controller.knowledge_counts(state) if not self.demo else None
        # Read the trace once per reveal; the History tab draws from this copy.
        self.trace = self.controller.get_trace()
        self.flip = (cell_id, self.now)
        self._close_action()
        self.selected = cell_id
        tab, scroll = self.tab, self.scroll
        self._focus_clue(clue_id)
        if keep_tab:
            self.tab, self.scroll, self.focus_record = tab, scroll, False
        self.backend = ReasoningStatus.READY
        self._dismiss_hint()
        if self.tutorial:
            self.guide_step = 3 if state.accepted_steps == 1 else 4
        if state.status == BoardStatus.SOLVED:
            # The case is closed: nothing stays selected or highlighted.
            self.selected = self.active_clue = None
            self.references = ()
            self.auto = False
            self.screen = "closed"
            self.speech = Speech((self.case.thanks,), self.now)
            if not self.demo and not self.layout_only:
                self.completed_cases.add(state.board.puzzle_id)
                try:
                    write_completed(self.progress_path, self.completed_cases)
                except OSError:
                    self.speech.lines += ("Case completion could not be saved on this device.",)

    def _show_submission(self, result: SubmitResult, *, keep_tab: bool = False) -> None:
        self.message = BLOCKED_SUBMISSIONS.get(result.status, result.message)
        self.error = result.status != SubmitStatus.ACCEPTED
        self.rejection = result.status if self.error else None
        if self.error:
            self.auto = False
            if result.status == SubmitStatus.BACKEND_NOT_READY:
                self.backend = ReasoningStatus.BACKEND_NOT_READY
            return
        self._show_reveal(
            result.state, result.event.known.cell_id, result.event.clue.id, keep_tab=keep_tab
        )
        self.message = f"{result.event.known.cell_id} opened. Read the clue on the card."

    def _show_reasoning(self, result: NextMoveResult, kind: WorkKind) -> None:
        self.backend = result.status
        if kind == "auto" and result.status != ReasoningStatus.READY:
            self.message, self.error = REASONING_MESSAGES[result.status], True
            self.auto = False

    def _show_evidence(self, result: HintEvidence) -> None:
        self.backend = result.status
        if result.status != ReasoningStatus.READY:
            self.hint_message = REASONING_MESSAGES[result.status]
            return
        self.hint_evidence = result
        owners = self._evidence_owners(result)
        if result.full_public_evidence:
            self.hint_message = "Use the full set of open statements and verdicts."
        elif len(owners) == 1:
            extra = " and the highlighted verdicts" if result.known else ""
            self.hint_message = f"Look at {owners[0]}'s statement{extra}."
        elif owners:
            self.hint_message = "Read the highlighted evidence together."
        else:
            self.hint_message = "Look at the highlighted open verdicts."

    def _evidence_owners(self, evidence: HintEvidence) -> list[str]:
        names = {cell.id: cell.name for cell in self.state.board.cells}
        return [
            names[known.cell_id]
            for known, clue in zip(self.state.known, self.state.revealed_clues, strict=True)
            if clue.id in evidence.clue_ids
        ]

    def _show_next_step(self) -> None:
        if self.hint_stage != 1 or not self.hint_evidence:
            return
        evidence = self.hint_evidence
        if (
            evidence.token != self.state.token
            or evidence.token != self.controller.get_public_state().token
        ):
            self._dismiss_hint()
            return
        move = evidence.move
        name = next(cell.name for cell in self.state.board.cells if cell.id == move.cell_id)
        self.hint_cell = move.cell_id
        self.hint_stage = 2
        owners = self._evidence_owners(evidence)
        subject = (
            f"{owners[0]}'s statement"
            if len(owners) == 1 and not evidence.known
            else "The highlighted evidence"
        )
        self.hint_message = f"{subject} proves {name} is {move.verdict.value.lower()}."
        self.speech.replace(self.hint_message, self.now)
        # the hinted card wiggles, then is selected
        self.hint_select_at = self.now + 700

    def tick(self, now: int) -> None:
        self.now = now
        if self.dialog == "leave":
            return
        while True:
            try:
                job, response = self.completed.get_nowait()
            except Empty:
                break
            if job is self.stopped_auto:
                self.stopped_auto = None
                current = self.controller.get_public_state()
                if current.token.session == job.work.state.token.session:
                    self.auto_stats.record(response)
                    self.auto_stats.status = "Stopped"
                    if isinstance(response, StepResult) and (
                        response.submission and response.submission.event
                    ):
                        self.trace = self.controller.get_trace()
                continue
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
                    if job.kind == "auto":
                        self.auto_stats.record(response)
                    if job.kind == "hint":
                        self.hint_message = self.message
                continue
            submission = response.submission if isinstance(response, StepResult) else response
            if isinstance(submission, SubmitResult):
                expected = submission.event.after if submission.event else job.work.state.token
                if expected == submission.state.token == current.token:
                    if job.kind == "auto":
                        self.auto_stats.record(response)
                    self._show_submission(submission, keep_tab=job.kind == "auto")
            elif isinstance(response, HintEvidence):
                if response.token == job.work.state.token == current.token:
                    self._show_evidence(response)
            else:
                reasoning = response.reasoning if isinstance(response, StepResult) else response
                if reasoning.token == job.work.state.token == current.token:
                    if job.kind == "auto":
                        self.auto_stats.record(response)
                    self._show_reasoning(reasoning, job.kind)
            self.next_step_at = now + AUTO_STEP_DELAY_MS
        if self.hint_ready_at is not None and self.hint_message and now >= self.hint_ready_at:
            self.speech.replace(self.hint_message, now)
            self.hint_ready_at = None
            if self.hint_evidence:
                self.hint_stage = 1
                self.tab, self.scroll = "evidence", 0
        if self.hint_select_at is not None and now >= self.hint_select_at:
            self.hint_select_at = None
            if self.hint_stage == 2 and self.hint_cell and self.screen == "board":
                self._select_card(self.hint_cell)
                self.tab, self.scroll = "details", 0  # the hinted dog is on the Card tab
        if self.auto and self.pending is None and self.dialog is None and now >= self.next_step_at:
            self._begin("auto")

    def _choose_verdict(self, verdict: Verdict) -> None:
        if self.action_card and not self.auto and self.pending is None:
            self.error, self.message = False, ""
            self.rejection, self.submitted = None, verdict
            self._begin("verdict", verdict)

    def _show_hint(self) -> None:
        if (
            self.speech
            or self.pending
            or self.auto
            or self.layout_only
            or self.state.status == BoardStatus.SOLVED
        ):
            return
        self._close_action()
        self.mark_palette = False
        self.error, self.message = False, ""  # an earlier refusal makes way for the hint
        self.hint_cell, self.hint_message = None, ""
        self.hint_ready_at = self.now + 480
        self.speech = Speech(("Checking the clues…",), self.now)
        self._begin("hint")

    def _dismiss_hint(self) -> None:
        if self.pending and self.pending.kind == "hint":
            self._cancel()
        self.speech, self.hint_ready_at = None, None
        self.hint_select_at = None
        self.hint_evidence, self.hint_stage, self.hint_cell = None, 0, None
        self.hint_message = ""
        if self.tab == "evidence":
            self.tab, self.scroll = "details", 0

    def _advance_speech(self) -> None:
        if self.speech and self.speech.advance(self.now):
            if self.screen != "board":
                self._open_board()

    def _back_to_cases(self) -> None:
        playable = self.screen in ("board", "closed") and not self.layout_only
        if playable and (self.state.accepted_steps or self.pending or self.auto):
            self.dialog = "leave"
        else:
            self._leave()

    def _leave(self) -> None:
        self._cancel()
        self.trace = ()
        self.knowledge = self.auto_stats = self.stopped_auto = None
        self.flip = None
        self._dismiss_hint()
        self.action_card = self.dialog = self.speech = None
        self.hint_ready_at = None
        self.marks.clear()
        self.mark_palette = False
        self.message = ""
        self.screen = "cases"

    def act(self, action: str, value=None) -> None:
        match action:
            case "play":
                self.message = ""
                self.screen = "areas"
            case "pick-area":
                self.title_area = value
            case "help":
                self.screen = "help"
            case "title":
                self.screen = "title"
            case "case":
                self._load(value)
            case "area":
                self.area = AREAS[value]
                self.message = ""
                self.screen = "cases"
            case "areas":
                self.screen = "areas"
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
            case "next-hint":
                self._show_next_step()
            case "dismiss-hint":
                self._dismiss_hint()
            case "speech":
                self._advance_speech()
            case "auto":
                if (
                    not self.pending or self.pending.kind == "hint"
                ) and self.backend != ReasoningStatus.BACKEND_NOT_READY:
                    self.dialog = "auto"
            case "start-auto":
                self.dialog = None
                self._close_action()
                self._dismiss_hint()
                self.mark_palette = False
                self.stopped_auto = None
                self.auto_stats = AutoSolveStats(
                    self.controller.solver_name,
                    len(self.state.board.cells) - len(self.state.known),
                )
                self.tab, self.scroll, self.focus_record = "stats", 0, False
                self.auto = True
                self._begin("auto")
            case "stop":
                self._stop()
            case "mark":
                # the verdict pair stays beside the palette
                self.mark_palette = not self.mark_palette
            case "mark-color":
                self.marks[self.selected] = value
                self.mark_palette = False
            case "clear-mark":
                self.marks.pop(self.selected, None)
                self.mark_palette = False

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
        if key == pygame.K_ESCAPE and self.screen == "board" and self.mark_palette:
            self.mark_palette = False
        elif key == pygame.K_ESCAPE and self.screen == "board" and self.action_card:
            self.act("cancel-verdict")
        elif key == pygame.K_ESCAPE and self.screen == "board" and self.speech:
            self._dismiss_hint()
        elif key == pygame.K_ESCAPE and self.screen != "title":
            escape = {"areas": "title", "help": "title", "cases": "areas"}
            self.act(escape.get(self.screen, "cases"))
        elif self.screen == "title" and key == pygame.K_RETURN:
            self.act("area", self.title_area)  # Deal the area chosen on the title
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
        pygame.display.set_caption("Who Took the Sausages?")
        app = Preview(controller, demo=demo)
        clock = pygame.time.Clock()

        def render() -> pygame.Rect:
            screen = pygame.display.get_surface()
            viewport = app.view.canvas.get_rect().fit(screen.get_rect())
            now = pygame.time.get_ticks()
            app.tick(now)
            if viewport.width and viewport.height:
                app.view.follow(viewport.width, now)  # draw at the window's resolution
                mouse = app._canvas_pos(pygame.mouse.get_pos(), viewport)
                app.view.draw(app, mouse)
                if viewport != screen.get_rect():
                    screen.fill((9, 13, 18))
                canvas = app.view.canvas.surface
                width, height = canvas.get_size()
                # stretch only while resizing or outside 1×–2×; a rounding pixel is not worth it
                if abs(width - viewport.width) > 1 or abs(height - viewport.height) > 1:
                    canvas = pygame.transform.smoothscale(canvas, viewport.size)
                screen.blit(canvas, viewport)
                pygame.display.flip()
            return viewport

        viewport = render()
        while True:
            # Handle input before drawing so a click shows in the next flip, one frame
            # sooner. Hit targets and the viewport come from the frame on screen.
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    return
                if viewport.width and viewport.height:
                    app.handle(event, viewport)
            viewport = render()
            clock.tick(ACTIVE_FPS if app.animating else IDLE_FPS)
    finally:
        if app is not None:
            app._cancel()
        pygame.quit()
