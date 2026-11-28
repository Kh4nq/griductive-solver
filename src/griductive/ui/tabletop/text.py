"""Text shaping and rendering that matches the browser mockup.

Chrome shapes text with HarfBuzz (GPOS kerning, default ligatures) and places glyphs at
quarter-pixel positions. Pygame's FreeType does neither, so each bundled font ships a
shaping table (see design/dachshund/tools/build_fonts.py): exact advances, kerning pairs
and ligatures mapped to private-use code points. Glyphs are drawn at SUPERSAMPLE times the
size at their rounded sub-pixel position and the line is scaled down once.
"""

import json
import math
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import pygame
import pygame.freetype

from griductive.ui.tabletop import pixels
from griductive.ui.tabletop.pixels import Layer

FONTS = Path(__file__).resolve().parents[1] / "fonts"
SUPERSAMPLE = 4


class Face:
    """One static font instance with its shaping table."""

    def __init__(self, name: str):
        data = json.loads((FONTS / f"{name}.json").read_text(encoding="utf-8"))
        self.name = name
        self.path = FONTS / f"{name}.ttf"
        self.upm: int = data["upm"]
        self.ascent: float = data["ascent"] / self.upm
        self.descent: float = data["descent"] / self.upm
        self.advance: dict[str, int] = data["advance"]
        self.kern: dict[str, int] = data["kern"]
        self.ligatures: list[tuple[str, str]] = [tuple(pair) for pair in data["ligatures"]]
        self._fonts: dict[int, pygame.freetype.Font] = {}

    def font(self, size: float) -> pygame.freetype.Font:
        scaled = round(size * SUPERSAMPLE)
        if scaled not in self._fonts:
            if not pygame.freetype.get_init():
                pygame.freetype.init()
            font = pygame.freetype.Font(self.path, scaled)
            font.origin = True
            font.kerning = False
            font.antialiased = True
            self._fonts[scaled] = font
        return self._fonts[scaled]

    def glyphs(self, text: str, *, ligatures: bool = True) -> list[str]:
        """Characters after default ligature substitution (longest rule first)."""
        out, index = [], 0
        while index < len(text):
            if ligatures:
                for sequence, code in self.ligatures:
                    if text.startswith(sequence, index):
                        out.append(code)
                        index += len(sequence)
                        break
                else:
                    out.append(text[index])
                    index += 1
            else:
                out.append(text[index])
                index += 1
        return out

    def layout(self, text: str, size: float, tracking: float = 0.0) -> tuple[list, float]:
        """Glyph positions in px and the advance width, as Chrome lays out one line.

        Chrome turns optional ligatures off when letter-spacing is set and adds the spacing
        after every character, the last one included.
        """
        scale = size / self.upm
        placed, x, previous = [], 0.0, None
        for char in self.glyphs(text, ligatures=not tracking):
            if previous is not None:
                x += self.kern.get(previous + char, 0) * scale
            placed.append((char, x))
            x += self.advance.get(char, self.upm // 2) * scale + tracking
            previous = char
        return placed, x

    def width(self, text: str, size: float, tracking: float = 0.0) -> float:
        return self.layout(text, size, tracking)[1]


@lru_cache(maxsize=16)
def face(name: str) -> Face:
    return Face(name)


@dataclass(frozen=True)
class Line:
    """A rendered line: draw `surface` at (x + left, baseline - ascent_px)."""

    surface: pygame.Surface
    width: float
    left: int
    ascent_px: int


@lru_cache(maxsize=4096)
def render(
    name: str, text: str, size: float, color: tuple, tracking: float = 0.0, phase: float = 0.0
) -> Line:
    """Render one line whose origin sits `phase` px (a multiple of 1/4) right of a pixel."""
    shaped = face(name)
    placed, width = shaped.layout(text, size, tracking)
    k = SUPERSAMPLE
    pad = 2
    ascent = int(shaped.ascent * size) + pad
    height = ascent + int(shaped.descent * size) + 2 * pad
    canvas = pygame.Surface(((int(width) + 2 * pad + 2) * k, height * k), pygame.SRCALPHA)
    # Transparent pixels carry the text colour so scaling does not darken the edges.
    canvas.fill((*color[:3], 0))
    font = shaped.font(size)
    for char, x in placed:
        if char.strip():
            font.render_to(canvas, (round((x + pad + phase) * k), ascent * k), char, color)
    surface = pygame.transform.smoothscale(canvas, (canvas.get_width() // k, height))
    return Line(surface, width, -pad, ascent)


def baseline_y(shaped: Face, size: float, top: float, line_height: float) -> int:
    """Blink: the line top snaps to the nearest pixel, half-leading floors, and ascent and
    descent are rounded separately."""
    ascent = math.floor(shaped.ascent * size + 0.5)
    descent = math.floor(shaped.descent * size + 0.5)
    return math.floor(top + 0.5) + math.floor((line_height - ascent - descent) / 2) + ascent


def draw(
    target: Layer,
    name: str,
    text: str,
    size: float,
    color: tuple,
    x: float,
    top: float,
    line_height: float,
    *,
    tracking: float = 0.0,
    align: str = "left",
    box_width: float = 0.0,
) -> float:
    """Draw one line like a CSS inline box: `top` is the line box top. Returns the width.
    Layout happens in design units; the glyphs are rendered at the window's resolution."""
    shaped = face(name)
    width = shaped.width(text, size, tracking)
    if align == "center":
        x += (box_width - width) / 2
    elif align == "right":
        x += box_width - width
    k = pixels.scale()
    # Chrome lays out in device pixels, so the line snaps to the window's pixel grid
    baseline = baseline_y(shaped, size * k, top * k, line_height * k)
    left = x * k
    whole = int(left // 1)
    phase = round((left - whole) * SUPERSAMPLE) / SUPERSAMPLE
    if phase >= 1:
        whole, phase = whole + 1, 0.0
    line = render(name, text, size * k, color, tracking * k, phase)
    target.surface.blit(line.surface, (whole + line.left, baseline - line.ascent_px))
    return width


def wrap(name: str, text: str, size: float, width: float, tracking: float = 0.0) -> list[str]:
    """Greedy line breaking at spaces, like the browser for these short texts."""
    shaped = face(name)
    lines, current = [], ""
    for word in text.split(" "):
        candidate = f"{current} {word}" if current else word
        if current and shaped.width(candidate, size, tracking) > width + 0.01:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines


def line_top(name: str, size: float, line_height: float, baseline: int) -> float:
    """The line-box top that puts the baseline at `baseline` (for baseline-aligned flex)."""
    shaped = face(name)
    ascent = math.floor(shaped.ascent * size + 0.5)
    descent = math.floor(shaped.descent * size + 0.5)
    return baseline - math.floor((line_height - ascent - descent) / 2) - ascent


def normal_line(name: str, size: float) -> int:
    """CSS `line-height: normal` for these fonts: rounded ascent plus rounded descent."""
    shaped = face(name)
    return math.floor(shaped.ascent * size + 0.5) + math.floor(shaped.descent * size + 0.5)
