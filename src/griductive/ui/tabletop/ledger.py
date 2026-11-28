"""Notebook ledger cards (Clues, History, Stats, Evidence) from screens.css `.ledger`.

The inspector card turns into a ledger: the big card with a glyph tab, a title, one line of
context and a scrolling list. Entries and stats rows are cached surfaces; a frame only
places them in the 342×400 list window.
"""

from dataclasses import dataclass
from functools import lru_cache

import pygame

from griductive.ui.tabletop import shapes, sprites, text
from griductive.ui.tabletop.cards import CARD, INK, SAGE_INK, YOUNG

LIST = pygame.Rect(22, 100, 342, 400)  # .ledger .list: left 22, right 16, top 100, bottom 18
SAGE = (0x8D, 0xA2, 0x9E)
GREEN = (0x6F, 0x90, 0x78)
RUST = (0xB5, 0x55, 0x3D)
SAGE_D = (0x5E, 0x76, 0x72)
FOCUS = (0xEF, 0xE7, 0xD5)
EVIDENCE = (0xF4, 0xE6, 0xC2)
SMALL = {"CRIMINAL": RUST, "INNOCENT": (0x55, 0x7A, 0x60)}
NOTE = (0x6B, 0x7D, 0x79)
LABEL = (0x4A, 0x45, 0x40)
GLYPH = {
    "clues": "tab-big:“",
    "history": "tab-big:№",
    "stats": "tab-big:Σ",
    "evidence": "tab-big-evid:!",
}
TITLE = {"clues": "Open clues", "history": "History", "stats": "Stats", "evidence": "Evidence"}
CLUE_FONT = "Literata-Italic-opsz15"


@dataclass(frozen=True)
class Entry:
    """One ledger row: a clue, a proved step, or an open verdict used as evidence."""

    kind: str  # "clue" | "history" | "known"
    cell: str
    name: str
    verdict: str
    text: str
    focus: bool = False
    evidence: bool = False
    number: int = 0
    queries: int = -1
    clue_id: str = ""


@dataclass(frozen=True)
class Row:
    label: str
    value: str = ""
    status: bool = False


@dataclass(frozen=True)
class Section:
    title: str
    rows: tuple
    note: str = ""
    gap: int = 2  # .sect margin-top (the second section uses 14px)


@lru_cache(maxsize=16)
def base(kind: str, stat: str) -> tuple[pygame.Surface, int, int]:
    """The ledger card without its list: card, glyph tab, title and context line."""
    card, ox, oy = sprites.sprite("chrome", "big")
    surface = card.copy()
    layer = card.subsurface((ox, oy, 380, 518)).copy()
    sprites.blit(layer, "tabs", GLYPH[kind], 0, 0)
    text.draw(layer, YOUNG, TITLE[kind], 36, INK, 90, 22, 36, align="center", box_width=270)
    for index, line in enumerate(text.wrap("Figtree-700", stat, 13, 270)):
        text.draw(
            layer,
            "Figtree-700",
            line,
            13,
            SAGE_INK,
            90,
            66 + index * 15,
            15,
            align="center",
            box_width=270,
        )
    shapes.clip_rounded(layer, 10)
    surface.blit(layer, (ox, oy))
    return surface, ox, oy


@lru_cache(maxsize=256)
def entry(item: Entry, first: bool, border: bool) -> pygame.Surface:
    """`.entry`: a 30px column (tab or step number) and the text, padding 12px 10px. Every
    entry but the first keeps a 1px top border (transparent next to a highlighted one)."""
    width = LIST.width
    lines = text.wrap(CLUE_FONT, item.text, 15, 280)
    note = item.kind == "history" and item.queries >= 0
    # the query note's `font:` shorthand resets its line height to normal (15px)
    body = 18.7 + 4 + len(lines) * 20.4 + (3 + 15 if note else 0)
    top = 0 if first else 1
    height = round(top + 12 + max(36 if item.kind != "history" else 24, body) + 12)
    surface = pygame.Surface((width, height), pygame.SRCALPHA)
    surface.fill((*CARD, 255))
    if item.focus or item.evidence:
        surface.fill((*CARD, 0))
        surface.blit(
            shapes.rounded_rect(width, height, 8, FOCUS if item.focus else EVIDENCE), (0, 0)
        )
    elif border:
        pygame.draw.rect(surface, shapes.blend(INK, CARD, 0.12), (0, 0, width, 1))
    whole, surface = surface, surface.subsurface((0, top, width, height - top))
    if item.kind == "history":
        text.draw(
            surface,
            YOUNG,
            f"{item.number:02d}",
            20,
            SAGE_D,
            10,
            12,
            24,
            align="center",
            box_width=30,
        )
    else:
        colour = {"INNOCENT": GREEN, "CRIMINAL": RUST}.get(item.verdict, SAGE)
        surface.blit(shapes.rounded_rect(28, 36, (0, 0, 6, 6), colour), (10, 12))
        for index, part in enumerate((item.cell[0], item.cell[1:])):
            text.draw(
                surface,
                "Figtree-700",
                part,
                11.5,
                CARD,
                10,
                17 + index * 12.075,
                12.075,
                align="center",
                box_width=28,
            )
    # h4: the name (history: "B1 Ben") and the verdict in small caps on the same baseline
    heading = f"{item.cell} {item.name}" if item.kind == "history" else item.name
    baseline = text.baseline_y(text.face(YOUNG), 17, 12, 18.7)
    width_name = text.draw(surface, YOUNG, heading, 17, INK, 52, 12, 18.7)
    if item.kind != "known":
        small = item.verdict
        top = text.line_top("Figtree-700", 11.5, 12.65, baseline)
        text.draw(
            surface,
            "Figtree-700",
            small,
            11.5,
            SMALL.get(item.verdict, SAGE_INK),
            52 + width_name + 8,
            top,
            12.65,
            tracking=0.92,
        )
    for index, line in enumerate(lines):
        text.draw(surface, CLUE_FONT, line, 15, SAGE_INK, 52, 34.7 + index * 20.4, 20.4)
    if note:
        top = 34.7 + len(lines) * 20.4 + 3
        text.draw(
            surface, "Figtree-500", f"{item.queries} reasoning queries", 12.5, NOTE, 52, top, 15
        )
    return whole


