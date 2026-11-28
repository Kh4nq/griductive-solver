"""The Tabletop view: every screen of the game, drawn and animated as the frozen mockup.

The view draws the app state onto a 1280×720 canvas and lists hit targets by name
(`card`, `verdict`, `tab`, …); app.py turns clicks on them into actions.

Motion follows dir-2.html: the view watches the app state from frame to frame, turns each
change into the mockup's animation (deal, pick-up, flip, tilt, shake, wiggle, wave) and
keeps CSS-like transitions for hover, highlights, slips and the verdict pair.
"""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

import pygame

from griductive.domain.contracts import ReasoningStatus
from griductive.domain.models import BoardStatus, Verdict
from griductive.game.engine import SubmitStatus
from griductive.ui.cases import AREAS
from griductive.ui.tabletop import cards, motion, pixels, shapes, sprites, text, wording
from griductive.ui.tabletop.inspector import BigFace, Slip, big_card, slip
from griductive.ui.tabletop.motion import (
    EASE,
    EASE_OUT,
    LINEAR,
    OUT,
    SPRING,
    Anim,
    Transition,
    bezier,
    frames,
)
from griductive.ui.tabletop.notebook import NotebookMixin
from griductive.ui.tabletop.overlays import OverlaysMixin
from griductive.ui.tabletop.pixels import Layer
from griductive.ui.tabletop.screens import ScreensMixin

if TYPE_CHECKING:
    from griductive.ui.app import Preview

SIZE = (1280, 720)
RESIZE_MS = 200  # a new window size must hold this long before it is redrawn
CREAM = (0xF1, 0xEA, 0xDB)
MUTED = (0xC8, 0xD3, 0xCE)
LABEL = (0x9F, 0xB2, 0xAC)
GREEN = (0x6F, 0x90, 0x78)
RUST = (0xB5, 0x55, 0x3D)
GRID = (192, 72)
STEP = (134, 162)


@dataclass(frozen=True)
class Geometry:
    """Where the cards of one board size sit: card box, pitch, offset inside the 524×640
    grid, and the ribbon's place on the card (tabletop.css .g; screens.css .slot and .c5)."""

    size: int
    w: float
    h: float
    sx: float
    sy: float
    ox: float = 0.0
    oy: float = 0.0
    ribbon: tuple = (98, -2)
    ribbon_group: str = "chrome"

    def origin(self, cell: str) -> tuple[float, float]:
        col, row = "ABCDE".index(cell[0]), int(cell[1:]) - 1
        return GRID[0] + self.ox + col * self.sx, GRID[1] + self.oy + row * self.sy

    def rect(self, cell: str) -> pygame.Rect:
        x, y = self.origin(cell)
        return pygame.Rect(round(x), round(y), round(self.w), round(self.h))

    def diagonal(self, cell: str) -> int:
        return "ABCDE".index(cell[0]) + int(cell[1:]) - 1

    @property
    def centre(self) -> tuple[float, float]:
        return self.w / 2, self.h / 2


GEOMETRY = {
    4: Geometry(4, 122, 152, 134, 162),
    3: Geometry(3, 158.6, 197.6, 176.6, 215.6, 6, 5, (127.4, -2.6), "board3"),
    5: Geometry(5, 96, 120, 107, 130, ribbon=(79, -2), ribbon_group="board5"),
}
DECK = (44, 250)
# The mockup shows a slip for 1.8 s after an accepted verdict and 2.6 s otherwise; the hint
# itself stays active after its slip leaves. The guide's closing words stay until clicked.
ACCEPTED_SLIP_MS = 1800
SLIP_MS = 2600
# dir-2 timings (direction-approved.md, "Motion")
DEAL_MS, DEAL_STAGGER = 560, 55
DEAL_EASE = bezier(0.2, 0.9, 0.25, 1.05)
FLIP_OUT, FLIP_IN = bezier(0.5, 0, 0.9, 0.4), bezier(0.2, 1.4, 0.4, 1)
CARD_FLIP, BIG_FLIP = 440, 520
AFTER_FLIP = round(BIG_FLIP / 2 + BIG_FLIP / 2 * 1.25)  # verdict() awaits both flips
PICK_MS, PICK_EASE = 520, bezier(0.2, 0.9, 0.3, 1)
SOLVED_DELAY = 900
REFUSED = {
    SubmitStatus.INCONSISTENT: "The clues conflict",
    SubmitStatus.TIMEOUT: "Reasoning timed out",
    SubmitStatus.RECURSION_LIMIT: "Reasoning too deep",
}


def _flip(start: int, duration: int, lift: float) -> list[Anim]:
    """Proto.flip: shrink to an edge with a lift, then grow back with a springy ease."""
    half = duration / 2
    return [
        Anim(start, half, frames({"ty": 0, "sx": 1}, {"ty": -lift, "sx": 0}), FLIP_OUT),
        Anim(
            start + half, half * 1.25, frames({"ty": -lift, "sx": 0}, {"ty": 0, "sx": 1}), FLIP_IN
        ),
    ]


def _tilt(start: int, degrees: float) -> Anim:
    values = ({"rot": 0}, {"rot": degrees}, {"rot": degrees}, {"rot": 0})
    return Anim(start, 1100, frames(*values, offsets=[0, 0.35, 0.7, 1]), bezier(0.4, 0, 0.2, 1))


def _shake(start: int, amp: float) -> Anim:
    steps = (0, -amp, amp, -amp * 0.7, amp * 0.5, -amp * 0.25, 0)
    return Anim(start, 460, frames(*({"tx": x} for x in steps)), EASE_OUT)


