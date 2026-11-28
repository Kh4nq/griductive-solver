"""Sprite atlases rendered from the mockup by design/dachshund/tools/build_sprites.py."""

import io
import json
import re
from functools import lru_cache
from pathlib import Path

import pygame

from griductive.ui.tabletop import pixels
from griductive.ui.tabletop.pixels import Layer, cached

ART = Path(__file__).resolve().parents[1] / "art" / "tabletop"


@lru_cache(maxsize=32)
def _index(group: str) -> dict:
    """name -> [x, y, w, h, ox, oy, extra]: the geometry of every sprite, at any scale."""
    return json.loads((ART / f"{group}.json").read_text(encoding="utf-8"))


@lru_cache(maxsize=32)
def _atlas(group: str) -> pygame.Surface:
    """The 1× sheet."""
    return _converted(pygame.image.load(ART / f"{group}.png"))


@lru_cache(maxsize=32)
def _packed(group: str) -> tuple[bytes, dict]:
    """The 2× sprites, still compressed: name -> [offset, length, dx, dy]."""
    places = json.loads((ART / "2x" / f"{group}.json").read_text(encoding="utf-8"))
    return (ART / "2x" / f"{group}.pack").read_bytes(), places


def _converted(image: pygame.Surface) -> pygame.Surface:
    if pygame.display.get_init() and pygame.display.get_surface() is not None:
        return image.convert_alpha()
    return image


@cached(2048)
def sprite(group: str, name: str) -> tuple[Layer, int, int]:
    """The sprite and the offset of the element origin inside it, in design units."""
    x, y, w, h, ox, oy = _index(group)[name][:6]
    if pixels.scale() == 1:
        return Layer(_atlas(group).subsurface((x, y, w, h)), (w, h)), ox, oy
    # rebuild the padded cell at 2×, then bring it to the window's scale in one step
    pack, places = _packed(group)
    start, length, dx, dy = places[name]
    crop = pygame.image.load(io.BytesIO(pack[start : start + length]), "sprite.png")
    cell = pygame.Surface((2 * w, 2 * h), pygame.SRCALPHA)
    cell.blit(crop, (dx, dy), special_flags=pygame.BLEND_RGBA_MAX)
    size = (pixels.px(w), pixels.px(h))
    return Layer(_converted(_shrink(cell, size)), (w, h)), ox, oy


def _shrink(surface: pygame.Surface, size: tuple) -> pygame.Surface:
    """`smoothscale` loses two colour levels when it shrinks by an odd ratio, so enlarge to
    twice the target first and then halve, which it does exactly."""
    double = (2 * size[0], 2 * size[1])
    if surface.get_size() != double:
        surface = pygame.transform.smoothscale(surface, double)
    return pygame.transform.smoothscale(surface, size)


def info(group: str, name: str) -> dict:
    """Measured box size (bw, bh) and extra rects (meta) recorded when the sprite was drawn."""
    entry = _index(group)[name]
    return entry[6] if len(entry) > 6 else {}


def has(group: str, name: str) -> bool:
    return name in _index(group)


def blit(target: Layer, group: str, name: str, x: float, y: float) -> None:
    """Draw a sprite so that its element origin lands on (x, y)."""
    surface, ox, oy = sprite(group, name)
    target.blit(surface, (round(x) - ox, round(y) - oy))


def dog_key(name: str, occupation: str, expression: str) -> str:
    return f"{name}|{occupation}|{expression}"


@cached(1)
def felt() -> Layer:
    """The table: one opaque 1280×720 picture."""
    if pixels.scale() == 1:
        return Layer(_atlas("felt"), (1280, 720))
    sharp = pygame.image.load(ART / "2x" / "felt.png")
    size = (pixels.px(1280), pixels.px(720))
    return Layer(_converted(_shrink(sharp, size)), (1280, 720))


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


PRELOAD = ("screens", "chrome", "tabs", "chips", "ui", "dogs-226")


def preload() -> None:
    """Read the sheets most screens need, so no later screen stalls on its first frame."""
    load = _atlas if pixels.scale() == 1 else _packed
    for group in PRELOAD:
        load(group)
