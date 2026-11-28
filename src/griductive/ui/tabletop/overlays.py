"""Board overlays from screens.css: Mark (button, palette, badges and the flying dot),
confirmation dialogs on a dimmed table, and the tutorial's coach marks."""

import math
from functools import lru_cache
from typing import TYPE_CHECKING

import pygame

from griductive.ui.tabletop import motion, sprites, text
from griductive.ui.tabletop.motion import SPRING, Anim, Transition, bezier, frames

if TYPE_CHECKING:
    from griductive.ui.app import Preview

MARK_BUTTON = (1182, 92)
PALETTE = (820, 150)
DIALOG = (405, 222)
NUMBERS = (
    "No",
    "One",
    "Two",
    "Three",
    "Four",
    "Five",
    "Six",
    "Seven",
    "Eight",
    "Nine",
    "Ten",
    "Eleven",
    "Twelve",
    "Thirteen",
    "Fourteen",
    "Fifteen",
    "Sixteen",
    "Seventeen",
    "Eighteen",
    "Nineteen",
    "Twenty",
)


def badge_offset(size: int, opened: bool) -> tuple[float, float, float]:
    """Where `.mk` sits on a card (right 4px, top 46px; compact cards use their own spots),
    and the scale of the 3×3 board."""
    if size == 5:
        return (47, 6, 1.0) if opened else (77, 30, 1.0)
    s = 1.3 if size == 3 else 1.0
    return 102 * s, 46 * s, s


@lru_cache(maxsize=8)
def _veil() -> pygame.Surface:
    veil = pygame.Surface((1280, 720), pygame.SRCALPHA)
    veil.fill((10, 20, 18, round(255 * 0.62)))
    return veil


@lru_cache(maxsize=8)
def _dialog_card(kind: str, body: str) -> tuple[pygame.Surface, int, int]:
    """The dialog sprite with its message (Figtree 16/24, #4A4540, from x 88, top 82)."""
    image, ox, oy = sprites.sprite("screens", f"dialog-{kind}")
    surface = image.copy()
    for index, line in enumerate(text.wrap("Figtree-500", body, 16, 352)):
        text.draw(
            surface, "Figtree-500", line, 16, (0x4A, 0x45, 0x40), ox + 88, oy + 82 + index * 24, 24
        )
    return surface, ox, oy