@dataclass
class CardMotion:
    """CSS transitions of one board card (`.g`) and the animations that override them."""

    lift: Transition = field(default_factory=lambda: Transition(0.0, 350, OUT))
    rot: Transition = field(default_factory=lambda: Transition(0.0, 350, OUT))
    dim: Transition = field(default_factory=lambda: Transition(0.0, 350, EASE))
    ribbon: Transition = field(default_factory=lambda: Transition(0.0, 350, SPRING))
    ribbon_color: str = "ribbon-gold"
    shadow: str = ""
    shadow_from: str = ""
    shadow_at: int = -(10**9)
    anims: list = field(default_factory=list)

    def override(self, now: int) -> dict | None:
        """The latest active animation replaces the transform, as in Web Animations."""
        self.anims = [a for a in self.anims if now < a.end or a.fill_forwards]
        if motion.REDUCED:
            return None
        for anim in reversed(self.anims):
            if anim.active(now):
                return anim.value(now)
        return None


@dataclass
class BoardMotion:
    """Everything the view remembers between frames to animate one board session."""

    session: str | None = None
    deal_at: int = 0
    dealt_open: tuple = ()
    cards: dict = field(default_factory=dict)
    faces: dict = field(default_factory=dict)  # face drawn last frame, per cell
    big_face: BigFace | None = None
    big_anims: list = field(default_factory=list)
    selected: str | None = None
    flip: tuple | None = None
    accept: tuple | None = None  # (cell, start, old card face, old big face)
    reject_key: tuple | None = None
    rejected: tuple | None = None  # (cell, start)
    hint_stage: int = 0
    hint_unsel: str | None = None  # selected when the evidence came up; drawn unselected
    solved_at: int | None = None
    deck_slide: tuple | None = None  # (start, dx, dy)
    pips: dict = field(default_factory=dict)  # cell -> time its colour arrived
    slip_y: Transition = field(default_factory=lambda: Transition(30.0, 400, SPRING))
    slip_o: Transition = field(default_factory=lambda: Transition(0.0, 250, EASE))
    slip_shown: Slip | None = None
    slip_since: tuple = (None, 0)
    verdict_o: Transition = field(default_factory=lambda: Transition(0.0, 250, EASE))
    verdict_y: Transition = field(default_factory=lambda: Transition(8.0, 250, EASE))
    buttons: dict = field(default_factory=dict)
    tab: str = "details"
    swap_at: int | None = None
    swap_from: tuple | None = None
    last_inspector: tuple | None = None
    tab_hover: dict = field(default_factory=dict)
    tab_nudge: dict = field(default_factory=dict)
    mark_spin: Transition = field(default_factory=lambda: Transition(0.0, 250, SPRING))
    palette_open: bool = False
    palette_at: int = -(10**9)
    marks: dict = field(default_factory=dict)
    flying: dict = field(default_factory=dict)
    dialog: str | None = None
    dialog_at: int = 0


