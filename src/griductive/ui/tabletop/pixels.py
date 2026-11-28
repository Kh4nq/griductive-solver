"""Draw in the design's 1280×720 units at whatever resolution the window has.

The whole view works in the mockup's CSS pixels. A `Layer` holds a surface in real pixels and
converts at the last moment, so a window 1.5 times wider gets 1.5 times the pixels instead of
a stretched picture. At scale 1 every argument goes to Pygame untouched.
"""

from functools import lru_cache

import pygame

MAX_SCALE = 2.0  # the sharp sprite atlases are drawn at this scale

_scale = 1.0
_caches: list = []


def scale() -> float:
    return _scale


def set_scale(value: float) -> None:
    """Change the resolution; everything composed at the old one is forgotten."""
    global _scale
    value = min(MAX_SCALE, max(1.0, float(value)))
    if value != _scale:
        _scale = value
        for clear in _caches:
            clear()


def on_rescale(clear):
    _caches.append(clear)
    return clear


def cached(maxsize: int):
    """`lru_cache` for composed surfaces, emptied when the scale changes."""

    def wrap(function):
        wrapped = lru_cache(maxsize=maxsize)(function)
        on_rescale(wrapped.cache_clear)
        return wrapped

    return wrap


def px(value: float) -> int:
    """A length or coordinate in real pixels."""
    return round(value * _scale)


def _rect(rect):
    """Scale both corners, so neighbouring rectangles stay neighbours."""
    if _scale == 1:
        return rect
    x, y, w, h = rect
    return pygame.Rect(px(x), px(y), px(x + w) - px(x), px(y + h) - px(y))


class Layer:
    """A surface addressed in design units. `surface` holds the real pixels."""

    __slots__ = ("surface", "width", "height")

    def __init__(self, surface: pygame.Surface, size: tuple):
        self.surface = surface
        self.width, self.height = size

    @classmethod
    def new(cls, size: tuple, flags: int = pygame.SRCALPHA) -> "Layer":
        real = size if _scale == 1 else (px(size[0]), px(size[1]))
        return cls(pygame.Surface(real, flags), (int(size[0]), int(size[1])))

    # --- size, in design units
    def get_width(self):
        return self.width

    def get_height(self):
        return self.height

    def get_size(self) -> tuple:
        return self.width, self.height

    def get_rect(self, **position) -> pygame.Rect:
        rect = pygame.Rect(0, 0, self.width, self.height)
        for name, value in position.items():
            setattr(rect, name, value)
        return rect

    # --- drawing
    def blit(self, source: "Layer", dest=(0, 0), area=None, special_flags: int = 0):
        if _scale != 1:
            dest = (px(dest[0]), px(dest[1]))
            area = None if area is None else _rect(area)
        return self.surface.blit(source.surface, dest, area, special_flags)

    def fill(self, color, rect=None, special_flags: int = 0):
        return self.surface.fill(color, None if rect is None else _rect(rect), special_flags)

    def rect(self, color, rect, width: int = 0, border_radius: int = 0):
        """`pygame.draw.rect` on this layer."""
        if _scale != 1:
            rect, width, border_radius = _rect(rect), px(width), px(border_radius)
        return pygame.draw.rect(self.surface, color, rect, width, border_radius=border_radius)

    def set_alpha(self, alpha) -> None:
        self.surface.set_alpha(alpha)

    # --- derived layers
    def copy(self) -> "Layer":
        return Layer(self.surface.copy(), (self.width, self.height))

    def subsurface(self, rect) -> "Layer":
        x, y, w, h = rect
        real = rect if _scale == 1 else _rect(rect).clip(self.surface.get_rect())
        return Layer(self.surface.subsurface(real), (w, h))

    def resized(self, size: tuple) -> "Layer":
        """Smoothly scaled to a new size in design units."""
        real = size if _scale == 1 else (px(size[0]), px(size[1]))
        return Layer(pygame.transform.smoothscale(self.surface, real), size)

    def get_at(self, position):
        if _scale != 1:
            position = (px(position[0]), px(position[1]))
        return self.surface.get_at(position)