class OverlaysMixin:
    """Mixed into TabletopView; uses self.canvas, self.hits, self.mouse, self.motion."""

    # --- Mark
    def _mark_button(self, app: "Preview") -> None:
        """`.markbtn` beside the inspected card; hover turns it -12° and grows it 6% with a
        spring (0.25 s). A card with a mark shows its colour as a ring."""
        if (
            app.selected in (None, self.motion.hint_unsel)
            or app.layout_only
            or app.screen != "board"
        ):
            return
        now, m = app.now, self.motion
        rect = pygame.Rect(*MARK_BUTTON, 42, 42)
        spin = m.mark_spin
        spin.set(1.0 if rect.collidepoint(self.mouse) and not app.dialog else 0.0, now)
        self._busy |= spin.moving(now)
        colour = app.marks.get(app.selected)
        name = f"markbtn-has:{colour}" if colour else "markbtn"
        image, ox, oy = sprites.sprite("screens", name)
        k = spin.get(now)
        motion.draw(
            self.canvas,
            image,
            ox,
            oy,
            *MARK_BUTTON,
            {"rot": -12 * k, "sx": 1 + 0.06 * k, "sy": 1 + 0.06 * k},
            (21, 21),
        )
        self.hits.append((rect, "mark", None))

    def _palette(self, app: "Preview") -> None:
        """`.palette` pops from the pencil (0.32 s spring); choosing a colour sends a dot to
        the card, and the palette fades out (0.16 s)."""
        now, m = app.now, self.motion
        if app.mark_palette and not m.palette_open:
            m.palette_open, m.palette_at = True, now
        elif not app.mark_palette and m.palette_open:
            m.palette_open, m.palette_at = False, now
        image, ox, oy = sprites.sprite("screens", "palette")
        if m.palette_open:
            t = {}
            if now < m.palette_at + 320 and not motion.REDUCED:
                pop = Anim(
                    m.palette_at,
                    320,
                    frames({"sx": 0.3, "sy": 0.3, "opacity": 0}, {"sx": 1, "sy": 1, "opacity": 1}),
                    SPRING,
                )
                t = pop.value(now)
                self._busy = True
            motion.draw(self.canvas, image, ox, oy, *PALETTE, t, (382, -10))
            for name, (x, y, w, h) in sprites.info("screens", "palette")["meta"].items():
                rect = pygame.Rect(round(PALETTE[0] + x), round(PALETTE[1] + y), round(w), h)
                if name == "Clear":
                    self.hits.append((rect, "clear-mark", None))
                else:
                    self.hits.append((rect, "mark-color", name))
        elif now < m.palette_at + 160 and not motion.REDUCED:
            fade = 1 - (now - m.palette_at) / 160
            motion.draw(
                self.canvas,
                image,
                ox,
                oy,
                *PALETTE,
                {"opacity": fade, "sx": 0.9 + 0.1 * fade, "sy": 0.9 + 0.1 * fade},
                (198, 62),
            )
            self._busy = True

    def _mark_events(self, app: "Preview") -> None:
        """A new mark flies from its swatch to the card, then the badge pops (1.6 → 1)."""
        now, m = app.now, self.motion
        for cell, name in app.marks.items():
            if m.marks.get(cell) != name:
                meta = sprites.info("screens", "palette")["meta"].get(name)
                if meta and not motion.REDUCED:
                    x, y, w, _ = meta
                    m.flying[cell] = (now, name, (PALETTE[0] + x + w / 2, PALETTE[1] + y + 21))
        m.marks = dict(app.marks)

    def _badge(self, app: "Preview", cell: str, origin, t: dict, opened: bool) -> None:
        """`.mk` on a card, moving with the card's lift."""
        now, m = app.now, self.motion
        name = app.marks.get(cell)
        if not name:
            m.flying.pop(cell, None)
            return
        bx, by, s = badge_offset(self.geo.size, opened)
        x = origin[0] + bx + t.get("tx", 0)
        y = origin[1] + by + t.get("ty", 0)
        image, ox, oy = sprites.sprite("screens", f"mk:{name}")
        flight = m.flying.get(cell)
        if flight:
            start, _, (fx, fy) = flight
            if now < start + 520:
                self._busy = True
                return  # still in the air (drawn by _flights)
            pop = Anim(
                start + 520,
                320,
                frames({"sx": 1.6, "sy": 1.6}, {"sx": 1, "sy": 1}),
                bezier(0.2, 1.4, 0.4, 1),
            )
            if now < pop.end:
                self._busy = True
                k = pop.value(now)
                motion.draw(
                    self.canvas, image, ox, oy, x, y, {"sx": k["sx"] * s, "sy": k["sy"] * s}, (0, 0)
                )
                return
        motion.draw(self.canvas, image, ox, oy, x, y, {"sx": s, "sy": s}, (0, 0))

    def _flights(self, app: "Preview") -> None:
        """The chosen colour's dot arcs from the palette to the card's badge (0.52 s)."""
        now, m = app.now, self.motion
        for cell, (start, name, (fx, fy)) in list(m.flying.items()):
            if now >= start + 520 or cell not in self.card_rects:
                continue
            opened = cell in m.faces and m.faces[cell].verdict is not None
            bx, by, s = badge_offset(self.geo.size, opened)
            ox0, oy0 = self.geo.origin(cell)
            tx, ty = ox0 + bx + 8 * s, oy0 + by + 8 * s
            k = bezier(0.4, 0, 0.2, 1)((now - start) / 520)
            # a quadratic arc through the midpoint raised by 60px, as the mockup's keyframes
            mx, my = (fx + tx) / 2, (fy + ty) / 2 - 60
            x = (1 - k) ** 2 * fx + 2 * (1 - k) * k * mx + k**2 * tx
            y = (1 - k) ** 2 * fy + 2 * (1 - k) * k * my + k**2 * ty
            scale = (30 / 16) * (1 - k) + 1 * k
            image, ox, oy = sprites.sprite("screens", f"mk:{name}")
            motion.draw(
                self.canvas, image, ox, oy, x - 8, y - 8, {"sx": scale, "sy": scale}, (8, 8)
            )
            self._busy = True

    # --- dialogs
    def _dialog(self, app: "Preview") -> None:
        """A dialog card drops onto the dimmed table: veil 0.22 s, card from -46px at -5° to
        rest at -1° (0.44 s spring, 60 ms later). Only its buttons respond."""
        now, m = app.now, self.motion
        if app.dialog != m.dialog:
            m.dialog, m.dialog_at = app.dialog, now
        self.hits.clear()
        fade = min(1.0, (now - m.dialog_at) / 220) if not motion.REDUCED else 1.0
        veil = _veil()
        if fade < 1:
            veil.set_alpha(round(255 * fade))
            self._busy = True
        self.canvas.blit(veil, (0, 0))
        veil.set_alpha(255)
        if app.dialog == "leave":
            settled = len(app.state.known)
            count = NUMBERS[settled] if settled < len(NUMBERS) else str(settled)
            dogs = "dog is" if settled == 1 else "dogs are"
            body = f"{count} {dogs} settled. Leaving ends this session and clears your marks."
            actions = ("dismiss-dialog", "leave")
        else:
            body = (
                "The solver proves one dog at a time and shows its work in Stats. "
                "You can stop it whenever you like."
            )
            actions = ("dismiss-dialog", "start-auto")
        image, ox, oy = _dialog_card(app.dialog, body)
        t = {"rot": -1.0}
        if now < m.dialog_at + 500 and not motion.REDUCED:
            keys = [
                (0, {"ty": -46, "rot": -5, "opacity": 0}),
                (0.7, {"rot": 0.4, "opacity": 1}),
                (1, {"rot": -1, "opacity": 1}),
            ]
            t = Anim(m.dialog_at, 440, keys, SPRING, delay=60, fill_backwards=True).value(now)
            self._busy = True
        motion.draw(self.canvas, image, ox, oy, *DIALOG, t, (235, 131))
        meta = sprites.info("screens", f"dialog-{app.dialog}")["meta"]
        for key, action in zip(("no", "yes"), actions, strict=True):
            x, y, w, h = meta[key]
            self.hits.append(
                (pygame.Rect(round(DIALOG[0] + x), round(DIALOG[1] + y), round(w), h), action, None)
            )

    # --- tutorial
    def _coach(self, app: "Preview") -> None:
        """`.coach` marks for the demo tutorial; they bob 4px every 1.4 s."""
        if not (app.tutorial and app.guide_visible) or app.screen != "board":
            return
        step = app.guide_step
        if step == 0 and "A1" in self.card_rects:
            name, rect, below = "Read Alice’s card · A1", self.card_rects["A1"], True
        elif step == 1 and "B1" in self.card_rects:
            name, rect, below = "Select B1 · Ben", self.card_rects["B1"], True
        elif step == 2 and app.action_card == "B1":
            name, rect, below = "Choose Criminal", pygame.Rect(986, 612, 184, 54), False
        else:
            return
        sprite = f"coach{'-below' if below else ''}:{name}"
        info = sprites.info("screens", sprite)
        x = rect.centerx - info["bw"] / 2
        y = rect.bottom + 12 if below else rect.y - 50
        bob = (
            0.0
            if motion.REDUCED
            else -4 * (1 - math.cos(2 * math.pi * (app.now % 1400) / 1400)) / 2
        )
        image, ox, oy = sprites.sprite("screens", sprite)
        motion.draw(self.canvas, image, ox, oy, x, y, {"ty": bob}, (0, 0))
        self._busy = True


def mark_transition() -> Transition:
    return Transition(0.0, 250, SPRING)
