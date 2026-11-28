"""Title, How to play, case list and opening, as approved in design/dachshund/screens.html.

Each screen plays the entrance of its approved frame when it appears: cards dealt from the
lower left (help, cases), the guide's card sliding in (opening), copy fading up.
"""

from typing import TYPE_CHECKING

import pygame

from griductive.ui.cases import AREAS, CASES
from griductive.ui.tabletop import motion, sprites, text
from griductive.ui.tabletop.cards import YOUNG
from griductive.ui.tabletop.motion import EASE, OUT, Anim, Transition, bezier, frames

if TYPE_CHECKING:
    from griductive.ui.app import Preview

CREAM = (0xF1, 0xEA, 0xDB)
MUTED = (0xC8, 0xD3, 0xCE)
GOLD = (0xE3, 0xC2, 0x7A)
DEALT = bezier(0.2, 0.9, 0.25, 1.05)
HELP_CARDS = ((96, 166, -2.0), (476, 156, 0.0), (856, 166, 2.0))  # left, top, resting angle
CASE_ROT = (-1.5, 0.5, 1.5)
COPY = (520, 150)


def _rise(start: int, delay: float, now: int, distance=10.0, axis="ty", duration=420) -> dict:
    """Fade in while moving `distance` px (the approved frames' copy entrance)."""
    anim = Anim(
        start,
        duration,
        frames({axis: distance, "opacity": 0}, {axis: 0, "opacity": 1}),
        OUT,
        delay=delay,
        fill_backwards=True,
    )
    return anim.value(now) if now < anim.end and not motion.REDUCED else {}


def _dealt(start: int, delay: float, now: int, left: float, top: float, angle: float) -> dict:
    """A card dealt from the lower left: from (-left-60, 520-top) at -14° and half size."""
    keys = [
        (0, {"tx": -left - 60, "ty": 520 - top, "rot": -14, "sx": 0.5, "sy": 0.5, "opacity": 0}),
        (0.2, {"opacity": 1}),
        (0.8, {"rot": angle, "sx": 1.02, "sy": 1.02}),
        (1, {"rot": angle, "sx": 1, "sy": 1, "opacity": 1}),
    ]
    anim = Anim(start, 640, keys, DEALT, delay=delay, fill_backwards=True)
    return anim.value(now) if now < anim.end and not motion.REDUCED else {"rot": angle}