class TabletopView(ScreensMixin, OverlaysMixin, NotebookMixin):
    def __init__(self):
        pixels.set_scale(1)  # tests and tools start from the design's own size
        self.canvas = _screen()
        self.hits: list[tuple[pygame.Rect, str, object]] = []
        self.mouse = (0, 0)
        self.record_area = pygame.Rect(0, 0, 0, 0)  # the scrolling list, for the mouse wheel
        self.scroll_limit = 0
        self.card_rects: dict[str, pygame.Rect] = {}
        self.motion = BoardMotion()
        self.geo = GEOMETRY[4]
        self._busy = False
        self._hovers: dict = {}
        self._scene: str | None = None
        self._scene_since = 0
        self._previous: Layer | None = None
        self._title_area = -1
        self._title_pulse = -(10**9)
        self._preloaded = False
        self._wanted: tuple | None = None  # (scale, since) while a resize settles

    def follow(self, width: int, now: int) -> None:
        """Match the resolution to a window `width` pixels wide. While the window is being
        resized the last picture is stretched; once the size holds for RESIZE_MS it is
        drawn afresh."""
        wanted = min(pixels.MAX_SCALE, max(1.0, width / SIZE[0]))
        if wanted == pixels.scale():
            self._wanted = None
        elif self._scene is None:  # nothing drawn yet
            self.set_scale(wanted)
        elif self._wanted is None or self._wanted[0] != wanted:
            self._wanted = (wanted, now)
        elif now - self._wanted[1] >= RESIZE_MS:
            self.set_scale(wanted)

    def set_scale(self, value: float) -> None:
        """Draw at `value` real pixels per design pixel (1 to 2), so the window stays sharp."""
        before = pixels.scale()
        pixels.set_scale(value)
        if pixels.scale() == before:
            return
        self.canvas = _screen()
        self._preloaded = False  # decode the other set of atlases on the title
        self._wanted = None
        # pictures kept from earlier frames belong to the old scale
        self._previous = None
        self.motion.last_inspector = self.motion.swap_from = self.motion.swap_at = None

    def animating(self, now: int) -> bool:
        return self._busy

    def draw(self, app: "Preview", mouse: tuple[int, int]) -> None:
        self.mouse = mouse
        self.hits.clear()
        self._busy = False
        scene = {"areas": "title", "closed": "board"}.get(app.screen, app.screen)
        if scene != self._scene:
            # a new screen: remember the last frame to fade it out over the new one
            self._previous = self.canvas.copy() if self._scene is not None else None
            self._scene, self._scene_since = scene, app.now
        if scene == "title":
            self._tabletop_title(app)
        elif scene == "help":
            self._help_screen(app)
        elif scene == "cases":
            self._case_list(app)
        elif scene == "opening":
            self._opening_screen(app)
            self._warm(app)
        elif scene == "board" and app.state is not None:
            self._tabletop_board(app)
        else:
            self.canvas.blit(sprites.felt(), (0, 0))  # a board without a state yet
        self._fade_previous(app)
        if app.dialog:
            self._dialog(app)

    def _fade_previous(self, app: "Preview") -> None:
        """The previous screen fades out over the new one in 0.24 s."""
        if self._previous is None or motion.REDUCED:
            return
        k = (app.now - self._scene_since) / 240
        if k >= 1:
            self._previous = None
            return
        self._previous.set_alpha(round(255 * (1 - EASE(k))))
        self.canvas.blit(self._previous, (0, 0))
        self._busy = True

    def _warm(self, app: "Preview") -> None:
        """While the guide speaks, compose a couple of cards per frame so the deal does not
        stall on its first frame."""
        state = app.state
        pairs = zip(state.known, state.revealed_clues, strict=True)
        known = {item.cell_id: (item.verdict.value, clue) for item, clue in pairs}
        names = {cell.id: cell.name for cell in state.board.cells}
        big_card(self._idle_face(app, known, names))
        budget = 2
        for cell in state.board.cells:
            verdict, clue = known.get(cell.id, (None, None))
            face = cards.Face(
                cell.id,
                cell.name,
                cell.occupation,
                verdict,
                wording.clue_text(clue, names) if clue else "",
                wording.tab_chip(clue) if clue else "",
                "",
                False,
                False,
                state.board.size,
            )
            if cards.board_card.cache_info().currsize and _is_cached(face):
                continue
            cards.board_card(face)
            budget -= 1
            if not budget:
                return

    # ------------------------------------------------------------------ board
    def _tabletop_board(self, app: "Preview") -> None:
        state, now, m = app.state, app.now, self.motion
        self.geo = GEOMETRY[state.board.size]
        canvas = self.canvas
        canvas.blit(sprites.felt(), (0, 0))
        self.record_area, self.scroll_limit = pygame.Rect(0, 0, 0, 0), 0
        pairs = zip(state.known, state.revealed_clues, strict=True)
        known = {item.cell_id: (item.verdict.value, clue) for item, clue in pairs}
        names = {cell.id: cell.name for cell in state.board.cells}
        self._events(app, known)
        self._mark_events(app)
        # verdict() updates the counts and selects the opened card only after both flips end
        flipping = m.accept and now < m.accept[1] + AFTER_FLIP
        settled = len(state.known) - (1 if flipping else 0)
        self._top_bar(app, known, settled)
        self._deck(state, now, settled)
        self._notebook_tabs(app)
        self._cards(app, known, names)
        self._inspector(app, known, names)
        shown = self._slip(app, known, names)
        self._verdicts(app, hidden=shown)
        self._mark_button(app)
        self._palette(app)
        self._flights(app)
        self._coach(app)
        if now < m.deal_at + self._deal_end(state) + 600:
            self._busy = True

    # --- turning state changes into the mockup's animations
    def _deal_end(self, state) -> int:
        n = len(state.board.cells)
        flips = len(self.motion.dealt_open) * CARD_FLIP * 1.125
        return round((n - 1) * DEAL_STAGGER + DEAL_MS + flips)

    def _events(self, app: "Preview", known: dict) -> None:
        state, now, m = app.state, app.now, self.motion
        if state.token.session != m.session:
            # Load or Restart: deal every card from the deck, then turn the open ones over.
            self.motion = m = BoardMotion(session=state.token.session, deal_at=now)
            m.dealt_open = tuple(cell.id for cell in state.board.cells if cell.id in known)
            m.selected, m.flip = app.selected, app.flip
            m.hint_stage = app.hint_stage
            geo = GEOMETRY[state.board.size]
            for i, cell in enumerate(state.board.cells):
                x, y = geo.origin(cell.id)
                dx, dy = DECK[0] - x, DECK[1] - y
                start = {
                    "tx": dx,
                    "ty": dy,
                    "rot": (i % 3 - 1) * 6,
                    "sx": 0.85,
                    "sy": 0.85,
                    "opacity": 0,
                }
                deal = Anim(
                    now + i * DEAL_STAGGER,
                    DEAL_MS,
                    [(0, start), (0.15, {"opacity": 1}), (1, {"rot": (i % 5 - 2) * 0.6})],
                    DEAL_EASE,
                    fill_backwards=True,
                )
                m.cards[cell.id] = CardMotion(anims=[deal])
            done = now + (len(state.board.cells) - 1) * DEAL_STAGGER + DEAL_MS
            for k, cell in enumerate(m.dealt_open):
                m.cards[cell].anims += _flip(round(done + k * CARD_FLIP * 1.125), CARD_FLIP, 12)
            return
        if app.flip and app.flip != m.flip and app.flip[0] in known:
            # An accepted verdict: both cards flip, the deck's top card slides to the board,
            # then (after verdict() awaits the flips) the big card is picked up again.
            m.flip = app.flip
            cell, start = app.flip[0], app.flip[1]
            m.accept = (cell, start, m.faces.get(cell), m.big_face)
            m.cards[cell].anims += _flip(start, CARD_FLIP, 12)
            m.big_anims = _flip(start, BIG_FLIP, 16)
            x, y = self.geo.origin(cell)
            m.deck_slide = (start, x - DECK[0], y - DECK[1])
            m.pips[cell] = start + AFTER_FLIP
            m.big_anims.append(self._pick_anim(cell, start + AFTER_FLIP))
            thud = ({"rot": 1, "ty": 0}, {"rot": 1, "ty": 3}, {"rot": 1})
            m.big_anims.append(Anim(start + AFTER_FLIP + 250, 180, frames(*thud), LINEAR))
            m.selected = app.selected
            if state.status == BoardStatus.SOLVED:
                m.solved_at = start
                closing = Anim(
                    start + SOLVED_DELAY,
                    600,
                    frames({"ty": 40, "rot": -6, "opacity": 0}, {"rot": 1, "opacity": 1}),
                    SPRING,
                    fill_backwards=False,
                    fill_forwards=True,
                )
                m.big_anims.append(closing)
                wave = ({}, {"ty": -12, "rot": -1.5}, {})
                for cell_meta in state.board.cells:
                    m.cards[cell_meta.id].anims.append(
                        Anim(
                            start + SOLVED_DELAY + self.geo.diagonal(cell_meta.id) * 60,
                            640,
                            frames(*wave),
                            bezier(0.3, 0, 0.3, 1),
                        )
                    )
        if app.selected != m.selected:
            m.selected = app.selected
            if app.selected:
                m.big_anims.append(self._pick_anim(app.selected, now))
        reject = (app.error, app.message, app.rejection)
        if reject != m.reject_key:
            m.reject_key = reject
            cell = app.action_card or app.selected
            if app.error and cell in m.cards:
                if app.rejection == SubmitStatus.NOT_PROVABLE:
                    m.big_anims.append(_tilt(now, 3))
                    m.cards[cell].anims.append(_tilt(now, 4))
                elif app.rejection == SubmitStatus.CONTRADICTED:
                    m.big_anims.append(_shake(now, 10))
                    m.cards[cell].anims.append(_shake(now, 6))
        if app.hint_stage != m.hint_stage:
            if app.hint_stage == 2 and app.hint_cell in m.cards:
                wiggle = [{"ty": -6, "rot": r} for r in (0, -4, 4, -3, 2, 0)]
                m.cards[app.hint_cell].anims.append(Anim(now, 700, frames(*wiggle), LINEAR))
            # the mockup's hint() clears the selection mark; a card chosen later shows it again
            m.hint_unsel = app.selected if app.hint_stage == 1 else None
            m.hint_stage = app.hint_stage

    def _pick_anim(self, cell: str, start: int) -> Anim:
        """pickUp(): the big card grows out of the board card, origin top-left."""
        x, y = self.geo.origin(cell)
        dx, dy = x - 790, y - 76
        s = self.geo.w / 380
        keys = [
            (0, {"tx": dx, "ty": dy, "sx": s, "sy": s, "opacity": 0.4}),
            (0.75, {"tx": 0, "ty": 0, "sx": 1, "sy": 1, "rot": 1.2, "opacity": 1}),
            (1, {"rot": 1, "opacity": 1}),
        ]
        return Anim(start, PICK_MS, keys, PICK_EASE)

    # --- top bar
    def _top_bar(self, app: "Preview", known: dict, settled: int) -> None:
        """.top: brand, sixteen pips, the settled count and the right-aligned actions."""
        canvas, state, now, m = self.canvas, app.state, app.now, self.motion
        sprites.blit(canvas, "ui", "brand", 40, 22)
        x = 40 + sprites.info("ui", "brand")["bw"] + 18
        mode = "Layout preview" if app.layout_only else "Demo mode" if app.demo else None
        if mode:  # .pill.mode after the brand, centred in the 40px bar
            info = sprites.info("screens", f"mode:{mode}")
            sprites.blit(canvas, "screens", f"mode:{mode}", x, 16 + (40 - info["bh"]) / 2)
            x += info["bw"] + 18
        x += 18
        empty = shapes.rounded_rect(10, 14, 2, (241, 234, 219, 46))
        for index, cell in enumerate(state.board.cells):
            px = round(x + index * 14)
            verdict = known.get(cell.id, (None,))[0]
            arrived = m.pips.get(cell.id, -(10**9))
            if verdict is None or now < arrived:
                canvas.blit(empty, (px, 29))
                continue
            colour = shapes.rounded_rect(10, 14, 2, GREEN if verdict == "INNOCENT" else RUST)
            fade = min(1.0, (now - arrived) / 400) if not motion.REDUCED else 1.0
            pop = Anim(
                arrived,
                380,
                frames({"sx": 1.8, "sy": 1.8}, {"sx": 1, "sy": 1}),
                bezier(0.2, 1.4, 0.4, 1),
            )
            t = pop.value(now) if pop.active(now) and not motion.REDUCED else {}
            if fade < 1:
                canvas.blit(empty, (px, 29))
                t = dict(t, opacity=EASE(fade))
                self._busy = True
            motion.draw(canvas, colour, 0, 0, px, 29, t, (5, 7))
        x += len(state.board.cells) * 14 - 4 + 26
        count = f"{settled} of {len(state.board.cells)} settled"
        x += text.draw(canvas, "Figtree-500", count, 14, MUTED, x, 27.5, 17)
        status = (
            "· Auto solving…"
            if app.auto
            else (
                "· Checking the verdict…" if app.pending and app.pending.kind == "verdict" else ""
            )
        )
        if status:  # .top .status: margin-left -8px after an 18px gap
            x += 10 + text.draw(canvas, "Figtree-500", status, 14, MUTED, x + 10, 27.5, 17)
        if app.backend == ReasoningStatus.BACKEND_NOT_READY:
            info = sprites.info("screens", "warn:Reasoning unavailable")
            sprites.blit(
                canvas, "screens", "warn:Reasoning unavailable", x + 18, 16 + (40 - info["bh"]) / 2
            )
        busy = app.pending is not None
        unavailable = app.backend == ReasoningStatus.BACKEND_NOT_READY
        # The mockup never greys a button; only work in progress or a missing backend fades one.
        hint = (
            ("Show next step", "next-hint", True)
            if app.hint_stage == 1
            else ("Hint", "hint", not (busy or app.auto or unavailable))
        )
        auto = (
            ("Stop", "stop", True)
            if app.auto
            else ("Auto solve", "auto", not (unavailable or (busy and app.pending.kind != "hint")))
        )
        buttons = [hint, auto, ("Restart", "restart", True), ("Load", "cases", True)]
        if app.layout_only:  # a layout preview cannot be reasoned about
            buttons = buttons[2:]
        if app.tutorial:
            label = "Skip tutorial" if app.guide_visible else "Tutorial"
            buttons.insert(0, (label, "guide", True))
        widths = [sprites.info("ui", f"btn:{label}")["bw"] for label, _, _ in buttons]
        x = 1240 - sum(widths) - 8 * (len(buttons) - 1)
        for (label, action, enabled), width in zip(buttons, widths, strict=True):
            rect = pygame.Rect(round(x), 18, round(width), 37)
            hover = enabled and rect.collidepoint(self.mouse) and not app.dialog
            fade = m.buttons.setdefault(label, Transition(0.0, 200, EASE))
            fade.set(1.0 if hover else 0.0, now)
            image, ox, oy = sprites.sprite("ui", f"btn:{label}")
            level = fade.get(now)
            if level > 0.001:  # `background .2s` toward the hover look
                image = image.copy()
                over = _faded(sprites.sprite("ui", f"btn-hover:{label}")[0], level)
                image.blit(over, (0, 0))
                self._busy |= fade.moving(now)
            if not enabled:
                image = _faded(image, 0.42)
            canvas.blit(image, (round(x) - ox, 18 - oy))
            if enabled:
                self.hits.append((rect, action, None))
            x += width + 8

    def _deck(self, state, now: int, settled: int) -> None:
        """.deckpile with the hidden-clue count, and the column and row labels."""
        canvas, m = self.canvas, self.motion
        slide = m.deck_slide
        moving = slide and not motion.REDUCED and now < slide[0] + 420
        sprites.blit(canvas, "chrome", "deckpile2" if moving else "deckpile", *DECK)
        if moving:
            keys = frames(
                {}, {"tx": slide[1], "ty": slide[2], "sx": 1.17, "sy": 1.08, "opacity": 0}
            )
            t = Anim(slide[0], 420, keys, bezier(0.5, 0, 0.4, 1)).value(now)
            image, ox, oy = sprites.sprite("chrome", "deck-back")
            motion.draw(canvas, image, ox, oy, *DECK, t, (52, 70))
            self._busy = True
        hidden = str(len(state.board.cells) - settled)
        text.draw(
            canvas, cards.YOUNG, hidden, 30, CREAM, 31, 406, 40.5, align="center", box_width=130
        )
        text.draw(
            canvas,
            "Figtree-500",
            "clues still face-down",
            13,
            MUTED,
            31,
            446.5,
            17.55,
            align="center",
            box_width=130,
        )
        geo = self.geo
        for index, letter in enumerate("ABCDE"[: geo.size]):
            x = GRID[0] + geo.ox + index * geo.sx
            text.draw(
                canvas, "Figtree-600", letter, 12, LABEL, x, 56, 14, align="center", box_width=geo.w
            )
        for row in range(geo.size):
            top = GRID[1] + geo.oy + row * geo.sy + geo.h / 2 - 10
            text.draw(canvas, "Figtree-600", str(row + 1), 12, LABEL, 174, top, 14)

    # --- cards
    def _cards(self, app: "Preview", known: dict, names: dict) -> None:
        state, now, m = app.state, app.now, self.motion
        focus = self._focused_clue(app, known)
        if m.accept and now < m.accept[1] + AFTER_FLIP:
            focus = None  # the opened card's clue is focused once verdict() selects it
        refs = set(app.references) if focus else set()
        hint = app.hint_evidence if app.hint_stage else None
        # In stage 2 the mockup selects the hinted card, which clears the evidence marks.
        hint_selected = app.hint_stage == 2 and app.selected == app.hint_cell
        evidence = set()
        if hint and not hint_selected:
            evidence = {cell for cell, (_, clue) in known.items() if clue.id in hint.clue_ids}
            evidence |= {item.cell_id for item in hint.known}
        closing = m.solved_at is not None and now >= m.solved_at + SOLVED_DELAY
        self.card_rects.clear()
        for cell in state.board.cells:
            rect = self.geo.rect(cell.id)
            cx, cy = self.geo.origin(cell.id)
            self.card_rects[cell.id] = rect
            cm = m.cards.setdefault(cell.id, CardMotion())
            classes, dim = set(), False
            if rect.collidepoint(self.mouse) and not app.dialog:
                classes.add("hover")
            if cell.id == app.selected and cell.id != self.motion.hint_unsel:
                classes.add("sel")
            if cell.id in refs:
                classes.add("ref")
            elif focus and cell.id != app.selected:
                dim = True
            if hint and not hint_selected:
                if cell.id in evidence:
                    classes.add("evidence")
                elif cell.id == app.hint_cell:
                    classes.add("target")
                else:
                    dim = True
            elif hint_selected and cell.id == app.hint_cell:
                classes.add("target")
            if closing:
                classes, dim = classes & {"hover"}, False
            variant, lift, rot = cards.resolve(classes)
            cm.lift.set(lift, now)
            cm.rot.set(rot, now)
            cm.dim.set(1.0 if dim else 0.0, now)
            if variant != cm.shadow:
                cm.shadow_from, cm.shadow, cm.shadow_at = cm.shadow, variant, now
            ribboned = variant in ("ref", "evidence", "target")
            if ribboned:
                cm.ribbon_color = "ribbon-cream" if variant == "ref" else "ribbon-gold"
            cm.ribbon.set(1.0 if ribboned else 0.0, now)

            verdict, clue = known.get(cell.id, (None, None))
            face = cards.Face(
                cell.id,
                cell.name,
                cell.occupation,
                verdict,
                wording.clue_text(clue, names) if clue else "",
                wording.tab_chip(clue) if clue else "",
                "",
                False,
                False,
                state.board.size,
            )
            override = cm.override(now)
            if override is not None and override.get("opacity", 1) <= 0.003:
                m.faces[cell.id] = face
                self.hits.append((rect, "card", cell.id))
                self._busy = True
                continue  # still in the deck, not yet dealt
            image, ox, oy = self._card_image(cell.id, face, cm, now)
            t = (
                override
                if override is not None
                else {"ty": cm.lift.get(now), "rot": cm.rot.get(now)}
            )
            # `.g.dim` eases over 350 ms: blend the plain and fully dimmed card (both cached)
            d = cm.dim.get(now)
            base = t.get("opacity", 1.0)
            if d < 0.999:
                motion.draw(
                    self.canvas,
                    image,
                    ox,
                    oy,
                    cx,
                    cy,
                    dict(t, opacity=base * (1 - d)),
                    self.geo.centre,
                )
            if d > 0.001:
                dimmed = cards.board_card(_with(face, variant=cm.shadow, dim=True))[0]
                motion.draw(
                    self.canvas, dimmed, ox, oy, cx, cy, dict(t, opacity=base * d), self.geo.centre
                )
            self._ribbon(cm, rect, t, now)
            self._badge(app, cell.id, (cx, cy), t, verdict is not None)
            if (
                override is not None
                or any(tr.moving(now) for tr in (cm.lift, cm.rot, cm.dim, cm.ribbon))
                or now - cm.shadow_at < 350
            ):
                self._busy = True
            m.faces[cell.id] = face
            self.hits.append((rect, "card", cell.id))
            if clue:
                self.hits.append((rect, "clue-marker", clue.id))

    def _card_image(self, cell: str, face: cards.Face, cm: CardMotion, now: int):
        """The card as it should look this frame: the back while it is being dealt face-down,
        the old face during the first half of a flip, the shadow cross-faded, then dimmed."""
        m = self.motion
        flipping = [a for a in cm.anims if a.frames[1][1].get("sx") == 0]
        if cell in m.dealt_open and flipping and now < flipping[0].end:
            group = {4: "chrome", 3: "board3", 5: "board5"}[self.geo.size]
            return sprites.sprite(group, "card-back")
        if m.accept and m.accept[0] == cell and now < m.accept[1] + CARD_FLIP / 2 and m.accept[2]:
            face = m.accept[2]
        shadow = _with(face, variant=cm.shadow)
        image, ox, oy = cards.board_card(shadow)
        k = (now - cm.shadow_at) / 350
        if 0 <= k < 1 and not motion.REDUCED:  # `box-shadow .35s` between the two looks
            before, _, _ = cards.board_card(_with(face, variant=cm.shadow_from))
            image = before.copy()
            image.blit(_faded(cards.board_card(shadow)[0], EASE(k)), (0, 0))
        return image, ox, oy

    def _ribbon(self, cm: CardMotion, rect: pygame.Rect, t: dict, now: int) -> None:
        """.ribbon grows from the top (`transform .35s` spring), clipped by the card's top."""
        scale = cm.ribbon.get(now)
        if scale <= 0.01:
            return
        geo = self.geo
        image, ox, oy = sprites.sprite(geo.ribbon_group, cm.ribbon_color)
        height = max(1, round(image.get_height() * scale))
        grown = image.resized((image.get_width(), height))
        x = rect.x + round(geo.ribbon[0]) - ox + round(t.get("tx", 0))
        y = rect.y + round(geo.ribbon[1]) - oy + round(t.get("ty", 0))
        top = rect.y + round(t.get("ty", 0))
        clip = max(0, top - y)
        if clip < height:
            self.canvas.blit(grown, (x, y + clip), pygame.Rect(0, clip, grown.get_width(), height))

    @staticmethod
    def _focused_clue(app: "Preview", known: dict) -> str | None:
        """The clue of the selected open card, which raises the cards it names (on the Card
        tab only; the notebook's other tabs leave the board plain)."""
        if (
            app.tab == "details"
            and app.selected in known
            and app.active_clue == known[app.selected][1].id
        ):
            return app.active_clue
        return None

    # --- inspector
    def _inspector(self, app: "Preview", known: dict, names: dict) -> None:
        state, case, now, m = app.state, app.case, app.now, self.motion
        closing = m.solved_at is not None and now >= m.solved_at + SOLVED_DELAY
        last = m.accept[0] if m.accept else None
        if state.status == BoardStatus.SOLVED and (closing or m.solved_at is None):
            thieves = sum(verdict == "CRIMINAL" for verdict, _ in known.values())
            face = BigFace(
                "tab-big:✓",
                "Case closed",
                f"{case.title} · {thieves} thieves found",
                "mock:closed|happy",
                (f"big:{len(state.board.cells)}",),
                "Every verdict was proved, none were guessed.",
                "Restart or load another case",
            )
            base = 1.0
        elif app.selected or (state.status == BoardStatus.SOLVED and last):
            face = self._card_face(app, app.selected or last, known, names)
            base = 1.0
        else:
            face = self._idle_face(app, known, names)
            base = 0.0
        self._draw_big(app, face, base, known, names)

    @staticmethod
    def _idle_face(app: "Preview", known: dict, names: dict) -> BigFace:
        state, case = app.state, app.case
        size = state.board.size
        opened = [cell for cell in state.board.cells if cell.id in known]
        listed = [names[cell.id] for cell in opened]
        who = (
            " and ".join(listed)
            if len(listed) <= 2
            else (", ".join(listed[:-1]) + " and " + listed[-1])
        )
        sentence = (
            f"{who} are face-up. Their clues are your only evidence."
            if len(listed) > 1
            else f"{who} is face-up. Its clue is your only evidence."
        )
        letters = tuple(dict.fromkeys(cell.id[0] for cell in opened))[:3]
        return BigFace(
            "tab-big:?",
            "Pick a card",
            f"{case.title} · {size} × {size}",
            "mock:idle|neutral",
            tuple(f"big:{letter}" for letter in letters),
            sentence,
            "Select a card to inspect it",
        )

    def _draw_big(self, app, face: BigFace, base: float, known: dict, names: dict) -> None:
        now, m = app.now, self.motion
        shown = face
        if m.accept and now < m.accept[1] + BIG_FLIP / 2 and m.accept[3]:
            shown = m.accept[3]  # the old face until the card is edge-on
        m.big_face = face
        m.big_anims = [a for a in m.big_anims if now < a.end or a.fill_forwards]
        t = None
        for anim in reversed(m.big_anims):
            if anim.active(now) and not motion.REDUCED:
                t = anim.value(now)
                self._busy |= now < anim.end
                break
        if app.tab != "details" and app.screen == "board":
            image, ox, oy = self._ledger_image(app, known, names)
            base, t = 1.0, None  # a ledger rests at 1°, like a picked-up card
        else:
            image, ox, oy = big_card(shown)
        swap = self._swap(app, image, ox, oy, base)
        if swap == "hidden":
            return
        if swap is not None:
            t = swap
        if t is None:
            t = {"rot": base}
        motion.draw(self.canvas, image, ox, oy, 790, 76, t, (0, 0))

    def _card_face(self, app: "Preview", cell_id: str, known: dict, names: dict) -> BigFace:
        cell = next(c for c in app.state.board.cells if c.id == cell_id)
        verdict, clue = known.get(cell.id, (None, None))
        dog = sprites.dog_key(cell.name, cell.occupation, cards.EXPRESSION[verdict])
        coat = sprites.info("dogs-226", dog).get("meta", {}).get("coat", "")
        stat = f"{cell.occupation} · {coat}" if coat else cell.occupation
        if clue:
            named = ", ".join(names[c] for c in app.controller.get_clue_cells(clue.id))
            return BigFace(
                f"tab-big-{verdict}:{cell.id}",
                cell.name,
                stat,
                dog,
                (f"big-{verdict}:{wording.chip(clue)}",),
                wording.clue_text(clue, names),
                f"Refers to {named}",
                verdict,
            )
        return BigFace(
            f"tab-big:{cell.id}",
            cell.name,
            stat,
            dog,
            ("big:?", "big:?"),
            f"Face-down. {cell.name}'s clue turns over once you prove the verdict.",
        )

    # --- slip
    def _slip(self, app: "Preview", known: dict, names: dict) -> bool:
        now, m = app.now, self.motion
        content = self._slip_content(app, known, names)
        if content != m.slip_since[0]:
            m.slip_since = (content, now)
        visible = content is not None
        if visible:
            lasting = app.screen == "closed" or content.kind == "ACCEPTED"
            visible = lasting or now - m.slip_since[1] < SLIP_MS
        if visible:
            m.slip_shown = content
        m.slip_y.set(0.0 if visible else 30.0, now)
        m.slip_o.set(1.0 if visible else 0.0, now)
        opacity = m.slip_o.get(now)
        self._busy |= m.slip_y.moving(now) or m.slip_o.moving(now)
        if m.slip_shown is None or opacity <= 0.003:
            return visible
        if m.slip_shown.kind == "GUIDE":  # the guide's thanks, drawn with the portrait
            name = f"thanks:{m.slip_shown.title}"
            image, ox, oy = sprites.sprite("screens", name)
            height = sprites.info("screens", name)["bh"]
        else:
            image, ox, oy, height = slip(m.slip_shown)
        t = {"ty": m.slip_y.get(now), "rot": -1.0, "opacity": opacity}
        motion.draw(self.canvas, image, ox, oy, 806, 612, t, (174, height / 2))
        if visible and app.speech:
            self.hits.append((pygame.Rect(806, 612, 348, round(height)), "speech", None))
        if visible and m.slip_shown.closable:
            self.hits.append((pygame.Rect(806 + 348 - 34, 616, 26, 26), "dismiss-hint", None))
        return visible

    def _slip_content(self, app: "Preview", known: dict, names: dict) -> Slip | None:
        now, m = app.now, self.motion
        if app.speech and app.screen == "closed":
            if m.solved_at is None or now >= m.solved_at + SOLVED_DELAY + ACCEPTED_SLIP_MS:
                if app.speech.line != app.case.thanks:  # e.g. progress could not be saved
                    return Slip("ACCEPTED", app.case.guide, app.speech.line)
                area = next(i for i, item in enumerate(AREAS) if item.art == app.case.art)
                return Slip("GUIDE", str(area), app.speech.line)
        elif app.speech and not app.error:  # a refused verdict's slip replaces the hint's
            evidence = app.hint_evidence
            if app.hint_stage == 2:
                if app.selected != app.hint_cell or not (evidence and evidence.move):
                    return None  # the mockup names the dog once it has selected it
                verdict = evidence.move.verdict.value.lower()
                return Slip(
                    "NOT_PROVABLE",
                    "Next step",
                    f"{names[app.hint_cell]} can be proved {verdict}.",
                    True,
                )
            if app.hint_stage == 1 and evidence:
                return Slip(
                    "NOT_PROVABLE", "Evidence", _evidence_sentence(evidence, known, names), True
                )
            body = app.hint_message or "Checking the clues…"
            return Slip("NOT_PROVABLE", "Evidence" if not app.hint_message else "Hint", body, True)
        if app.error:
            cell = app.action_card or app.selected
            name = names.get(cell, "")
            if app.rejection == SubmitStatus.NOT_PROVABLE:
                return Slip(
                    "NOT_PROVABLE",
                    "Not provable yet",
                    f"Neither verdict for {name} follows from the open cards. "
                    "Nothing was revealed.",
                )
            if app.rejection == SubmitStatus.CONTRADICTED and app.submitted:
                forced = "innocent" if app.submitted.value == "CRIMINAL" else "criminal"
                return Slip(
                    "CONTRADICTED",
                    "Contradicted",
                    f"The open cards prove {name} is {forced}. Nothing was revealed.",
                )
            if app.rejection == SubmitStatus.BACKEND_NOT_READY:
                return Slip(
                    "ERROR",
                    "Reasoning backend unavailable",
                    "The solver could not start, so no verdict can be checked. "
                    "Your board is unchanged.",
                )
            return Slip("ERROR", REFUSED.get(app.rejection, "Not checked"), app.message)
        # After an accepted verdict the slip comes once the flips end, for 1.8 s, and
        # selecting another card dismisses it, as in the mockup.
        if app.flip and app.flip[0] in known and (app.selected == app.flip[0] or m.solved_at):
            shown_at = app.flip[1] + AFTER_FLIP
            if shown_at <= now < shown_at + ACCEPTED_SLIP_MS:
                name, verdict = names[app.flip[0]], known[app.flip[0]][0]
                title = f"{name} is innocent."
                if verdict == "CRIMINAL":
                    title = f"{name} took the sausages."
                return Slip("ACCEPTED", title, "Proved by the open cards. A new clue is face-up.")
            if now < shown_at:
                self._busy = True
        return None

    # --- verdict pair
    def _verdicts(self, app: "Preview", *, hidden: bool) -> None:
        """.verdicts: shown for a selected face-down card while no slip covers them
        (`opacity .25s, transform .25s` toward translateY(8px) when off)."""
        now, m = app.now, self.motion
        show = bool(app.action_card) and not hidden and not app.auto
        if m.accept and now < m.accept[1] + AFTER_FLIP and app.selected == m.accept[0]:
            show = False  # the proved card is still turning over
        m.verdict_o.set(1.0 if show else 0.0, now)
        m.verdict_y.set(0.0 if show else 8.0, now)
        self._busy |= m.verdict_o.moving(now)
        pending = app.pending is not None and app.pending.kind == "verdict"
        if show:  # clickable as soon as it is not `.off`, even while fading in
            self.hits.append((pygame.Rect(790, 612, 380, 58), "panel", None))
            if not pending:
                self.hits.append((pygame.Rect(790, 612, 184, 54), "verdict", Verdict.INNOCENT))
                self.hits.append((pygame.Rect(986, 612, 184, 54), "verdict", Verdict.CRIMINAL))
        opacity = m.verdict_o.get(now)
        if opacity <= 0.003:
            return
        image, ox, oy = sprites.sprite("ui", "verdicts")
        t = {"ty": m.verdict_y.get(now), "opacity": opacity * (0.45 if pending else 1.0)}
        motion.draw(self.canvas, image, ox, oy, 790, 612, t, (190, 27))


