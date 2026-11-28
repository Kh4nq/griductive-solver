"""Board cards of the Tabletop design, composed from sprites and shaped text.

Every number below comes from design/dachshund/ext/tabletop.css (the frozen mockup's
stylesheet); the comment on each block names the rule it follows.
"""

import math
from dataclasses import dataclass
from functools import lru_cache

import pygame

from griductive.ui.tabletop import shapes, sprites, text

CARD = (0xF7, 0xF2, 0xE6)
INK = (0x2B, 0x27, 0x23)
SAGE = (0x8D, 0xA2, 0x9E)
SAGE_INK = (0x4D, 0x66, 0x62)
YOUNG = "YoungSerif-Regular"
WIDTH, HEIGHT = 122, 152
EXPRESSION = {None: "neutral", "INNOCENT": "happy", "CRIMINAL": "smug"}


@dataclass(frozen=True)
class Face:
    """Everything a board card shows. Only public data: the clue appears once opened."""

    cell_id: str
    name: str
    occupation: str
    verdict: str | None = None  # "INNOCENT" | "CRIMINAL" once proved
    clue: str = ""
    chip: str = ""
    variant: str = ""  # "", "hover", "sel", "ref", "evidence", "target"
    dim: bool = False
    ribbon: bool = True  # False when the view animates the ribbon on its own
    size: int = 4  # board size: 3 (the 4×4 card scaled by 1.3), 4, or 5 (compact card)


# Order of the highlight rules in tabletop.css; with equal specificity the later rule wins.
_SHADOW_ORDER = ("hover", "sel", "ref", "evidence", "target")
_LIFT = {"hover": -6, "sel": -6, "ref": -8, "evidence": -8}


def resolve(classes: set[str]) -> tuple[str, int, float]:
    """Shadow sprite, vertical lift and rotation for a card's classes, as the CSS cascade
    resolves them (e.g. a selected card that its own clue names is drawn as `ref`)."""
    variant = next((name for name in reversed(_SHADOW_ORDER) if name in classes), "")
    lifted = [name for name in ("hover", "sel", "ref", "evidence") if name in classes]
    last = lifted[-1] if lifted else ""
    return variant, _LIFT.get(last, 0), -0.6 if last == "hover" else 0.0


def _normal_line(name: str, size: float) -> int:
    """CSS `line-height: normal`: rounded ascent plus rounded descent (no line gap here)."""
    face = text.face(name)
    return math.floor(face.ascent * size + 0.5) + math.floor(face.descent * size + 0.5)


# Per board size: scale, sprite groups (card bases, tabs, chips) and dog sizes (closed, open).
_STANDARD = {
    4: (1.0, "chrome", "tabs", "chips", (84, 50)),
    3: (1.3, "board3", "board3", "board3", (109, 65)),
}


def card_size(size: int) -> tuple[float, float]:
    """The card box: .g (122×152), the 3×3 slot scaled by 1.3, or .g.c5 (96×120)."""
    if size == 5:
        return 96.0, 120.0
    s = _STANDARD[size][0]
    return 122 * s, 152 * s


@lru_cache(maxsize=512)
def board_card(face: Face) -> tuple[pygame.Surface, int, int]:
    """The composed card with its shadow, and the card origin inside the surface."""
    if face.size == 5:
        return _compact(face)
    return _standard(face)


def _base(group: str, prefix: str, face: Face, w: float, h: float):
    base, ox, oy = sprites.sprite(group, prefix + (f"-{face.variant}" if face.variant else ""))
    surface = base.copy()
    # Draw on the card's own face (cream plus the inset edge) so text edges blend into it.
    layer = base.subsurface((ox, oy, math.ceil(w), math.ceil(h))).copy()
    return surface, layer, ox, oy


def _finish(face: Face, surface, layer, ox, oy, radius: float):
    shapes.clip_rounded(layer, radius)
    surface.blit(layer, (ox, oy))
    if face.dim:
        # .g.dim: opacity .68, saturate(.55) brightness(.92)
        surface = shapes.dimmed(surface, 0.55, 0.92, 0.68)
    return surface, ox, oy


