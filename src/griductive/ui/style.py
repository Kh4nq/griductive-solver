"""Drawing primitives, fonts and replaceable artwork for the preview."""

import os
from functools import lru_cache
from pathlib import Path

import pygame

SIZE = (1280, 720)
INK = (16, 21, 31)
PANEL = (24, 31, 43)
CARD = (34, 44, 56)
LINE = (73, 83, 97)
PAPER = (245, 234, 213)
TEXT = (228, 232, 231)
MUTED = (187, 196, 201)
AMBER = (244, 188, 107)
REGION_BLUE = (128, 182, 236)
GREEN = (161, 224, 191)
RED = (255, 170, 164)
ART = Path(__file__).with_name("art")


@lru_cache(maxsize=40)
def font(size: int, *, bold: bool = False, serif: bool = False) -> pygame.font.Font:
    windows = os.environ.get("WINDIR")
    if windows and not serif:
        # Pygame's Windows font lookup can choose Segoe UI Light for regular text.
        face = Path(windows) / "Fonts" / ("segoeuib.ttf" if bold else "segoeui.ttf")
        if face.is_file():
            return pygame.font.Font(face, size)
    names = ("georgia", "dejavuserif") if serif else ("dejavusans", "arial")
    return pygame.font.SysFont(names, size, bold=bold)


def wrap(value: str, face: pygame.font.Font, width: int) -> list[str]:
    lines = []
    for paragraph in value.split("\n"):
        line = ""
        for word in paragraph.split():
            candidate = f"{line} {word}" if line else word
            if face.size(candidate)[0] <= width:
                line = candidate
                continue
            if line:
                lines.append(line)
            while face.size(word)[0] > width:
                end = 1
                while end < len(word) and face.size(word[: end + 1])[0] <= width:
                    end += 1
                lines.append(word[:end])
                word = word[end:]
            line = word
        lines.append(line)
    return lines


