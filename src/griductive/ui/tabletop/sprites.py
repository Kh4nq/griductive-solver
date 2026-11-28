"""Sprite atlases rendered from the mockup by design/dachshund/tools/build_sprites.py."""

import json
import re
from functools import lru_cache
from pathlib import Path

import pygame

ART = Path(__file__).resolve().parents[1] / "art" / "tabletop"


@lru_cache(maxsize=32)
def _atlas(group: str) -> tuple[pygame.Surface, dict]:
    image = pygame.image.load(ART / f"{group}.png")
    if pygame.display.get_init() and pygame.display.get_surface() is not None:
        image = image.convert_alpha()
    index = json.loads((ART / f"{group}.json").read_text(encoding="utf-8"))
    return image, index


@lru_cache(maxsize=2048)
def sprite(group: str, name: str) -> tuple[pygame.Surface, int, int]:
    """The sprite surface and the offset of the element origin inside it."""
    image, index = _atlas(group)
    x, y, w, h, ox, oy = index[name][:6]
    return image.subsurface((x, y, w, h)), ox, oy


def info(group: str, name: str) -> dict:
    """Measured box size (bw, bh) and extra rects (meta) recorded when the sprite was drawn."""
    entry = _atlas(group)[1][name]
    return entry[6] if len(entry) > 6 else {}


def has(group: str, name: str) -> bool:
    return name in _atlas(group)[1]


def blit(target: pygame.Surface, group: str, name: str, x: float, y: float) -> None:
    """Draw a sprite so that its element origin lands on (x, y)."""
    surface, ox, oy = sprite(group, name)
    target.blit(surface, (round(x) - ox, round(y) - oy))


def dog_key(name: str, occupation: str, expression: str) -> str:
    return f"{name}|{occupation}|{expression}"


@lru_cache(maxsize=1)
def felt() -> pygame.Surface:
    return _atlas("felt")[0]


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


PRELOAD = ("screens", "chrome", "tabs", "chips", "ui", "dogs-226")


def preload() -> None:
    """Decode the atlases most screens need, so no later screen stalls on its first frame."""
    for group in PRELOAD:
        _atlas(group)