@lru_cache(maxsize=64)
def section(item: Section) -> pygame.Surface:
    """`.sect` with its rule title, then `.kv` rows (label left, value right, dashed rule)."""
    width = LIST.width
    rows = [*item.rows]
    # the status row has no 15px serif value, so Chrome makes it 21px instead of 26px
    height = item.gap + 23 + 2 + sum(21 if r.status else 26 for r in rows)
    height += 20 if item.note else 0
    surface = pygame.Surface((width, round(height)), pygame.SRCALPHA)
    surface.fill((*CARD, 255))
    y = item.gap
    title_width = text.face(YOUNG).width(item.title, 16)
    left = (width - title_width) / 2
    rule = shapes.blend(INK, CARD, 0.75)
    pygame.draw.rect(surface, rule, (0, round(y + 11), round(left - 10), 2))
    pygame.draw.rect(
        surface,
        rule,
        (round(left + title_width + 10), round(y + 11), width - round(left + title_width + 10), 2),
    )
    text.draw(surface, YOUNG, item.title, 16, INK, left, y, 23)
    y += 23 + 2
    dash = shapes.blend(INK, CARD, 0.14)
    for row in rows:
        size = 21 if row.status else 26
        if row.status:
            baseline = text.baseline_y(text.face("Figtree-500"), 13.5, y + 2, 16)
        else:
            baseline = text.baseline_y(text.face(YOUNG), 15, y + 2, 21)
        label_top = text.line_top("Figtree-500", 13.5, 16, baseline)
        text.draw(surface, "Figtree-500", row.label, 13.5, LABEL, 6, label_top, 16)
        if row.status:
            top = text.line_top("Figtree-700", 13, 15, baseline)
            text.draw(
                surface,
                "Figtree-700",
                row.value.upper(),
                13,
                RUST,
                6,
                top,
                15,
                tracking=0.78,
                align="right",
                box_width=width - 12,
            )
        else:
            text.draw(
                surface,
                YOUNG,
                row.value,
                15,
                INK,
                6,
                y + 2,
                21,
                align="right",
                box_width=width - 12,
            )
        for x in range(0, width, 6):  # border-bottom: 1px dashed
            pygame.draw.rect(surface, dash, (x, round(y + size - 1), 3, 1))
        y += size
    if item.note:
        text.draw(surface, "Figtree-500", item.note, 13.5, LABEL, 6, y + 2, 16)
    return surface


def compose(kind: str, stat: str, blocks: list, scroll: int, offsets=None):
    """The ledger card this frame, the list's full height and each block's rectangle (card
    coordinates, before scrolling clips them). `offsets` maps a block index to (dy, alpha)
    for the entrance."""
    card, ox, oy = base(kind, stat)
    surface = card.copy()
    window = surface.subsurface((ox + LIST.x, oy + LIST.y, LIST.width, LIST.height))
    y, rects = 0, []
    for index, block in enumerate(blocks):
        dy, alpha = (offsets or {}).get(index, (0, 1.0))
        top = y - scroll + dy
        if -block.get_height() < top < LIST.height and alpha > 0.003:
            if alpha < 0.999:
                block.set_alpha(round(255 * alpha))
            window.blit(block, (0, round(top)))
            block.set_alpha(255)
        rects.append(pygame.Rect(LIST.x, LIST.y + y - scroll, LIST.width, block.get_height()))
        y += block.get_height()
    limit = max(0, y - LIST.height)
    if limit:
        thumb = max(28, LIST.height**2 // (LIST.height + limit))
        top = LIST.y + 4 + (LIST.height - 8 - thumb) * min(scroll, limit) // limit
        bar = shapes.rounded_rect(4, thumb, 2, (77, 102, 98, 89))
        surface.blit(bar, (ox + 380 - 7 - 4, oy + top))
    return surface, ox, oy, y, rects