class ScreensMixin:
    """Mixed into TabletopView; uses self.canvas, self.hits, self.mouse."""

    def _scene_start(self, app: "Preview") -> int:
        return self._scene_since

    def _hover(self, key: str, rect: pygame.Rect, app: "Preview", duration=200, easing=EASE):
        fade = self._hovers.setdefault(key, Transition(0.0, duration, easing))
        fade.set(1.0 if rect.collidepoint(self.mouse) and not app.dialog else 0.0, app.now)
        self._busy |= fade.moving(app.now)
        return fade.get(app.now)

    def _pill(
        self, app, name: str, hover_name: str, x: float, y: float, action, value=None, t=None
    ):
        image, ox, oy = sprites.sprite("screens", name)
        info = sprites.info("screens", name)
        rect = pygame.Rect(round(x), round(y), round(info["bw"]), round(info["bh"]))
        level = self._hover(name + f"@{rect.x},{rect.y}", rect, app)
        t = dict(t or {})
        motion.draw(self.canvas, image, ox, oy, x, y, dict(t, opacity=t.get("opacity", 1)), (0, 0))
        if level > 0.001:
            over, _, _ = sprites.sprite("screens", hover_name)
            motion.draw(
                self.canvas,
                over,
                ox,
                oy,
                x,
                y,
                dict(t, opacity=t.get("opacity", 1) * level),
                (0, 0),
            )
        self.hits.append((rect, action, value))
        return rect

    # --- title (dir-2) with hover on the chips and Deal
    def _tabletop_title(self, app: "Preview") -> None:
        canvas, now = self.canvas, app.now
        if not self._preloaded:  # once, while the title is on screen
            sprites.preload()
            self._preloaded = True
        canvas.blit(sprites.felt(), (0, 0))
        sprites.blit(canvas, "ui", "title-deck", 140, 170)
        sprites.blit(canvas, "ui", "title-text", *COPY)
        meta = sprites.info("ui", f"title-copy-{app.title_area}")["meta"]
        for index, (x, y, w, h) in enumerate(meta["chips"]):
            rect = pygame.Rect(round(COPY[0] + x), round(COPY[1] + y), round(w), round(h))
            on = index == app.title_area
            # .case:hover lifts 2px and lights the border (transition .2s)
            level = self._hover(f"chip{index}", rect, app)
            state = "on" if on else "off"
            image, ox, oy = sprites.sprite("ui", f"title-chip:{index}:{state}")
            motion.draw(canvas, image, ox, oy, COPY[0] + x, COPY[1] + y, {"ty": -2 * level}, (0, 0))
            if level > 0.001:
                over, _, _ = sprites.sprite(
                    "ui", f"title-chip:{index}:{'on-hover' if on else 'hover'}"
                )
                motion.draw(
                    canvas,
                    over,
                    ox,
                    oy,
                    COPY[0] + x,
                    COPY[1] + y,
                    {"ty": -2 * level, "opacity": level},
                    (0, 0),
                )
            self.hits.append((rect, "pick-area", index))
        x, y, w, h = meta["deal"]
        rect = pygame.Rect(round(COPY[0] + x), round(COPY[1] + y), round(w), round(h))
        lift = self._hover("deal", rect, app, 150)
        t = {"ty": -2 * lift}
        if app.title_area != self._title_area:  # the Deal button follows the chip
            self._title_area, self._title_pulse = app.title_area, now
        if now < self._title_pulse + 300 and not motion.REDUCED:
            pulse = Anim(
                self._title_pulse,
                300,
                frames({"sx": 0.96, "sy": 0.96}, {"sx": 1.03, "sy": 1.03}, {}),
                bezier(0.2, 1.3, 0.4, 1),
            ).value(now)
            t.update(pulse)
            self._busy = True
        image, ox, oy = sprites.sprite("ui", f"title-deal:{app.title_area}")
        motion.draw(canvas, image, ox, oy, COPY[0] + x, COPY[1] + y, t, (w / 2, h / 2))
        self.hits.append((rect, "area", app.title_area))
        sprites.blit(canvas, "ui", "howto", 520, 590)
        info = sprites.info("ui", "howto")
        self.hits.append(
            (pygame.Rect(520, 590, round(info["bw"]), round(info["bh"])), "help", None)
        )

    # --- How to play
    def _help_screen(self, app: "Preview") -> None:
        canvas, now, start = self.canvas, app.now, self._scene_since
        canvas.blit(sprites.felt(), (0, 0))
        for index, name in enumerate(("help-head", "help-sub")):
            image, ox, oy = sprites.sprite("screens", name)
            spot = (70, 44) if index == 0 else (72, 112)
            motion.draw(canvas, image, ox, oy, *spot, _rise(start, index * 60, now), (0, 0))
        for index, (left, top, angle) in enumerate(HELP_CARDS):
            image, ox, oy = sprites.sprite("screens", f"help-card:{index}")
            t = _dealt(start, 120 + index * 110, now, left, top, angle)
            motion.draw(canvas, image, ox, oy, left, top, t, (165, 226))
        info = sprites.info("screens", "help-foot")
        image, ox, oy = sprites.sprite("screens", "help-foot")
        y = 720 - 34 - info["bh"]
        rise = _rise(start, 120, now)
        motion.draw(canvas, image, ox, oy, 90, y, rise, (0, 0))
        for key, label, gold, action, value in (
            ("back", "Back", False, "title", None),
            ("play", "Play", True, "area", app.title_area),
        ):
            bx, by, bw, bh = info["meta"][key]
            rect = pygame.Rect(round(90 + bx), round(y + by), round(bw), round(bh))
            level = self._hover(f"help-{key}", rect, app)
            if level > 0.001:
                hover = f"pill{'-gold' if gold else ''}-hover:{label}"
                over, hox, hoy = sprites.sprite("screens", hover)
                motion.draw(canvas, over, hox, hoy, rect.x, rect.y, {"opacity": level}, (0, 0))
            self.hits.append((rect, action, value))
        self._busy |= now < start + 1200

    # --- case list for the chosen area
    def _case_list(self, app: "Preview") -> None:
        canvas, now, start = self.canvas, app.now, self._scene_since
        canvas.blit(sprites.felt(), (0, 0))
        area = AREAS.index(app.area) if app.area in AREAS else 0
        self._pill(
            app,
            "pill:All areas",
            "pill-hover:All areas",
            40,
            24,
            "areas",
            None,
            _rise(start, 0, now),
        )
        mode = "Demo mode" if app.demo else "Normal mode"
        info = sprites.info("screens", f"mode:{mode}")
        sprites.blit(canvas, "screens", f"mode:{mode}", 1240 - info["bw"], 30)
        for index, (name, spot) in enumerate(
            ((f"cases-head:{area}", (70, 78)), (f"cases-sub:{area}", (72, 146)))
        ):
            image, ox, oy = sprites.sprite("screens", name)
            motion.draw(canvas, image, ox, oy, *spot, _rise(start, 60 + index * 60, now), (0, 0))
        choices = [(i, case) for i, case in enumerate(CASES) if case.art == AREAS[area].art]
        first_open = True
        for slot, (index, case) in enumerate(choices):
            x = 490 if len(choices) == 1 else 136 + slot * 354
            angle = CASE_ROT[slot]
            if case.is_layout_preview(app.demo):
                status = "Preview"
            elif app.demo:
                status = "Demo"
            else:
                status = "Solved" if case.id in app.completed_cases else "Unsolved"
            rect = pygame.Rect(x, 214, 300, 430)
            # .cc:hover lifts the card 8px (transition .35s)
            lift = self._hover(f"case{index}", rect, app, 350, OUT)
            t = _dealt(start, 120 + slot * 110, now, x, 214, angle)
            if "tx" not in t:
                t = {"rot": angle, "ty": -8 * lift}
            image, ox, oy = sprites.sprite("screens", f"case:{case.id}:{status}")
            motion.draw(canvas, image, ox, oy, x, 214, t, (150, 215))
            self.hits.append((rect, "case", index))
            if status == "Solved":
                label, gold = "Play again", False
            else:
                label, gold = "Deal this case", first_open and status != "Preview"
                first_open = False
            name = f"pill{'-gold' if gold else ''}:{label}"
            binfo = sprites.info("screens", name)
            self._pill(
                app,
                name,
                f"pill{'-gold' if gold else ''}-hover:{label}",
                x + (300 - binfo["bw"]) / 2,
                668,
                "case",
                index,
                _rise(start, 180 + slot * 60, now),
            )
        if app.message:
            text.draw(canvas, "Figtree-600", app.message, 15, (0xE7, 0xA0, 0x8E), 70, 196, 20)
        self._busy |= now < start + 1300

    # --- the guide's opening words
    def _opening_screen(self, app: "Preview") -> None:
        canvas, now, start = self.canvas, app.now, self._scene_since
        canvas.blit(sprites.felt(), (0, 0))
        case, speech = app.case, app.speech
        area = next(i for i, a in enumerate(AREAS) if a.art == case.art)
        choices = [c for c in CASES if c.art == case.art]
        self._pill(app, "pill:Back to cases", "pill-hover:Back to cases", 40, 24, "cases")
        sprites.blit(canvas, "screens", "opening-backs", 140, 170)
        image, ox, oy = sprites.sprite("screens", f"guide:{case.id}")
        keys = [(0, {"tx": -420, "ty": 60, "rot": -18}), (0.8, {"rot": -3}), (1, {"rot": -4})]
        slide = Anim(start, 700, keys, bezier(0.2, 0.9, 0.3, 1))
        t = slide.value(now) if now < slide.end and not motion.REDUCED else {"rot": -4}
        motion.draw(canvas, image, ox, oy, 132, 164, t, (0, 0))
        # .copy: where-line with the mode tag, title, typed speech, dots and buttons
        mode = "Layout preview" if app.layout_only else "Demo mode" if app.demo else "Normal mode"
        size = case.size
        where = (
            f"{AREAS[area].title} · case {choices.index(case) + 1} of {len(choices)} · "
            f"{size} × {size}"
        )
        pill = sprites.info("screens", f"mode:{mode}")
        row = max(18, pill["bh"])
        items = []
        top = 118
        items.append(("where", top, row))
        top += row + 14
        items.append(("title", top, 65.28))
        top += 65.28 + 26
        line = speech.line if speech else ""
        shown = line[: speech.count(now)] if speech else ""
        done = speech is not None and speech.count(now) >= len(line)
        body = f"“{shown}{'”' if done else ''}"
        lines = text.wrap("Literata-Italic-opsz24", body, 24, 600)
        height = max(136, len(lines) * 35.52)
        items.append(("speech", top, height))
        top += height + 18
        items.append(("dots", top, 4))
        top += 4 + 26
        items.append(("buttons", top, 50))
        for order, (kind, y, _) in enumerate(items):
            t = _rise(start, 250 + order * 70, now, 24, "tx", 460)
            dx, alpha = t.get("tx", 0), t.get("opacity", 1)
            if alpha <= 0.003 and kind != "buttons":  # buttons stay clickable while fading in
                continue
            if kind == "where":
                width = text.draw(
                    canvas, "Figtree-600", where, 15, MUTED, 520 + dx, y + (row - 18) / 2, 18
                )
                sprites.blit(
                    canvas,
                    "screens",
                    f"mode:{mode}",
                    520 + dx + width + 10,
                    y + (row - pill["bh"]) / 2,
                )
            elif kind == "title":
                text.draw(canvas, YOUNG, case.title, 64, CREAM, 520 + dx, y, 65.28)
            elif kind == "speech":
                end = 0.0
                for index, part in enumerate(lines):
                    end = text.draw(
                        canvas,
                        "Literata-Italic-opsz24",
                        part,
                        24,
                        CREAM,
                        520 + dx,
                        y + index * 35.52,
                        35.52,
                    )
                if (now // 500) % 2 == 0:  # .caret blinks once a second
                    caret_y = y + (len(lines) - 1) * 35.52 + 8
                    pygame.draw.rect(
                        canvas, GOLD, (round(520 + dx + end + 3), round(caret_y), 2, 24)
                    )
                self._busy = True
            elif kind == "dots":
                count = len(speech.lines) if speech else 1
                for index in range(count):
                    on = speech is not None and index <= speech.index
                    colour = GOLD if on else (241, 234, 219, 64)
                    dot = pygame.Surface((22, 4), pygame.SRCALPHA)
                    pygame.draw.rect(dot, colour, dot.get_rect(), border_radius=2)
                    canvas.blit(dot, (round(520 + dx + index * 28), round(y)))
            else:
                last = speech is None or (speech.index + 1 == len(speech.lines) and done)
                label = "Open the board" if last else "Continue"
                rect = self._pill(
                    app,
                    f"speech-gold:{label}",
                    f"speech-gold-hover:{label}",
                    520 + dx,
                    y,
                    "speech",
                    None,
                    {"opacity": alpha},
                )
                self._pill(
                    app,
                    "speech:Skip opening",
                    "speech-hover:Skip opening",
                    rect.right + 10,
                    y,
                    "board",
                    None,
                    {"opacity": alpha},
                )
        self._busy |= now < start + 1200
