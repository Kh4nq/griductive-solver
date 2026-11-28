"""Anti-aliased shapes and CSS-like filters for the Tabletop renderer."""

from functools import lru_cache

import pygame

SUPERSAMPLE = 4


@lru_cache(maxsize=512)
def rounded_rect(width: int, height: int, radius: float | tuple, color: tuple) -> pygame.Surface:
    """A rounded rectangle with smooth edges (drawn 4x and scaled down).

    `radius` is one value or (top-left, top-right, bottom-right, bottom-left), as in CSS.
    """
    k = SUPERSAMPLE
    radii = radius if isinstance(radius, tuple) else (radius,) * 4
    big = pygame.Surface((width * k, height * k), pygame.SRCALPHA)
    big.fill((*color[:3], 0))
    tl, tr, br, bl = (round(r * k) for r in radii)
    pygame.draw.rect(
        big,
        color,
        big.get_rect(),
        border_top_left_radius=tl,
        border_top_right_radius=tr,
        border_bottom_right_radius=br,
        border_bottom_left_radius=bl,
    )
    return pygame.transform.smoothscale(big, (width, height))


def clip_rounded(layer: pygame.Surface, radius: float) -> None:
    """Cut a layer to its rounded box, like `overflow: hidden` with a border radius."""
    mask = rounded_rect(*layer.get_size(), radius, (255, 255, 255, 255))
    layer.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)


def dimmed(
    surface: pygame.Surface,
    saturate: float,
    brightness: float,
    opacity: float,
    gray: pygame.Surface | None = None,
):
    """CSS `filter: saturate() brightness()` followed by `opacity`, on a copy.
    Pass `gray` (the grayscale surface) to reuse it across steps."""
    color = surface.copy()
    gray = gray.copy() if gray is not None else pygame.transform.grayscale(surface)
    keep = round(255 * saturate)
    color.fill((keep, keep, keep), special_flags=pygame.BLEND_RGB_MULT)
    gray.fill((255 - keep,) * 3, special_flags=pygame.BLEND_RGB_MULT)
    color.blit(gray, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
    level = round(255 * brightness)
    color.fill((level, level, level), special_flags=pygame.BLEND_RGB_MULT)
    alpha = round(255 * opacity)
    color.fill((255, 255, 255, alpha), special_flags=pygame.BLEND_RGBA_MULT)
    return color


def blend(color: tuple, under: tuple, alpha: float) -> tuple:
    """`color` at `alpha` over the opaque `under`."""
    return tuple(round(c * alpha + u * (1 - alpha)) for c, u in zip(color, under, strict=False))