class Canvas:
    def __init__(self):
        self.canvas = pygame.Surface(SIZE).convert()
        self.hits: list[tuple[pygame.Rect, str, object]] = []
        self.mouse = (0, 0)

    def box(self, rect, fill=PANEL, border=LINE, *, radius=10):
        pygame.draw.rect(self.canvas, fill, rect, border_radius=radius)
        if border:
            pygame.draw.rect(self.canvas, border, rect, 1, border_radius=radius)

    def dim(self, strength: int) -> None:
        self.canvas.blit(shade(strength), (0, 0))

    def text(self, value, pos, size=18, color=TEXT, *, bold=False, serif=False, max_width=0):
        face = font(size, bold=bold, serif=serif)
        if max_width and face.size(value)[0] > max_width:
            while value and face.size(value + "…")[0] > max_width:
                value = value[:-1]
            value += "…"
        image = face.render(value, True, color)
        self.canvas.blit(image, pos)
        return image.get_width()

    def paragraph(self, value, rect, size=18, color=TEXT, *, spacing=4):
        face = font(size)
        line_height = face.get_linesize() + spacing
        for index, line in enumerate(wrap(value, face, rect.width)):
            self.canvas.blit(face.render(line, True, color), (rect.x, rect.y + index * line_height))

    def center(self, value, center, size=18, color=TEXT, *, bold=False):
        image = font(size, bold=bold).render(value, True, color)
        self.canvas.blit(image, image.get_rect(center=center))

    def pill(self, value, x, y, *, color=AMBER, fill=(54, 46, 39)):
        width = font(13, bold=True).size(value)[0] + 20
        self.box((x, y, width, 25), fill, None, radius=6)
        self.center(value, (x + width // 2, y + 12), 13, color, bold=True)

    def button(self, bounds, label, action, value=None, *, primary=False, enabled=True):
        rect = pygame.Rect(bounds)
        hovered = enabled and rect.collidepoint(self.mouse)
        fill, edge, color = CARD, LINE, TEXT
        if not enabled:
            fill, edge, color = (29, 39, 49), (49, 59, 70), (150, 164, 173)
        elif primary:
            fill, edge, color = ((255, 207, 138) if hovered else AMBER), AMBER, INK
        elif hovered:
            fill, edge = (51, 61, 72), AMBER
        self.box(rect, fill, edge, radius=7)
        self.center(label, rect.center, 16, color, bold=True)
        if enabled:
            self.hits.append((rect, action, value))

    def lantern(self, x, y, size=36):
        def points(*vertices):
            return tuple((x + round(px * size), y + round(py * size)) for px, py in vertices)

        pygame.draw.lines(
            self.canvas,
            AMBER,
            True,
            points(
                (0.28, 0.24), (0.72, 0.24), (0.83, 0.74), (0.68, 0.86), (0.32, 0.86), (0.17, 0.74)
            ),
            2,
        )
        pygame.draw.lines(
            self.canvas,
            AMBER,
            False,
            points((0.39, 0.22), (0.45, 0.05), (0.55, 0.05), (0.61, 0.22)),
            2,
        )
        pygame.draw.polygon(
            self.canvas, AMBER, points((0.50, 0.37), (0.64, 0.66), (0.50, 0.76), (0.36, 0.66))
        )


@lru_cache(maxsize=8)
def photo(key: str) -> pygame.Surface:
    return pygame.image.load(ART / f"{key}.jpg").convert()


@lru_cache(maxsize=12)
def cover(key: str, width: int, height: int, anchor: float = 0.5) -> pygame.Surface:
    source = photo(key)
    sw, sh = source.get_size()
    if sw * height > sh * width:
        crop_width = round(sh * width / height)
        bounds = pygame.Rect(round((sw - crop_width) * anchor), 0, crop_width, sh)
    else:
        crop_height = round(sw * height / width)
        bounds = pygame.Rect(0, round((sh - crop_height) * 0.5), sw, crop_height)
    return pygame.transform.smoothscale(source.subsurface(bounds), (width, height))


@lru_cache(maxsize=8)
def shade(strength: int) -> pygame.Surface:
    overlay = pygame.Surface(SIZE, pygame.SRCALPHA)
    overlay.fill((9, 14, 23, strength))
    return overlay


@lru_cache(maxsize=8)
def card_shade(size: tuple[int, int]) -> pygame.Surface:
    """Mute one card without changing the contrast of the surrounding board."""
    overlay = pygame.Surface(size, pygame.SRCALPHA)
    pygame.draw.rect(overlay, (9, 14, 23, 90), overlay.get_rect(), border_radius=9)
    return overlay


@lru_cache(maxsize=8)
def backdrop(key: str, strength: int) -> pygame.Surface:
    """Compose a full-size scene and its shade once instead of every frame."""
    image = cover(key, *SIZE).copy()
    image.blit(shade(strength), (0, 0))
    return image.convert()


@lru_cache(maxsize=3)
def atlas(name: str) -> pygame.Surface:
    return pygame.image.load(ART / f"{name}.png").convert_alpha()


def atlas_tile(name: str, index: int, count: int) -> pygame.Surface:
    image = atlas(name)
    width, height = image.get_size()
    left = width * index // count
    return image.subsurface((left, 0, width * (index + 1) // count - left, height))


@lru_cache(maxsize=8)
def guide_cutout(key: str, height: int) -> pygame.Surface:
    index = ("village", "market", "pier").index(key)
    tile = atlas_tile("guide-cutouts", index, 3)
    crop = tile.get_bounding_rect(min_alpha=45)
    width = round(crop.width * height / crop.height)
    return pygame.transform.smoothscale(tile.subsurface(crop), (width, height))


@lru_cache(maxsize=96)
def villager(index: int, size: int) -> pygame.Surface:
    """Crop each painted bust from the four-by-four atlas."""
    atlas_image = atlas("cast-lantern-cutouts")
    width, height = atlas_image.get_size()
    row, column = divmod(index % 16, 4)
    left, right = width * column // 4 + 2, width * (column + 1) // 4 - 2
    top, bottom = height * row // 4 + 2, height * (row + 1) // 4 - 2
    face = atlas_image.subsurface((left, top, right - left, bottom - top))
    return pygame.transform.smoothscale(face, (size, size))
