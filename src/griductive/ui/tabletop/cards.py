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


@lru_cache(maxsize=256)
def board_card(face: Face) -> tuple[pygame.Surface, int, int]:
    """The composed card with its shadow, and the card origin inside the surface."""
    base, ox, oy = sprites.sprite("chrome", "card" + (f"-{face.variant}" if face.variant else ""))
    surface = base.copy()
    # Draw on the card's own face (cream plus the inset edge) so text edges blend into it.
    layer = base.subsurface((ox, oy, WIDTH, HEIGHT)).copy()
    opened = face.verdict is not None

    # .tab with its coordinate and ring (sprite); .g.open .tab .tchip is drawn here
    tab = f"tab-open-{face.verdict}:{face.cell_id}" if opened else f"tab:{face.cell_id}"
    sprites.blit(layer, "tabs", tab, 0, 0)
    if opened and face.chip:
        _tab_chip(layer, face.chip)

    # .g .nm and .g .job
    text.draw(layer, YOUNG, face.name, 15, INK, 40, 7, 16.5, align="center", box_width=76)
    text.draw(
        layer,
        "Figtree-600",
        face.occupation.upper(),
        12,
        SAGE_INK,
        40,
        25,
        _normal_line("Figtree-600", 12),
        tracking=0.72,
        align="center",
        box_width=76,
    )

    # .g .pic (84px) or .g.open .pic (50px), centred
    size = 50 if opened else 84
    key = sprites.dog_key(face.name, face.occupation, EXPRESSION[face.verdict])
    sprites.blit(layer, f"dogs-{size}", key, 61 - size // 2, 40)

    if opened:
        # .g.open .clue: Literata italic 12px, line-height 1.22, centred in 106px
        for index, line in enumerate(text.wrap("Literata-Italic-opsz12", face.clue, 12, 106)):
            text.draw(
                layer,
                "Literata-Italic-opsz12",
                line,
                12,
                SAGE_INK,
                8,
                93 + index * 14.64,
                14.64,
                align="center",
                box_width=106,
            )
    else:
        _foot(layer)

    if face.variant in ("ref", "evidence", "target"):
        # .ribbon at right 10px, top -2px, clipped by the card
        sprites.blit(
            layer, "chrome", "ribbon-cream" if face.variant == "ref" else "ribbon-gold", 98, -2
        )

    shapes.clip_rounded(layer, 10)
    surface.blit(layer, (ox, oy))
    if face.dim:
        # .g.dim: opacity .68, saturate(.55) brightness(.92)
        surface = shapes.dimmed(surface, 0.55, 0.92, 0.68)
    return surface, ox, oy


def _foot(layer: pygame.Surface) -> None:
    """.g .foot.rule: two 1.5px ink rules at 75% around the 18px "?" chip."""
    line = shapes.blend(INK, CARD, 0.75)
    for x in (10, 76):
        pygame.draw.rect(layer, line, (x, 134, 36, 2))
    layer.blit(shapes.rounded_rect(18, 18, 4, SAGE), (52, 126))
    text.draw(layer, "Figtree-700", "?", 12, CARD, 52, 129, 12, align="center", box_width=18)


def _tab_chip(layer: pygame.Surface, value: str) -> None:
    """.g.open .tab .tchip: 11px, padding 2px 3px, rgba(0,0,0,.18), centred under the coordinate."""
    width = text.face("Figtree-700").width(value, 11)
    left = 22 - (width + 6) / 2
    x0, x1 = round(left), round(left + width + 6)
    layer.blit(shapes.rounded_rect(x1 - x0, 16, 3, (0, 0, 0, 46)), (x0, 34))
    text.draw(layer, "Figtree-700", value, 11, CARD, left + 3, 36.2, 11.55)
