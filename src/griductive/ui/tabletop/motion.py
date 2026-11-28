"""Animation timing that follows the browser: CSS cubic-bezier easing, Web Animations
keyframes (the easing applies to the whole iteration, values interpolate linearly between
keyframes) and CSS transitions that restart from the current value when retargeted.

Transforms are 2D only (translate, rotate, scale), so every motion can be drawn in Pygame.
"""

import math
import os
from collections import OrderedDict
from dataclasses import dataclass, field
from functools import lru_cache

import pygame

from griductive.ui.tabletop import pixels
from griductive.ui.tabletop.pixels import Layer

REDUCED = os.environ.get("GRIDUCTIVE_REDUCED_MOTION") == "1"
IDENTITY = {"tx": 0.0, "ty": 0.0, "rot": 0.0, "sx": 1.0, "sy": 1.0, "opacity": 1.0}


@lru_cache(maxsize=64)
def bezier(x1: float, y1: float, x2: float, y2: float):
    """CSS `cubic-bezier()` as a function of progress in [0, 1]."""

    def coord(u, a, b):
        return ((1 - 3 * b + 3 * a) * u + (3 * b - 6 * a)) * u * u + 3 * a * u

    def slope(u, a, b):
        return 3 * (1 - 3 * b + 3 * a) * u * u + 2 * (3 * b - 6 * a) * u + 3 * a

    def ease(t: float) -> float:
        if t <= 0 or t >= 1:
            return min(max(t, 0.0), 1.0)
        u = t
        for _ in range(8):  # Newton steps, then bisection if the slope is flat
            err = coord(u, x1, x2) - t
            if abs(err) < 1e-6:
                break
            d = slope(u, x1, x2)
            if abs(d) < 1e-6:
                break
            u -= err / d
        else:
            lo, hi = 0.0, 1.0
            for _ in range(30):
                u = (lo + hi) / 2
                if coord(u, x1, x2) < t:
                    lo = u
                else:
                    hi = u
        return coord(min(max(u, 0.0), 1.0), y1, y2)

    return ease


LINEAR = lambda t: min(max(t, 0.0), 1.0)  # noqa: E731
EASE = bezier(0.25, 0.1, 0.25, 1)
EASE_IN = bezier(0.42, 0, 1, 1)
EASE_OUT = bezier(0, 0, 0.58, 1)
OUT = bezier(0.2, 0.8, 0.2, 1)  # --out
SPRING = bezier(0.2, 1.3, 0.35, 1)  # --spring


@dataclass
class Anim:
    """One Web Animation: keyframes [(offset, {prop: value})], duration, delay, easing."""

    start: int
    duration: float
    frames: list
    easing: object = LINEAR
    delay: float = 0
    fill_backwards: bool = False
    fill_forwards: bool = False

    @property
    def end(self) -> float:
        return self.start + self.delay + self.duration

    def active(self, now: int) -> bool:
        local = now - self.start - self.delay
        if local < 0:
            return self.fill_backwards
        return local < self.duration or self.fill_forwards

    def value(self, now: int) -> dict:
        local = (now - self.start - self.delay) / self.duration if self.duration else 1
        progress = self.easing(min(max(local, 0.0), 1.0))
        keys = {key for _, values in self.frames for key in values}
        return {key: self._property(key, progress) for key in keys}

    def _property(self, key: str, progress: float) -> float:
        """Interpolate one property over the keyframes that set it; a property missing from
        the first or last keyframe takes its neutral value there, as in Web Animations."""
        stops = [(o, v[key]) for o, v in self.frames if key in v]
        neutral = IDENTITY.get(key, 0.0)
        if stops[0][0] > 0:
            stops.insert(0, (0.0, neutral))
        if stops[-1][0] < 1:
            stops.append((1.0, neutral))
        if progress <= stops[0][0]:
            (o0, v0), (o1, v1) = stops[0], stops[1]
        elif progress >= stops[-1][0]:
            (o0, v0), (o1, v1) = stops[-2], stops[-1]
        else:
            (o0, v0), (o1, v1) = next(
                (stops[i], stops[i + 1])
                for i in range(len(stops) - 1)
                if stops[i][0] <= progress <= stops[i + 1][0]
            )
        span = o1 - o0
        return _lerp(v0, v1, (progress - o0) / span if span else 1.0)


