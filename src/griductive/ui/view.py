"""Title, case introductions, public cards and the case notebook."""

from typing import TYPE_CHECKING

import pygame

from griductive.domain.contracts import ReasoningStatus
from griductive.domain.models import BoardStatus, CellMetadata, Clue, Verdict
from griductive.ui.cases import CASES, Case, clue_text
from griductive.ui.dialogue import Speech
from griductive.ui.style import (
    AMBER,
    CARD,
    GREEN,
    INK,
    LINE,
    MUTED,
    PANEL,
    PAPER,
    RED,
    SIZE,
    TEXT,
    Canvas,
    cover,
    font,
    guide_cutout,
    villager,
    wrap,
)

if TYPE_CHECKING:
    from griductive.ui.app import Preview

BOARD = pygame.Rect(34, 107, 730, 510)
NOTEBOOK = pygame.Rect(786, 107, 460, 510)
COACH = (67, 53, 45)
HINT = (86, 82, 134)
DIALOGUE = (34, 30, 35)


class PreviewView(Canvas):
    def __init__(self):
        super().__init__()
        self.record_area = pygame.Rect(0, 0, 0, 0)
        self.scroll_limit = 0
        self.card_rects: dict[str, pygame.Rect] = {}

    def draw(self, app: "Preview", mouse: tuple[int, int]) -> None:
        self.mouse = mouse
        self.hits.clear()
        self.canvas.fill(INK)
        match app.screen:
            case "title":
                self._title(app)
            case "help":
                self._help()
            case "cases":
                self._cases(app)
            case "opening" | "closed":
                self._story(app)
            case "board":
                self._board(app)
        if app.dialog:
            self._confirmation(app.dialog)

    def _scene(self, art: str) -> None:
        self.canvas.blit(cover(art, *SIZE), (0, 0))

    def _title(self, app: "Preview") -> None:
        self._scene("village")
        self.lantern(88, 107, 48)
        pygame.draw.line(self.canvas, (119, 103, 81), (143, 130), (283, 130))
        self.text("The Last", (86, 165), 78, PAPER, serif=True)
        self.text("Lantern", (82, 241), 111, PAPER, serif=True)
        self.text("A village deduction game", (94, 372), 22, TEXT)
        self.button((94, 425, 302, 56), "Play", "play", primary=True)
        self.button((94, 493, 302, 49), "How to Play", "help")
        self.pill("Demo mode" if app.demo else "Normal mode", 94, 584)

    def _help(self) -> None:
        self._scene("village")
        self.box((70, 90, 668, 527), INK, LINE)
        self.text("How to Play", (104, 120), 46, PAPER, serif=True)
        steps = (
            (
                "Read the notebook",
                "Each open card gives one true clue. Select a clue to mark "
                "the people it refers to with amber pins.",
            ),
            (
                "Choose a verdict",
                "Select a closed card and choose Innocent or Criminal. "
                "A verdict supported by the clues opens the card and adds its statement.",
            ),
            (
                "Use your guide",
                "Hint suggests a verdict and leaves the card closed. "
                "History records each accepted verdict.",
            ),
        )
        for index, (heading, body) in enumerate(steps):
            y = 205 + index * 97
            self.text(heading, (104, y), 21, AMBER, bold=True)
            self.paragraph(body, pygame.Rect(104, y + 30, 576, 55), 18, TEXT)
        self.button((104, 535, 158, 45), "Back to Title", "title")
        self.button((274, 535, 182, 45), "Play", "play", primary=True)

    def _cases(self, app: "Preview") -> None:
        self.button((62, 36, 138, 39), "Back to Title", "title")
        self.pill("Demo mode" if app.demo else "Normal mode", 1083, 43)
        self.text("Choose a Case", (62, 97), 52, PAPER, serif=True)
        for index, case in enumerate(CASES):
            x = 62 + index * 390
            rect = pygame.Rect(x, 193, 376, 418)
            hovered = rect.collidepoint(self.mouse)
            self.box(rect, PANEL, AMBER if hovered else LINE)
            self.canvas.blit(cover(case.art, 372, 203, 0.88), (x + 2, 195))
            self.pill(f"{case.size} × {case.size}", x + 19, 211, color=PAPER, fill=INK)
            self.text(case.title, (x + 18, 414), 31, PAPER, serif=True)
            self.paragraph(case.description, pygame.Rect(x + 19, 465, 336, 70), 18, MUTED)
            self.hits.append((rect, "case", index))
            label = "View layout preview" if case.layout_only else "Open case"
            self.button((x + 18, 543, 340, 48), label, "case", index, primary=not case.layout_only)
        if app.message:
            self.paragraph(app.message, pygame.Rect(62, 632, 1150, 60), 18, RED)

    def _story(self, app: "Preview") -> None:
        case = app.case
        closed = app.screen == "closed"
        speech = app.speech
        self._scene(case.art)
        self.dim(64)
        self._frame()
        self.button((51, 32, 147, 40), "Back to Cases", "cases")
        mode = "Layout preview" if case.layout_only else "Demo mode" if app.demo else "Normal mode"
        self.box((51, 105, 418, 148), INK, LINE, radius=9)
        self.pill(mode, 73, 123)
        self.text("Case Closed" if closed else case.title, (71, 151), 45, PAPER, serif=True)
        if closed:
            self.text(f"{len(app.state.known)} cards open", (75, 211), 16, MUTED)
        cutout = guide_cutout(case.art, 338)
        self.canvas.blit(cutout, (69 - speech.slide(app.now, 90), 323))
        bubble = pygame.Rect(334, 376, 508, 213)
        self._speech_bubble(case, speech, bubble, app.now, size=20)
        self.hits.append((bubble, "speech", None))
        done = speech.index + 1 == len(speech.lines) and speech.count(app.now) == len(speech.line)
        label = ("View notebook" if closed else "Open notebook") if done else "Continue"
        self.button((356, 535, 165, 38), label, "speech", primary=True)
        if closed:
            self.button((531, 535, 130, 38), "Restart", "restart")
        else:
            self.button((531, 535, 130, 38), "Skip opening", "board")

    def _frame(self) -> None:
        pygame.draw.rect(self.canvas, (107, 98, 88), (16, 15, 1248, 690), 1, border_radius=13)

    def _board(self, app: "Preview") -> None:
        state, case = app.state, app.case
        busy = app.pending is not None
        solved = state.status == BoardStatus.SOLVED
        self._scene(case.art)
        self.dim(126)
        self._frame()
        self.button((34, 34, 142, 40), "Back to Cases", "cases")
        self.box((192, 23, 329, 67), INK, LINE, radius=8)
        self.text(case.title, (207, 25), 34, PAPER, serif=True)
        mode = "Layout preview" if case.layout_only else "Demo mode" if app.demo else "Normal mode"
        self.text(f"{state.board.size} × {state.board.size}  ·  {mode}", (209, 65), 15, MUTED)
        if app.tutorial:
            label = "Skip tutorial" if app.guide_visible else "Tutorial"
            self.button((593, 34, 136, 40), label, "guide")
        if not case.layout_only:
            self.button((741, 34, 76, 40), "Hint", "hint", enabled=not (busy or app.auto or solved))
            self._reasoning_controls(app, busy, solved)
        self.button((1142, 34, 104, 40), "Restart", "restart")
        self._cards(app)
        self._notebook(app)
        self._selected_details(app)
        if app.guide_visible and app.guide_step == 1:
            self._card_coach(self.card_rects["B1"])
        if app.action_card:
            self._card_actions(app)
        if app.speech:
            self._hint_dialogue(app)

    def _reasoning_controls(self, app: "Preview", busy: bool, solved: bool) -> None:
        unavailable = app.backend == ReasoningStatus.BACKEND_NOT_READY
        if solved:
            availability = "Case closed"
        elif app.auto:
            availability = "Auto solving…"
        elif busy:
            availability = "Checking clues…" if app.pending.kind == "check" else "Reasoning…"
        elif unavailable:
            availability = "Backend unavailable"
        elif app.demo:
            availability = "Scripted demo"
        else:
            availability = {
                None: "Backend unchecked",
                ReasoningStatus.NO_FORCED_MOVE: "No forced move",
                ReasoningStatus.INCONSISTENT: "Clues conflict",
                ReasoningStatus.TIMEOUT: "Timed out",
            }.get(app.backend, "Ready")
        self.pill(availability, 830, 77, color=RED if unavailable else MUTED, fill=INK)
        self.button(
            (830, 34, 118, 40),
            "Auto Solve",
            "auto",
            enabled=not (busy or app.auto or solved or unavailable),
        )
        self.button((959, 34, 79, 40), "Stop", "stop", enabled=busy or app.auto)

    def _cards(self, app: "Preview") -> None:
        state = app.state
        self.box(BOARD)
        self.text("Villagers", (51, 117), 25, PAPER, serif=True)
        self.text("Amber pins mark clue references", (356, 120), 15, MUTED)
        progress = f"{len(state.known)} / {len(state.board.cells)} open"
        self.text(progress, (632, 119), 17, TEXT, bold=True)
        revealed = {
            known.cell_id: (known.verdict, clue)
            for known, clue in zip(state.known, state.revealed_clues, strict=True)
        }
        self.card_rects.clear()
        width = (698 - (state.board.size - 1) * 10) / state.board.size
        height = (430 - (state.board.size - 1) * 10) / state.board.size
        for index, cell in enumerate(state.board.cells):
            row, column = divmod(index, state.board.size)
            rect = pygame.Rect(
                round(50 + column * (width + 10)),
                round(168 + row * (height + 10)),
                round(width),
                round(height),
            )
            self.card_rects[cell.id] = rect
            self.hits.append((rect, "card", cell.id))
            self._card(app, cell, rect, *revealed.get(cell.id, (None, None)))

    def _card(
        self,
        app: "Preview",
        cell: CellMetadata,
        rect: pygame.Rect,
        verdict: Verdict | None,
        clue: Clue | None,
    ) -> None:
        x, y = rect.topleft
        selected = cell.id == app.selected
        referenced = cell.id in app.references
        fill = {
            Verdict.INNOCENT: (34, 55, 54),
            Verdict.CRIMINAL: (65, 44, 50),
            None: (34, 44, 57),
        }[verdict]
        if selected or rect.collidepoint(self.mouse):
            fill = tuple(channel + 7 for channel in fill)
        self.box(rect, fill, LINE, radius=7)
        self.text(cell.id, (x + 13, y + 4), 14, PAPER if selected else MUTED, bold=True)

        if rect.height > 120:
            portrait, art_top, text_top, name_size = 69, 35, 35, 23
        elif rect.height > 95:
            portrait, art_top, text_top, name_size = 52, 35, 35, 18
        else:
            portrait, art_top, text_top, name_size = 41, 29, 26, 17
        avatar = (x + 10, y + art_top)
        self.canvas.blit(villager(cell.name, portrait), avatar)
        pygame.draw.rect(self.canvas, LINE, (*avatar, portrait, portrait), 1, border_radius=4)
        compact = rect.height <= 95
        tx, ty = x + portrait + (14 if compact else 18), y + text_top
        name = cell.name.split(maxsplit=1)[0] if compact else cell.name
        self.text(name, (tx, ty), name_size, TEXT, bold=True, max_width=rect.right - tx - 6)
        status_y = ty + name_size + 4
        self._verdict_icon((tx + 4, status_y + 9), verdict)
        color = {Verdict.INNOCENT: GREEN, Verdict.CRIMINAL: RED, None: MUTED}[verdict]
        self.text(
            verdict.value.title() if verdict else "Closed",
            (tx + 13, status_y),
            14,
            color,
            bold=True,
        )

        if clue:
            marker = pygame.Rect(rect.right - 49, y + 4, 26, 23)
            self.box(marker, (52, 63, 78), LINE, radius=5)
            self._speech_icon(marker.x + 6, marker.y + 5, PAPER)
            self.hits.append((marker, "clue-marker", clue.id))
            if rect.height > 120:
                self.text(
                    clue_text(clue, app.state.board),
                    (tx, y + 91),
                    15,
                    PAPER,
                    max_width=rect.right - tx - 9,
                )
        if referenced:
            pygame.draw.rect(self.canvas, AMBER, rect, 2, border_radius=7)
            px, py = rect.right - 13, y + 11
            pygame.draw.circle(self.canvas, AMBER, (px, py), 4)
            pygame.draw.line(self.canvas, AMBER, (px, py + 2), (px, py + 8), 2)
        if selected:
            pygame.draw.lines(
                self.canvas, PAPER, False, [(x + 5, y + 15), (x + 5, y + 5), (x + 14, y + 5)], 2
            )
        if cell.id == app.hint_cell and app.hint_ready_at is None:
            mx = x + (rect.width - 54) // 2 - 4
            pointer = mx + 22
            pygame.draw.polygon(
                self.canvas, HINT, [(pointer - 6, y + 20), (pointer + 6, y + 20), (pointer, y + 29)]
            )
            self.box((mx, y + 4, 44, 19), HINT, None, radius=4)
            self.center("Hint", (pointer, y + 13), 13, PAPER, bold=True)

    def _speech_icon(self, x: int, y: int, color) -> None:
        pygame.draw.rect(self.canvas, color, (x, y, 14, 10), 1, border_radius=3)
        pygame.draw.lines(
            self.canvas, color, False, [(x + 3, y + 9), (x + 3, y + 13), (x + 8, y + 9)]
        )
        for dx in (4, 7, 10):
            pygame.draw.circle(self.canvas, color, (x + dx, y + 5), 1)

    def _card_coach(self, target: pygame.Rect) -> None:
        rect = pygame.Rect(target.centerx - 91, target.y - 28, 182, 25)
        self.box(rect, COACH, None, radius=5)
        pygame.draw.polygon(
            self.canvas,
            COACH,
            [
                (target.centerx - 6, rect.bottom - 1),
                (target.centerx + 6, rect.bottom - 1),
                (target.centerx, target.y + 1),
            ],
        )
        self.center("Click B1 · Ben", rect.center, 15, PAPER, bold=True)

    def _verdict_icon(self, pos: tuple[int, int], verdict: Verdict | None) -> None:
        x, y = pos
        if verdict == Verdict.INNOCENT:
            pygame.draw.lines(
                self.canvas,
                GREEN,
                False,
                [(x - 4, y), (x - 1, y + 3), (x + 4, y - 3)],
                2,
            )
        elif verdict == Verdict.CRIMINAL:
            pygame.draw.polygon(
                self.canvas,
                RED,
                [(x, y - 5), (x + 5, y), (x, y + 5), (x - 5, y)],
                1,
            )
            pygame.draw.line(self.canvas, RED, (x, y - 2), (x, y + 1), 2)
        else:
            pygame.draw.arc(self.canvas, MUTED, (x - 3, y - 6, 6, 8), 0, 3.142, 1)
            pygame.draw.rect(self.canvas, MUTED, (x - 4, y - 2, 9, 6), 1, border_radius=2)

    def _notebook(self, app: "Preview") -> None:
        panel = NOTEBOOK.copy()
        if app.speech:
            panel.height = 319
        self.box(panel)
        self.text("Case notebook", (804, 117), 25, PAPER, serif=True)
        self.button((1042, 118, 83, 34), "Clues", "tab", "clues", primary=app.tab == "clues")
        self.button((1134, 118, 96, 34), "History", "tab", "history", primary=app.tab == "history")
        self.record_area = pygame.Rect(803, 169, 426, panel.bottom - 198)
        self._records(app)
        if self.scroll_limit:
            self.text("Scroll to read more", (804, panel.bottom - 24), 14, MUTED)

    def _records(self, app: "Preview") -> None:
        state = app.state
        names = {cell.id: cell.name for cell in state.board.cells}
        is_clues = app.tab == "clues"
        if is_clues:
            records = [
                (clue, f"{known.cell_id}  {names[known.cell_id]}", "")
                for known, clue in zip(state.known, state.revealed_clues, strict=True)
            ]
        else:
            records = []
            for entry in app.controller.get_trace():
                event = entry.event
                if event.after.session != state.token.session or event.step > state.accepted_steps:
                    continue
                known = event.known
                heading = f"{event.step:02d}  {known.cell_id}  {known.verdict.value.title()}"
                queries = (
                    f" · {len(entry.reasoning.queries)} SAT queries" if entry.reasoning else ""
                )
                records.append((event.clue, heading, queries))

        area = self.record_area
        face = font(18)
        line_height = face.get_linesize() + 3
        offset = 0
        rows = []
        coach_id, coach = self._clue_coach(app)
        for clue, heading, detail in records:
            lines = wrap(clue_text(clue, state.board), face, area.width - 39)
            height = 46 + len(lines) * line_height
            prompt = coach if is_clues and clue.id == coach_id else ""
            prompt_height = 34 if prompt else 0
            rows.append((clue.id, heading, detail, lines, offset, height, prompt))
            if app.focus_record and clue.id == app.active_clue:
                if not (
                    app.scroll <= offset
                    and offset + height + prompt_height <= app.scroll + area.height
                ):
                    app.scroll = offset
            offset += height + prompt_height + 8
        app.focus_record = False
        self.scroll_limit = max(0, offset - 8 - area.height)
        app.scroll = max(0, min(self.scroll_limit, app.scroll))
        if not rows:
            self.text(
                "No clues are open yet." if is_clues else "No verdicts recorded yet.",
                (area.x, area.y + 8),
                17,
                MUTED,
            )

        self.canvas.set_clip(area)
        for clue_id, heading, detail, lines, top, height, prompt in rows:
            y = area.y + top - app.scroll
            if prompt:
                self._notebook_coach(area.x, y, area.width - 10, prompt)
                y += 34
            rect = pygame.Rect(area.x, y, area.width - 10, height)
            if not rect.colliderect(area):
                continue
            focused = is_clues and clue_id == app.active_clue
            self.box(rect, (55, 49, 48) if focused else CARD, PAPER if focused else LINE)
            width = self.text(
                heading, (rect.x + 13, rect.y + 8), 17, AMBER if focused else PAPER, bold=True
            )
            self.text(detail, (rect.x + 13 + width, rect.y + 10), 15, MUTED)
            for index, line in enumerate(lines):
                self.text(line, (rect.x + 13, rect.y + 36 + index * line_height), 18, TEXT)
            if is_clues:
                self.hits.append((rect.clip(area), "clue", clue_id))
        self.canvas.set_clip(None)
        if self.scroll_limit:
            thumb = max(28, area.height**2 // (area.height + self.scroll_limit))
            thumb_y = area.y + (area.height - thumb) * app.scroll // self.scroll_limit
            self.box((area.right - 5, area.y, 5, area.height), INK, None, radius=2)
            self.box((area.right - 5, thumb_y, 5, thumb), MUTED, None, radius=2)

    @staticmethod
    def _clue_coach(app: "Preview") -> tuple[str | None, str]:
        if app.guide_visible:
            if app.guide_step == 0:
                return "clue-A1", "Click A1 · Alice’s clue."
            if app.guide_step == 3:
                return "clue-B1", "Click B1 · Ben’s new clue."
            if app.guide_step == 4 and app.active_clue:
                return app.active_clue, "Read this clue, then click a card it names."
        return None, ""

    def _notebook_coach(self, x: int, y: int, width: int, prompt: str) -> None:
        self.box((x, y, width, 27), COACH, None, radius=5)
        pygame.draw.polygon(
            self.canvas, COACH, [(x + 18, y + 25), (x + 30, y + 25), (x + 24, y + 34)]
        )
        self.text(prompt, (x + 12, y + 3), 16, PAPER, bold=True)

    def _selected_details(self, app: "Preview") -> None:
        self.box((34, 631, 730, 60))
        if app.selected:
            cell = next(cell for cell in app.state.board.cells if cell.id == app.selected)
            self.text(f"{cell.id}  ·  {cell.name}", (51, 636), 19, PAPER, bold=True, max_width=366)
            self.text(cell.occupation, (51, 661), 16, MUTED, max_width=366)
        else:
            self.text("Select a villager", (51, 648), 17, MUTED)
        if app.message and not app.action_card:
            self.paragraph(
                app.message,
                pygame.Rect(432, 640, 313, 45),
                16,
                RED if app.error else MUTED,
                spacing=1,
            )

    def _card_actions(self, app: "Preview") -> None:
        target = self.card_rects[app.action_card]
        width, height = 340, 127
        area = BOARD.inflate(-20, -20)
        rect = pygame.Rect(target.centerx - width // 2, target.bottom + 9, width, height)
        if rect.bottom > area.bottom:
            rect.bottom = target.top - 9
        rect.clamp_ip(area)
        edge = rect.top if rect.top > target.bottom else rect.bottom
        tip = target.bottom if edge == rect.top else target.top
        tail = [(target.centerx - 7, edge), (target.centerx + 7, edge), (target.centerx, tip)]
        pygame.draw.polygon(self.canvas, LINE, tail)
        self.box(rect.move(0, 4), (10, 13, 21), None, radius=8)
        self.box(rect, INK, (112, 117, 129), radius=8)
        self.hits.append((rect, "panel", None))
        cell = next(cell for cell in app.state.board.cells if cell.id == app.action_card)
        self.text(
            f"{cell.id}  ·  {cell.name}",
            (rect.x + 14, rect.y + 9),
            20,
            PAPER,
            bold=True,
            max_width=rect.width - 28,
        )
        coached = app.guide_visible and app.guide_step == 2 and cell.id == "B1"
        if app.pending and app.pending.kind == "verdict":
            message = "Checking the verdict…"
        elif app.error:
            message = app.message
        else:
            message = "Click Criminal." if coached else "Choose a verdict."
        self.paragraph(
            message,
            pygame.Rect(rect.x + 14, rect.y + 37, rect.width - 28, 47),
            16,
            RED if app.error else TEXT,
            spacing=1,
        )
        y = rect.bottom - 44
        self.button(
            (rect.x + 13, y, 104, 34),
            "Innocent",
            "verdict",
            Verdict.INNOCENT,
            enabled=app.pending is None,
        )
        self.button(
            (rect.x + 124, y, 104, 34),
            "Criminal",
            "verdict",
            Verdict.CRIMINAL,
            primary=coached,
            enabled=app.pending is None,
        )
        self.button((rect.x + 235, y, 91, 34), "Cancel", "cancel-verdict")

    def _speech_bubble(
        self,
        case: Case,
        speech: Speech,
        rect: pygame.Rect,
        now: int,
        *,
        size: int,
    ) -> None:
        anchor = rect.y + 50
        pygame.draw.polygon(
            self.canvas,
            DIALOGUE,
            [(rect.x + 4, anchor - 10), (rect.x + 4, anchor + 9), (rect.x - 14, anchor + 7)],
        )
        self.box(rect, DIALOGUE, (119, 99, 83), radius=12)
        pygame.draw.lines(
            self.canvas,
            (119, 99, 83),
            False,
            [(rect.x + 1, anchor - 9), (rect.x - 14, anchor + 7), (rect.x + 1, anchor + 9)],
        )
        heading = self.text(case.guide, (rect.x + 20, rect.y + 11), 27, PAPER, serif=True)
        self.text(case.role, (rect.x + 31 + heading, rect.y + 22), 15, MUTED)
        remaining = speech.count(now)
        face = font(size)
        y = rect.y + 56
        for line in wrap(speech.line, face, rect.width - 40):
            if remaining <= 0:
                break
            self.text(line[:remaining], (rect.x + 20, y), size, TEXT)
            remaining -= len(line) + 1
            y += face.get_linesize() + 3

    def _hint_dialogue(self, app: "Preview") -> None:
        speech = app.speech
        cutout = guide_cutout(app.case.art, 238)
        self.canvas.blit(cutout, (786 - speech.slide(app.now, 26), 454))
        bubble = pygame.Rect(958, 477, 288, 190)
        self._speech_bubble(app.case, speech, bubble, app.now, size=18)
        self.hits.append((bubble, "speech", None))
        complete = speech.count(app.now) == len(speech.line)
        if app.hint_ready_at is not None and complete:
            self.button((978, 618, 103, 34), "Close", "dismiss-hint")
        else:
            self.button((978, 618, 103, 34), "Done" if complete else "Show line", "speech")

    def _confirmation(self, kind: str) -> None:
        self.dim(176)
        self.hits.clear()
        self.box((410, 235, 460, 224), INK, (119, 99, 83), radius=12)
        if kind == "leave":
            title, message = "Leave this case?", "Leaving ends this session."
            yes, no, action = "Leave", "Stay", "leave"
        else:
            title, message = "Start Auto Solve?", "The solver will try one verdict at a time."
            yes, no, action = "Start", "Keep playing", "start-auto"
        self.text(title, (438, 258), 32, PAPER, serif=True)
        self.paragraph(message, pygame.Rect(439, 317, 398, 47), 18, TEXT)
        self.button((439, 389, 156, 41), no, "dismiss-dialog")
        self.button((610, 389, 229, 41), yes, action, primary=True)
