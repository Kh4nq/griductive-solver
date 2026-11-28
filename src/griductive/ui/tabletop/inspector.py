"""The inspected big card and the result slip under it (tabletop.css `.big`, `.slip`)."""

import math
from dataclasses import dataclass

import pygame

from griductive.ui.tabletop import pixels, shapes, sprites, text
from griductive.ui.tabletop.cards import CARD, INK, SAGE_INK, YOUNG
from griductive.ui.tabletop.pixels import Layer, cached

BIG_W, BIG_H = 380, 518
SMALL = (0x6B, 0x7D, 0x79)
SLIP_TITLE = {
    "ACCEPTED": (0x6F, 0x90, 0x78),
    "NOT_PROVABLE": (0x5E, 0x76, 0x72),
    "CONTRADICTED": (0xB5, 0x55, 0x3D),
    "ERROR": (0xB5, 0x55, 0x3D),
}


@dataclass(frozen=True)
class BigFace:
    """What the inspector card shows; `chips` are sprite names in the chips atlas."""

    tab: str
    title: str
    stat: str
    dog: str
    chips: tuple[str, ...]
    text: str
    small: str = ""
    stamp: str = ""


@cached(16)
def big_card(face: BigFace) -> tuple[Layer, int, int]:
    base, ox, oy = sprites.sprite("chrome", "big")
    surface = base.copy()
    layer = base.subsurface((ox, oy, BIG_W, BIG_H)).copy()
    sprites.blit(layer, "tabs", face.tab, 0, 0)
    # .big h2 and .big .stat (uppercase, 0.08em tracking, may wrap)
    text.draw(layer, YOUNG, face.title, 36, INK, 90, 24, 36, align="center", box_width=270)
    stat = face.stat.upper()
    for index, line in enumerate(text.wrap("Figtree-700", stat, 13, 270, tracking=1.04)):
        text.draw(
            layer,
            "Figtree-700",
            line,
            13,
            SAGE_INK,
            90,
            68 + index * 15,
            15,
            tracking=1.04,
            align="center",
            box_width=270,
        )
    # .big .art: the blob, then the 226px dog centred in 380px
    sprites.blit(layer, "chrome", "blob", 0, 108)
    sprites.blit(layer, "dogs-226", face.dog, 77, 108)
    _row(layer, face.chips)
    # .big .txt (Literata 18, line-height 1.38) and its block `small`
    lines = text.wrap("Literata-Italic-opsz18", face.text, 18, 312)
    for index, line in enumerate(lines):
        text.draw(
            layer,
            "Literata-Italic-opsz18",
            line,
            18,
            SAGE_INK,
            34,
            396 + index * 24.84,
            24.84,
            align="center",
            box_width=312,
        )
    if face.small:
        top = 396 + len(lines) * 24.84 + 8
        for index, line in enumerate(text.wrap("Figtree-500", face.small, 13, 312)):
            text.draw(
                layer,
                "Figtree-500",
                line,
                13,
                SMALL,
                34,
                top + index * 17.94,
                17.94,
                align="center",
                box_width=312,
            )
    if face.stamp:
        sprites.blit(layer, "chrome", f"stamp-{face.stamp}", 0, 0)
    shapes.clip_rounded(layer, 10)
    surface.blit(layer, (ox, oy))
    return surface, ox, oy


def _row(layer: Layer, chips: tuple[str, ...]) -> None:
    """.big .row.rule: chips centred between two 1.5px rules, 6px apart, in 332px."""
    widths = [sprites.info("chips", name)["bw"] for name in chips]
    total = sum(widths) + 6 * (len(chips) - 1)
    rule = (332 - total - 12) / 2
    line = shapes.blend(INK, CARD, 0.75)
    layer.rect(line, (24, 365, round(24 + rule) - 24, 2))
    right = 24 + rule + 6 + total + 6
    layer.rect(line, (round(right), 365, 356 - round(right), 2))
    x = 24 + rule + 6
    for name, width in zip(chips, widths, strict=True):
        sprites.blit(layer, "chips", name, x, 352)
        x += width + 6


def blit_rotated(target, surface, ox, oy, x, y, degrees, pivot=(0.0, 0.0)) -> None:
    """Draw a composed element whose origin is (x, y), rotated by CSS `rotate(degrees)`
    about `pivot` (in the element's own coordinates, like transform-origin)."""
    if not degrees:
        target.blit(surface, (round(x) - ox, round(y) - oy))
        return
    turned = pygame.transform.rotozoom(surface.surface, -degrees, 1)
    theta = math.radians(degrees)
    k = pixels.scale()
    cx, cy = surface.surface.get_width() / 2, surface.surface.get_height() / 2
    vx, vy = (ox + pivot[0]) * k - cx, (oy + pivot[1]) * k - cy
    qx = turned.get_width() / 2 + vx * math.cos(theta) - vy * math.sin(theta)
    qy = turned.get_height() / 2 + vx * math.sin(theta) + vy * math.cos(theta)
    spot = (round((x + pivot[0]) * k - qx), round((y + pivot[1]) * k - qy))
    target.surface.blit(turned, spot)


@dataclass(frozen=True)
class Slip:
    kind: str  # ACCEPTED, NOT_PROVABLE, CONTRADICTED or ERROR (title colour)
    title: str
    body: str
    closable: bool = False


SLIP_W = 348


@cached(32)
def slip(content: Slip) -> tuple[Layer, int, int, float]:
    """The slip unrotated, its origin, and its height. `.slip`: padding 12px 16px, 15px/1.4."""
    width = 316 - (24 if content.closable else 0)
    lines = text.wrap("Figtree-500", content.body, 15, width)
    base, ox, oy = sprites.sprite("ui", f"slip-{min(len(lines), 4)}")
    height = sprites.info("ui", f"slip-{min(len(lines), 4)}")["bh"]
    surface = base.copy()
    text.draw(surface, YOUNG, content.title, 17, SLIP_TITLE[content.kind], ox + 16, oy + 12, 23.8)
    for index, line in enumerate(lines[:4]):
        text.draw(surface, "Figtree-500", line, 15, INK, ox + 16, oy + 37.8 + index * 21, 21)
    if content.closable:
        text.draw(
            surface,
            "Figtree-600",
            "×",
            16,
            (0x5C, 0x66, 0x66),
            ox + SLIP_W - 34,
            oy + 13,
            16,
            align="center",
            box_width=26,
        )
    return surface, ox, oy, height