def _standard(face: Face) -> tuple[pygame.Surface, int, int]:
    """.g as in tabletop.css; on the 3×3 board the mockup scales the whole card by 1.3, so
    every length is scaled and lines break where they break at 1×."""
    s, group, tabs, chips, (closed_dog, open_dog) = _STANDARD[face.size]
    w, h = card_size(face.size)
    surface, layer, ox, oy = _base(group, "card", face, w, h)
    opened = face.verdict is not None

    # .tab with its coordinate and ring (sprite); .g.open .tab .tchip is drawn here
    tab = f"tab-open-{face.verdict}:{face.cell_id}" if opened else f"tab:{face.cell_id}"
    sprites.blit(layer, tabs, tab, 0, 0)
    if opened and face.chip:
        width = sprites.info(chips, f"tchip:{face.chip}")["bw"]
        sprites.blit(layer, chips, f"tchip:{face.chip}", 22 * s - width / 2, 34.2 * s)

    # .g .nm and .g .job
    text.draw(
        layer,
        YOUNG,
        face.name,
        15 * s,
        INK,
        40 * s,
        7 * s,
        16.5 * s,
        align="center",
        box_width=76 * s,
    )
    text.draw(
        layer,
        "Figtree-600",
        face.occupation.upper(),
        12 * s,
        SAGE_INK,
        40 * s,
        25 * s,
        _normal_line("Figtree-600", 12) * s,
        tracking=0.72 * s,
        align="center",
        box_width=76 * s,
    )

    # .g .pic (84px) or .g.open .pic (50px), centred
    size = open_dog if opened else closed_dog
    key = sprites.dog_key(face.name, face.occupation, EXPRESSION[face.verdict])
    sprites.blit(layer, f"dogs-{size}", key, round(61 * s - size / 2), 40 * s)

    if opened:
        # .g.open .clue: Literata italic 12px, line-height 1.22, centred in 106px
        for index, line in enumerate(text.wrap("Literata-Italic-opsz12", face.clue, 12, 106)):
            text.draw(
                layer,
                "Literata-Italic-opsz12",
                line,
                12 * s,
                SAGE_INK,
                8 * s,
                (93 + index * 14.64) * s,
                14.64 * s,
                align="center",
                box_width=106 * s,
            )
    else:
        # .g .foot.rule: two 1.5px ink rules at 75% around the 18px "?" chip
        line = shapes.blend(INK, CARD, 0.75)
        for x in (10, 76):
            pygame.draw.rect(layer, line, (round(x * s), round(134.25 * s), round(36 * s), 2))
        sprites.blit(layer, chips, "foot:?", 52 * s, 126 * s)

    if face.ribbon and face.variant in ("ref", "evidence", "target"):
        # .ribbon at right 10px, top -2px, clipped by the card
        name = "ribbon-cream" if face.variant == "ref" else "ribbon-gold"
        sprites.blit(layer, group, name, 98 * s, -2 * s)
    return _finish(face, surface, layer, ox, oy, 10 * s)


def _compact(face: Face) -> tuple[pygame.Surface, int, int]:
    """.g.c5 from screens.css: the 96×120 card of the 5×5 board."""
    surface, layer, ox, oy = _base("chrome", "card5", face, 96, 120)
    opened = face.verdict is not None
    tab = f"tab5-open-{face.verdict}:{face.cell_id}" if opened else f"tab5:{face.cell_id}"
    sprites.blit(layer, "tabs", tab, 0, 0)
    key = sprites.dog_key(face.name, face.occupation, EXPRESSION[face.verdict])
    name_line = 13 * 1.1
    if opened:
        if face.chip:
            # .g.c5.open .tab .tchip: under the coordinate (padding 4 + two 12.075px lines + 2)
            width = sprites.info("chips", f"tchip5:{face.chip}")["bw"]
            sprites.blit(layer, "chips", f"tchip5:{face.chip}", 17 - width / 2, 30.15)
        sprites.blit(layer, "dogs-28", key, 65, 3)
        text.draw(layer, YOUNG, face.name, 13, INK, 31, 6, name_line)
        text.draw(
            layer,
            "Figtree-600",
            face.occupation,
            12,
            SAGE_INK,
            6,
            47,
            _normal_line("Figtree-600", 12),
        )
        lines = clamp(face.clue)
        for index, line in enumerate(lines):
            more = line == READ_FULL
            text.draw(
                layer,
                "Figtree-700" if more else "Literata-Italic-opsz12",
                line,
                12,
                SAGE_INK,
                6,
                62 + index * 13.92,
                13.92,
            )
    else:
        sprites.blit(layer, "dogs-62", key, 17, 22)
        text.draw(layer, YOUNG, face.name, 13, INK, 31, 5, name_line)
        text.draw(
            layer,
            "Figtree-600",
            face.occupation,
            12,
            SAGE_INK,
            4,
            86,
            _normal_line("Figtree-600", 12),
            align="center",
            box_width=88,
        )
        line = shapes.blend(INK, CARD, 0.75)
        for x in (8, 61):
            pygame.draw.rect(layer, line, (x, 108, 27, 2))
        sprites.blit(layer, "chips", "foot5:?", 41, 102)
    if face.ribbon and face.variant in ("ref", "evidence", "target"):
        name = "ribbon-cream" if face.variant == "ref" else "ribbon-gold"
        sprites.blit(layer, "board5", name, 79, -2)
    return _finish(face, surface, layer, ox, oy, 8)


READ_FULL = "Read full clue"


def clamp(clue: str, width: float = 85, lines: int = 4) -> list[str]:
    """A 5×5 clue longer than four lines keeps three, ends with an ellipsis and offers the
    full text in the inspector (screens.html `clampClue`)."""
    wrapped = text.wrap("Literata-Italic-opsz12", clue, 12, width)
    if len(wrapped) <= lines:
        return wrapped
    words = clue.split(" ")
    for n in range(len(words) - 1, 0, -1):
        kept = text.wrap("Literata-Italic-opsz12", " ".join(words[:n]) + "…", 12, width)
        if len(kept) <= lines - 1:
            return [*kept, READ_FULL]
    return [*wrapped[: lines - 1], READ_FULL]
