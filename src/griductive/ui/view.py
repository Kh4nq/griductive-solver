"""Title, case introductions, public cards and the case notebook."""

from functools import lru_cache
from typing import TYPE_CHECKING

import pygame

from griductive.domain.contracts import ReasoningStatus
from griductive.domain.models import BoardStatus, CellMetadata, Clue, Verdict
from griductive.ui.cases import AREAS, CASES, Case, clue_text
from griductive.ui.dialogue import Speech
from griductive.ui.interaction import MARK_COLORS, REVIEWED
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
    REGION_BLUE,
    SIZE,
    TEXT,
    Canvas,
    backdrop,
    card_shade,
    cover,
    font,
    guide_cutout,
    villager,
    wrap,
)

if TYPE_CHECKING:
    from griductive.ui.app import Preview

BOARD = pygame.Rect(34, 107, 870, 510)
NOTEBOOK = pygame.Rect(922, 107, 324, 510)
COACH = (67, 53, 45)
HINT = (139, 107, 212)
FLIP_MS = 320
EVIDENCE = (133, 210, 204)
REVIEW_COLOR = (145, 219, 204)
DIALOGUE = (34, 30, 35)


class PreviewView(Canvas):
    def __init__(self):
        super().__init__()
        self.record_area = pygame.Rect(0, 0, 0, 0)
        self.scroll_limit = 0
        self.card_rects: dict[str, pygame.Rect] = {}
        self.wrap_record = lru_cache(maxsize=192)(wrap)

    def draw(self, app: "Preview", mouse: tuple[int, int]) -> None:
        self.mouse = mouse
        self.hits.clear()
        # Every screen starts with a full-size scene, so no clear is needed.
        match app.screen:
            case "title":
                self._title(app)
            case "help":
                self._help()
            case "areas":
                self._areas(app)
            case "cases":
                self._cases(app)
            case "opening" | "closed":
                self._story(app)
            case "board":
                self._board(app)
        if app.dialog:
            self._confirmation(app.dialog)

    def _scene(self, art: str, shade: int = 0) -> None:
        """Draw a full-size scene, darkened by a cached shade when one is given."""
        self.canvas.blit(backdrop(art, shade) if shade else cover(art, *SIZE), (0, 0))

    def _title(self, app: "Preview") -> None:
        self._scene("village")
        self.lantern(88, 107, 48)
        pygame.draw.line(self.canvas, (119, 103, 81), (143, 130), (283, 130))
        self.text("The Last", (86, 165), 78, PAPER, serif=True)
        self.text("Lantern", (82, 241), 111, PAPER, serif=True)
        self.text("A village deduction game", (94, 372), 22, TEXT)
        self.button((94, 425, 302, 56), "Play", "play", primary=True)
        self.button((94, 493, 302, 49), "How to Play", "help")
        if app.demo:
            self.pill("Demo mode", 94, 584)

    def _help(self) -> None:
        self._scene("village")
        self.box((70, 90, 668, 527), INK, LINE)
        self.text("How to Play", (104, 120), 46, PAPER, serif=True)
        steps = (
            (
                "Read the notebook",
                "Select a clue to see its owner in ivory, named people in amber, "
                "and the counted area in blue. Other cards dim.",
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
        self.text("Mark uses a color or Reviewed. Marks are your notes.", (104, 498), 16, MUTED)
        self.button((104, 535, 158, 45), "Back to Title", "title")
        self.button((274, 535, 182, 45), "Play", "play", primary=True)

    def _areas(self, app: "Preview") -> None:
        self._scene("village", 183)
        self._frame()
        self.button((62, 36, 138, 39), "Back to Title", "title")
        if app.demo:
            self.pill("Demo mode", 1083, 43)
        self.text("Choose an Area", (62, 97), 52, PAPER, serif=True)
        for index, area in enumerate(AREAS):
            x = 62 + index * 390
            rect = pygame.Rect(x, 193, 376, 418)
            self.box(rect, PANEL, AMBER if rect.collidepoint(self.mouse) else LINE)
            self.canvas.blit(cover(area.art, 372, 203, 0.88), (x + 2, 195))
            self.pill(f"{area.size} × {area.size}", x + 19, 211, color=PAPER, fill=INK)
            self.text(area.title, (x + 18, 414), 31, PAPER, serif=True)
            self.paragraph(area.description, pygame.Rect(x + 19, 465, 336, 70), 18, MUTED)
            self.hits.append((rect, "area", index))
            preview = area.is_layout_preview(app.demo)
            label = "Layout preview" if preview else "Choose case"
            self.button((x + 18, 543, 340, 48), label, "area", index, primary=not preview)

    def _cases(self, app: "Preview") -> None:
        area = app.area
        self._scene(area.art, 169)
        self._frame()
        self.button((62, 36, 138, 39), "Back to Areas", "areas")
        if app.demo:
            self.pill("Demo mode", 1083, 43)
        self.text(area.title, (62, 114), 47, PAPER, serif=True)
        self.text(
            "Read-only layout preview" if area.is_layout_preview(app.demo) else "Choose a case",
            (66, 185),
            20,
            TEXT,
        )
        photo = pygame.Rect(62, 239, 438, 269)
        self.canvas.blit(cover(area.art, *photo.size, 0.85), photo)
        pygame.draw.rect(self.canvas, LINE, photo, 1)
        options = [(index, case) for index, case in enumerate(CASES) if case.art == area.art]
        for row, (index, case) in enumerate(options):
            rect = pygame.Rect(549, 110 + row * 173, 669, 153)
            self.box(rect, PANEL, AMBER if rect.collidepoint(self.mouse) else LINE)
            self.text(case.title, (rect.x + 20, rect.y + 16), 31, PAPER, serif=True)
            self.paragraph(
                case.description, pygame.Rect(rect.x + 21, rect.y + 69, 410, 60), 17, MUTED
            )
            preview = case.is_layout_preview(app.demo)
            status = (
                "Preview"
                if preview
                else (
                    "Demo"
                    if app.demo
                    else "Completed"
                    if case.id in app.completed_cases
                    else "Unsolved"
                )
            )
            self.pill(f"{case.size} × {case.size}   ·   {status}", rect.x + 487, rect.y + 20)
            self.hits.append((rect, "case", index))
            self.button(
                (rect.right - 179, rect.bottom - 51, 157, 36),
                "View layout" if preview else "Load case",
                "case",
                index,
                primary=not preview,
            )
        if app.message:
            self.paragraph(app.message, pygame.Rect(62, 645, 1140, 50), 17, RED)

    def _story(self, app: "Preview") -> None:
        case = app.case
        closed = app.screen == "closed"
        speech = app.speech
        self._scene(case.art, 64)
        self._frame()
        self.button((51, 32, 147, 40), "Back to Cases", "cases")
        self.box((51, 105, 418, 148), INK, LINE, radius=9)
        if mode := app.mode_label:
            self.pill(mode, 73, 123)
        title_y = 151 if mode or not closed else 134
        self.text("Case Closed" if closed else case.title, (71, title_y), 45, PAPER, serif=True)
        if closed:
            self.text(f"{len(app.state.known)} cards open", (75, title_y + 60), 16, MUTED)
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
        self._scene(case.art, 126)
        self._frame()
        self.button((34, 34, 142, 40), "Back to Cases", "cases")
        self.box((192, 23, 329, 67), INK, LINE, radius=8)
        self.text(case.title, (207, 25), 34, PAPER, serif=True)
        size_label = f"{state.board.size} × {state.board.size}"
        if mode := app.mode_label:
            size_label = f"{size_label}  ·  {mode}"
        self.text(size_label, (209, 65), 15, MUTED)
        if app.tutorial:
            label = "Skip tutorial" if app.guide_visible else "Tutorial"
            self.button((593, 34, 136, 40), label, "guide")
        if not app.layout_only:
            self.button(
                (741, 34, 76, 40),
                "Hint",
                "hint",
                enabled=not (busy or app.auto or solved or app.speech),
            )
            self._reasoning_controls(app, busy, solved)
        self.button((1142, 34, 104, 40), "Restart", "restart")
        self._cards(app)
        self._notebook(app)
        self._selected_details(app)
        if app.guide_visible and app.guide_step == 1:
            self._card_coach(self.card_rects["B1"])
        if app.action_card:
            self._card_actions(app)
        if app.mark_target:
            self._mark_palette(app)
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
            enabled=not (
                app.auto or solved or unavailable or (busy and app.pending.kind != "hint")
            ),
        )
        self.button((959, 34, 79, 40), "Stop", "stop", enabled=busy or app.auto)

    def _cards(self, app: "Preview") -> None:
        state = app.state
        self.box(BOARD)
        self.text("Villagers", (51, 116), 25, PAPER, serif=True)
        if app.contextual_focus:
            self._focus_legend()
        elif app.guide_visible and app.guide_step == 0:
            self.text("Start with Alice's open card at A1", (185, 124), 15, MUTED)
        else:
            self.text("Select a card to read or decide", (185, 124), 15, MUTED)
        self.text(
            f"{len(state.known)} / {len(state.board.cells)} open", (770, 122), 17, TEXT, bold=True
        )
        revealed = {
            known.cell_id: (known.verdict, clue)
            for known, clue in zip(state.known, state.revealed_clues, strict=True)
        }
        self.card_rects.clear()
        size = state.board.size
        width = (838 - (size - 1) * 9) / size
        height = (431 - (size - 1) * 9) / size
        offset = {"watchmakers-row-3x3": 5, "orchard-gate-3x3": 9}.get(state.board.puzzle_id, 0)
        for index, cell in enumerate(state.board.cells):
            row, column = divmod(index, size)
            rect = pygame.Rect(
                round(50 + column * (width + 9)),
                round(168 + row * (height + 9)),
                round(width),
                round(height),
            )
            self.card_rects[cell.id] = rect
            self.hits.append((rect, "card", cell.id))
            if app.flip and app.flip[0] == cell.id and 0 <= app.now - app.flip[1] < FLIP_MS:
                self._flipping_card(app, cell, rect, index + offset, revealed)
                continue
            self._card(app, cell, rect, index + offset, *revealed.get(cell.id, (None, None)))

    def _focus_legend(self) -> None:
        items = (
            (186, "Clue owner", PAPER),
            (289, "Named / anchor", AMBER),
            (423, "Region", REGION_BLUE),
            (505, "Unrelated", MUTED),
        )
        for x, label, color in items:
            pygame.draw.rect(self.canvas, color, (x, 127, 10, 10), 2, border_radius=2)
            self.text(label, (x + 16, 122), 14, color)
        self.button((622, 113, 117, 34), "Clear focus", "clear-focus")

    def _flipping_card(
        self,
        app: "Preview",
        cell: CellMetadata,
        rect: pygame.Rect,
        portrait: int,
        revealed: dict[str, tuple[Verdict, Clue]],
    ) -> None:
        """Squeeze the closed face to zero width, then grow the open face back."""
        progress = (app.now - app.flip[1]) / FLIP_MS
        verdict, clue = revealed.get(cell.id, (None, None))
        if progress >= 0.5:
            self._card(app, cell, rect, portrait, verdict, clue)
        else:
            self._card(app, cell, rect, portrait, None, None)
            if clue:  # Keep the open card's clue clickable while its closed face shows.
                self.hits.append((rect, "clue-marker", clue.id))
        image = self.canvas.subsurface(rect).copy()
        width = max(1, round(rect.width * abs(1 - 2 * progress)))
        self.canvas.fill(PANEL, rect)
        squeezed = pygame.transform.smoothscale(image, (width, rect.height))
        self.canvas.blit(squeezed, squeezed.get_rect(center=rect.center))

    def _card(
        self,
        app: "Preview",
        cell: CellMetadata,
        rect: pygame.Rect,
        portrait: int,
        verdict: Verdict | None,
        clue: Clue | None,
    ) -> None:
        x, y = rect.topleft
        selected = cell.id == app.selected
        focus = app.contextual_focus
        role = focus.role(cell.id) if focus else None
        owner = role == "owner"
        hinted = cell.id == app.hint_cell
        hint = app.hint_evidence if app.hint_stage else None
        supporting_clue = hint and clue and clue.id in hint.clue_ids
        supporting_verdict = hint and any(item.cell_id == cell.id for item in hint.known)
        fill = {Verdict.INNOCENT: (36, 57, 55), Verdict.CRIMINAL: (66, 47, 52), None: (34, 44, 57)}[
            verdict
        ]
        if rect.collidepoint(self.mouse):
            fill = tuple(channel + 6 for channel in fill)
        self.box(rect, fill, LINE, radius=9)
        if owner or supporting_clue or supporting_verdict:
            self.box(
                rect.inflate(-12, -12).clip(pygame.Rect(x + 6, y + 6, rect.width - 12, 17)),
                (43, 81, 85),
                None,
                radius=4,
            )

        self.text(cell.id, (x + 10, y + 4), 14, PAPER, bold=True)
        if selected and not hinted:
            self.text("Selected", (x + 38, y + 4), 13, PAPER, bold=True)
        if clue:
            marker = pygame.Rect(rect.right - 59, y + 3, 23, 19)
            self._speech_icon(
                marker.x + 4, marker.y + 3, EVIDENCE if owner or supporting_clue else PAPER
            )
            self.hits.append((rect, "clue-marker", clue.id))

        if verdict:
            compact = rect.height < 90
            side = 26 if compact else 32
            self.canvas.blit(villager(portrait, side), (x + 11, y + 25))
            tx = x + side + 17
            self.text(
                cell.name,
                (tx, y + 24),
                15 if compact else 17,
                PAPER,
                bold=True,
                max_width=rect.right - tx - 82,
            )
            self.text(
                cell.occupation,
                (tx, y + 40),
                13 if compact else 14,
                MUTED,
                max_width=rect.right - tx - 9,
            )
            status_x = rect.right - (73 if compact else 84)
            color = GREEN if verdict == Verdict.INNOCENT else RED
            self._verdict_icon((status_x, y + 35), verdict)
            self.text(
                verdict.value.title(),
                (status_x + 9, y + 26),
                13 if compact else 15,
                color,
                bold=True,
            )
            if supporting_verdict:
                pygame.draw.line(
                    self.canvas, EVIDENCE, (status_x - 5, y + 43), (rect.right - 10, y + 43), 2
                )
            self._card_clue(rect, clue_text(clue, app.state.board), bool(supporting_clue or owner))
        else:
            compact = rect.height < 90
            side = 38 if compact else 56 if rect.height < 120 else 73
            top = y + 26
            self.canvas.blit(villager(portrait, side), (x + 12, top))
            tx = x + side + 21
            self.text(
                cell.name,
                (tx, top - 1),
                17 if compact else 21,
                PAPER,
                bold=True,
                max_width=rect.right - tx - 7,
            )
            self.text(
                cell.occupation,
                (tx, top + (16 if compact else 25)),
                13 if compact else 16,
                MUTED,
                max_width=rect.right - tx - 7,
            )
            lock_y = min(top + (29 if compact else 48), rect.bottom - 18)
            self._verdict_icon((tx + 5, lock_y + 8), None)
            self.text("Closed", (tx + 15, lock_y), 13, MUTED, bold=True)

        if role == "unrelated":
            self.canvas.blit(card_shade(rect.size), rect)
        edge = {"owner": PAPER, "direct": AMBER, "member": REGION_BLUE}.get(role)
        if edge is not None:
            pygame.draw.rect(self.canvas, edge, rect, 3, border_radius=9)
        elif selected:
            pygame.draw.rect(self.canvas, PAPER, rect, 2, border_radius=9)
        if mark := app.marks.get(cell.id):
            self._mark_badge(pygame.Rect(rect.right - 34, y + 5, 25, 17), mark)
        if hinted:
            marker = pygame.Rect(rect.right - 107, y + 4, 59, 18)
            self.box(marker, (75, 53, 115), HINT, radius=4)
            self._bulb(marker.x + 9, marker.centery, PAPER)
            self.text("Hint", (marker.x + 19, marker.y + 1), 13, PAPER, bold=True)
            pygame.draw.line(
                self.canvas, HINT, (x + 10, rect.bottom - 8), (rect.right - 10, rect.bottom - 8), 3
            )

    def _card_clue(self, rect: pygame.Rect, clue: str, focused: bool) -> None:
        text_size = 17 if rect.height >= 120 else 16 if rect.height >= 90 else 14
        face = font(text_size)
        line_height = text_size + 2
        y = rect.y + 56
        width = rect.width - 24
        lines = wrap(clue, face, width)
        capacity = max(1, (rect.bottom - y - 5) // line_height)
        if rect.height < 90 or len(lines) > capacity:
            lines = [*lines[: capacity - 1], "Read full clue  ›"]
        if focused:
            self.box(
                (rect.x + 7, y, rect.width - 14, rect.bottom - y - 3),
                (35, 75, 77),
                None,
                radius=4,
            )
        for index, line in enumerate(lines):
            color = EVIDENCE if line == "Read full clue  ›" else PAPER
            self.text(line, (rect.x + 12, y + index * line_height), text_size, color)

    def _mark_badge(self, rect: pygame.Rect, mark: str) -> None:
        color = REVIEW_COLOR if mark == REVIEWED else MARK_COLORS[mark]
        self.box(rect, color, None, radius=4)
        x, y = rect.center
        if mark == REVIEWED:
            pygame.draw.lines(
                self.canvas, INK, False, [(x - 5, y), (x - 1, y + 3), (x + 5, y - 4)], 2
            )
        else:
            pygame.draw.line(self.canvas, INK, (x - 4, y + 4), (x + 3, y - 3), 2)
            pygame.draw.circle(self.canvas, INK, (x - 4, y + 4), 1)

    def _mark_button(
        self, rect: pygame.Rect, cell_id: str | None, mark: str | None, *, enabled=True
    ) -> None:
        hover = enabled and rect.collidepoint(self.mouse)
        self.box(rect, (51, 61, 72) if hover else CARD, PAPER if hover else LINE, radius=6)
        color = PAPER if enabled else MUTED
        if mark:
            self._mark_badge(pygame.Rect(rect.x + 6, rect.centery - 8, 22, 16), mark)
            self.text(
                mark,
                (rect.x + 34, rect.centery - 9),
                14,
                color,
                bold=True,
                max_width=rect.width - 39,
            )
        else:
            self.center("Mark", rect.center, 14, color, bold=True)
        if enabled:
            self.hits.append((rect, "mark", cell_id))

    def _bulb(self, x: int, y: int, color) -> None:
        pygame.draw.circle(self.canvas, color, (x, y - 2), 4, 1)
        pygame.draw.line(self.canvas, color, (x - 2, y + 3), (x + 2, y + 3), 2)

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
            panel.height = 385
        self.box(panel)
        tabs = [
            ("Clues", "clues"),
            ("History", "history"),
            ("Stats", "stats"),
        ]
        width = (panel.width - 29) // len(tabs)
        for index, (label, tab) in enumerate(tabs):
            self.button(
                (panel.x + 10 + index * (width + 3), panel.y + 12, width, 34),
                label,
                "tab",
                tab,
                primary=app.tab == tab,
            )
        self.record_area = pygame.Rect(
            panel.x + 11, panel.y + 61, panel.width - 22, panel.height - 89
        )
        self._records(app)
        if self.scroll_limit:
            self.text("Scroll for more", (panel.x + 14, panel.bottom - 24), 14, MUTED)

    def _records(self, app: "Preview") -> None:
        state = app.state
        names = {cell.id: cell.name for cell in state.board.cells}
        records = []
        if app.tab == "stats":
            records = self._stats_records(app)
        elif app.tab == "history":
            for entry in app.trace:
                event = entry.event
                if event.after.session != state.token.session or event.step > state.accepted_steps:
                    continue
                title = (
                    f"{event.step:02d}   {event.known.cell_id}  {event.known.verdict.value.title()}"
                )
                count = len(entry.reasoning.queries) if entry.reasoning else 0
                records.append(
                    (
                        None,
                        None,
                        title,
                        f"{clue_text(event.clue, state.board)}\n{count} reasoning queries",
                        False,
                    )
                )
        else:
            evidence = app.hint_evidence if app.hint_stage else None
            for known, clue in zip(state.known, state.revealed_clues, strict=True):
                highlighted = evidence is not None and clue.id in evidence.clue_ids
                records.append(
                    (
                        clue.id,
                        known.cell_id,
                        f"{known.cell_id}  {names[known.cell_id]}",
                        clue_text(clue, state.board),
                        highlighted,
                    )
                )
            if evidence:
                for known in evidence.known:
                    records.append(
                        (
                            None,
                            None,
                            f"{known.cell_id}  {names[known.cell_id]}",
                            f"Open verdict · {known.verdict.value.title()}",
                            True,
                        )
                    )
                records.sort(key=lambda record: not record[-1])

        area = self.record_area
        text_size = 17 if app.tab == "stats" else 18
        face = font(text_size)
        line_height = face.get_linesize() + (0 if app.tab == "stats" else 4)
        rows = []
        offset = 0
        for clue_id, owner, heading, text, evidence in records:
            lines = self.wrap_record(text, face, area.width - 37)
            height = 49 + len(lines) * line_height
            if app.focus_record and clue_id and clue_id == app.active_clue:
                if offset < app.scroll:
                    app.scroll = offset
                elif offset + height > app.scroll + area.height:
                    app.scroll = min(offset, offset + height - area.height)
            rows.append((clue_id, owner, heading, lines, offset, height, evidence))
            offset += height + 8
        app.focus_record = False
        self.scroll_limit = max(0, offset - 8 - area.height)
        app.scroll = max(0, min(self.scroll_limit, app.scroll))

        self.canvas.set_clip(area)
        if not rows:
            self._notebook_empty(app, area)
        for clue_id, owner, heading, lines, top, height, evidence in rows:
            rect = pygame.Rect(area.x, area.y + top - app.scroll, area.width - 8, height)
            if not rect.colliderect(area):
                continue
            focused = clue_id is not None and clue_id == app.active_clue
            accent = EVIDENCE if evidence else PAPER
            self.box(rect, (37, 69, 72) if evidence else CARD, accent if evidence else LINE)
            if focused:
                pygame.draw.rect(self.canvas, PAPER, rect, 2, border_radius=9)
            can_mark = owner is not None and not app.layout_only
            self.text(
                heading,
                (rect.x + 12, rect.y + 9),
                17,
                accent,
                bold=True,
                max_width=rect.width - (134 if can_mark else 24),
            )
            for index, line in enumerate(lines):
                self.text(line, (rect.x + 12, rect.y + 38 + index * line_height), text_size, TEXT)
            if clue_id is not None:
                self.hits.append((rect.clip(area), "clue", clue_id))
            if can_mark:
                button = pygame.Rect(rect.right - 117, rect.y + 6, 109, 27)
                self._mark_button(
                    button, owner, app.marks.get(owner), enabled=area.contains(button)
                )
        self.canvas.set_clip(None)
        if self.scroll_limit:
            thumb = max(28, area.height**2 // (area.height + self.scroll_limit))
            thumb_y = area.y + (area.height - thumb) * app.scroll // self.scroll_limit
            self.box((area.right - 4, area.y, 4, area.height), INK, None, radius=2)
            self.box((area.right - 4, thumb_y, 4, thumb), MUTED, None, radius=2)

    def _stats_records(self, app: "Preview") -> list[tuple]:
        knowledge = app.knowledge
        counts = (
            f"Primary variables: {knowledge.primary_variables}\n"
            f"Auxiliary variables: {knowledge.auxiliary_variables}\n"
            f"CNF clauses: {knowledge.clauses}"
            if knowledge
            else "Primary variables: Unavailable\nAuxiliary variables: Unavailable\n"
            "CNF clauses: Unavailable"
        )
        counts += f"\nActive revealed clues: {len(app.state.revealed_clues)}"
        run = app.auto_stats
        if run is None:
            auto = "Start Auto Solve to measure a run."
        else:

            def measured(value, partial=False, *, available=True):
                if not available or (partial and not value):
                    return "Unavailable"
                number = f"{value:.4f} s" if isinstance(value, float) else str(value)
                return f"{number} (partial)" if partial else number

            labels = (
                ("SAT calls", run.sat_calls),
                ("Decisions", run.decisions),
                ("Unit propagations", run.propagations),
                ("Backtracks", run.backtracks),
                ("SAT runtime", run.sat_seconds),
            )
            auto = "\n".join(
                [
                    f"Solver: {run.solver or 'Unavailable'}",
                    f"Status: {run.status}",
                    f"Progress: {run.accepted} / {run.remaining_at_start} deductions",
                    f"Accepted deduction steps: {run.accepted}",
                    *(
                        f"{label}: {measured(value, run.partial_sat, available=bool(run.solver))}"
                        for label, value in labels
                    ),
                    f"Reasoning runtime: {measured(run.reasoning_seconds, run.partial_reasoning)}",
                ]
            )
        return [
            (None, None, "Current Knowledge Base", counts, False),
            (None, None, "Auto Solve Statistics", auto, False),
        ]

    def _notebook_empty(self, app: "Preview", area: pygame.Rect) -> None:
        message = "No verdicts recorded yet." if app.tab == "history" else "No clues are open yet."
        self.text(message, (area.x + 4, area.y + 8), 17, MUTED)

    def _selected_details(self, app: "Preview") -> None:
        self.box((34, 631, 870, 60))
        if app.selected:
            cell = next(cell for cell in app.state.board.cells if cell.id == app.selected)
            self.text(f"{cell.id}  ·  {cell.name}", (51, 636), 19, PAPER, bold=True, max_width=300)
            self.text(cell.occupation, (51, 661), 16, MUTED, max_width=300)
        else:
            self.text("Select a villager", (51, 648), 17, MUTED)
        if app.message and not app.action_card:
            self.paragraph(
                app.message,
                pygame.Rect(366, 640, 356, 45),
                16,
                RED if app.error else MUTED,
                spacing=1,
            )
        if not app.layout_only:
            self._mark_button(
                pygame.Rect(741, 642, 146, 36),
                app.selected,
                app.marks.get(app.selected),
                enabled=bool(app.selected),
            )

    def _mark_palette(self, app: "Preview") -> None:
        rect = pygame.Rect(442, 452, 454, 159)
        self.box(rect.move(0, 4), (10, 13, 21), None, radius=10)
        self.box(rect, INK, (117, 121, 130), radius=10)
        self.hits.append((rect, "panel", None))
        target = app.mark_target
        cell = next(cell for cell in app.state.board.cells if cell.id == target)
        current = app.marks.get(target)
        self.text(
            f"{cell.id}  ·  {cell.name}",
            (rect.x + 14, rect.y + 11),
            20,
            PAPER,
            bold=True,
            max_width=266,
        )
        self.text(f"Mark: {current or 'None'}", (rect.x + 300, rect.y + 15), 15, MUTED)
        for index, (name, color) in enumerate(MARK_COLORS.items()):
            swatch = pygame.Rect(rect.x + 14 + index * 86, rect.y + 45, 81, 49)
            hover = swatch.collidepoint(self.mouse)
            edge = color if current == name else PAPER if hover else LINE
            self.box(swatch, (51, 61, 72) if hover else CARD, edge, radius=6)
            pygame.draw.rect(
                self.canvas, color, (swatch.centerx - 13, swatch.y + 7, 26, 9), border_radius=3
            )
            self.center(name, (swatch.centerx, swatch.y + 32), 13, PAPER, bold=True)
            if current == name:
                pygame.draw.rect(self.canvas, edge, swatch, 2, border_radius=6)
            self.hits.append((swatch, "mark-color", name))

        reviewed = pygame.Rect(rect.x + 14, rect.y + 108, 139, 37)
        opened = app.is_open(target)
        hover = opened and reviewed.collidepoint(self.mouse)
        edge = REVIEW_COLOR if current == REVIEWED else PAPER if hover else LINE
        self.box(reviewed, (51, 61, 72) if hover else CARD, edge, radius=6)
        if opened:
            self._mark_badge(pygame.Rect(reviewed.x + 9, reviewed.centery - 8, 24, 16), REVIEWED)
            self.hits.append((reviewed, "mark-reviewed", None))
        self.center(
            "Reviewed",
            (reviewed.centerx + (10 if opened else 0), reviewed.centery),
            15,
            PAPER if opened else MUTED,
            bold=True,
        )
        if not opened:
            self.text("Open the card first", (rect.x + 164, rect.y + 117), 14, MUTED)
        self.button(
            (rect.right - 124, rect.y + 108, 110, 37),
            "Clear mark",
            "clear-mark",
            enabled=current is not None,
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
        cutout = guide_cutout(app.case.art, 147)
        self.canvas.blit(cutout, (918 - speech.slide(app.now, 9), 546))
        bubble = pygame.Rect(1000, 501, 246, 190)
        self._speech_bubble(app.case, speech, bubble, app.now, size=17)
        self.hits.append((bubble, "speech", None))
        if app.hint_stage == 1:
            self.button((1012, 648, 139, 34), "Show next step", "next-hint", primary=True)
        self.button((1160, 648, 72, 34), "Close", "dismiss-hint")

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