def _lerp(a, b, k):
    return a + (b - a) * k


def frames(*values, offsets=None) -> list:
    """Keyframes spaced evenly unless offsets are given, as in Web Animations."""
    if offsets is None:
        offsets = [i / (len(values) - 1) for i in range(len(values))]
    return list(zip(offsets, values, strict=True))


@dataclass
class Transition:
    """A CSS transition on one number: a new target restarts from the current value."""

    value: float
    duration: float
    easing: object = EASE
    _from: float = field(default=0.0, init=False)
    _to: float = field(default=0.0, init=False)
    _start: int = field(default=-(10**9), init=False)

    def __post_init__(self):
        self._from = self._to = self.value

    def set(self, target: float, now: int) -> None:
        if target != self._to:
            self._from, self._to, self._start = self.get(now), target, now

    def get(self, now: int) -> float:
        if REDUCED or self.duration <= 0:
            return self._to
        k = (now - self._start) / self.duration
        if k >= 1:
            return self._to
        return self._from + (self._to - self._from) * self.easing(max(k, 0.0))

    def moving(self, now: int) -> bool:
        return not REDUCED and now - self._start < self.duration


# (surface, pivot, sx, sy, rot) -> (image, pivot x, pivot y), most recent last
_TRANSFORMED: OrderedDict = OrderedDict()
pixels.on_rescale(_TRANSFORMED.clear)


def _transformed(surface, px, py, sx, sy, rot):
    """Scale then rotate about a pivot; resting transforms are cached (rotozoom is costly)."""
    key = (surface, px, py, round(sx, 4), round(sy, 4), round(rot, 3))
    if key in _TRANSFORMED:
        _TRANSFORMED.move_to_end(key)
        return _TRANSFORMED[key]
    image = surface
    if sx != 1 or sy != 1:
        w, h = surface.get_size()
        size = (max(1, round(w * sx)), max(1, round(h * sy)))
        image = pygame.transform.smoothscale(surface, size)
        px, py = px * image.get_width() / w, py * image.get_height() / h
    if abs(rot) > 1e-3:
        cx, cy = image.get_width() / 2, image.get_height() / 2
        turned = pygame.transform.rotozoom(image, -rot, 1)
        theta = math.radians(rot)
        vx, vy = px - cx, py - cy
        px = turned.get_width() / 2 + vx * math.cos(theta) - vy * math.sin(theta)
        py = turned.get_height() / 2 + vx * math.sin(theta) + vy * math.cos(theta)
        image = turned
    _TRANSFORMED[key] = (image, px, py)
    if len(_TRANSFORMED) > 48:
        _TRANSFORMED.popitem(last=False)
    return image, px, py


def draw(
    target: Layer,
    layer: Layer,
    ox: int,
    oy: int,
    x: float,
    y: float,
    t: dict,
    origin: tuple[float, float],
) -> None:
    """Blit an element composed with its origin at (ox, oy), placed at (x, y), under the CSS
    transform `translate(tx, ty) rotate(rot) scale(sx, sy)` about `origin`, with opacity."""
    tx, ty = t.get("tx", 0.0), t.get("ty", 0.0)
    rot, sx, sy = t.get("rot", 0.0), t.get("sx", 1.0), t.get("sy", 1.0)
    opacity = t.get("opacity", 1.0)
    if opacity <= 0.003 or sx <= 0.002 or sy <= 0.002:
        return
    k = pixels.scale()
    pivot = ((ox + origin[0]) * k, (oy + origin[1]) * k)
    image, px, py = _transformed(layer.surface, *pivot, sx, sy, rot)
    position = (round((x + origin[0] + tx) * k - px), round((y + origin[1] + ty) * k - py))
    if opacity < 0.999:
        # Surface alpha modulates per-pixel alpha in Pygame 2: no copy needed.
        image.set_alpha(round(255 * opacity))
        target.surface.blit(image, position)
        image.set_alpha(255)
    else:
        target.surface.blit(image, position)