_WARMED: set = set()
pixels.on_rescale(_WARMED.clear)


def _is_cached(face: cards.Face) -> bool:
    if face in _WARMED:
        return True
    _WARMED.add(face)
    return False


def _with(face: cards.Face, **changes) -> cards.Face:
    from dataclasses import replace

    return replace(face, **changes)


def _evidence_sentence(evidence, known: dict, names: dict) -> str:
    owners = [names[cell] for cell, (_, clue) in known.items() if clue.id in evidence.clue_ids]
    if evidence.full_public_evidence:
        return "All the open cards together settle one dog."
    if owners:
        who = (
            " and ".join(owners)
            if len(owners) <= 2
            else (", ".join(owners[:-1]) + " and " + owners[-1])
        )
        return f"{who} already {'says' if len(owners) == 1 else 'say'} enough to settle one dog."
    return "The open verdicts already settle one dog."


def _screen() -> Layer:
    """The opaque canvas at the current scale."""
    real = SIZE if pixels.scale() == 1 else (pixels.px(SIZE[0]), pixels.px(SIZE[1]))
    return Layer(pygame.Surface(real).convert(), SIZE)


def _faded(image: Layer, opacity: float) -> Layer:
    faded = image.copy()
    faded.fill((255, 255, 255, round(255 * opacity)), special_flags=pygame.BLEND_RGBA_MULT)
    return faded
