"""The Tabletop renderer follows the frozen mockup (design/dachshund/dir-2.html)."""

import os
from pathlib import Path

import pytest

from griductive.game.puzzle import load_puzzle

ROOT = Path(__file__).resolve().parents[1]
pygame = pytest.importorskip("pygame", reason="Install the preview extra to run GUI tests.")
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

from griductive.ui.tabletop import cards, sprites, text, wording  # noqa: E402

NIGHT_MARKET = load_puzzle(ROOT / "puzzles/night-market-4x4.json")
NAMES = {cell.id: cell.name for cell in NIGHT_MARKET.board.cells}
PRODUCTION = [
    "tutorial-3x3.json",
    "watchmakers-row-3x3.json",
    "orchard-gate-3x3.json",
    "night-market-4x4.json",
    "granary-crossing-4x4.json",
    "canal-watch-4x4.json",
    "riverside-pier-5x5.json",
]


@pytest.mark.parametrize(
    ("cell", "expected", "chip"),
    [
        ("A1", "Exactly 2 criminals among Ben, Clara and Finn.", "2"),
        ("B1", "No criminals in the overlap of row 2 and Finn, Grace and Leo.", "≤0"),
        ("C1", "An even number of criminals among Clara and Henry.", "E"),
        ("D1", "Ben and Clara have the same verdict.", "="),
        ("A2", "At least 2 criminals in column A.", "≥2"),
        ("B2", "Exactly 5 criminals around Finn.", "5"),
        ("D2", "Alice is innocent.", "I"),
        ("C4", "Olivia and Paul have different verdicts.", "≠"),
    ],
)
def test_clue_wording_matches_the_mockup(cell, expected, chip):
    clue = next(card.clue for card in NIGHT_MARKET.cards if card.cell.id == cell)
    assert wording.clue_text(clue, NAMES) == expected
    assert wording.tab_chip(clue) == chip


def test_shaping_applies_ligatures_and_gpos_kerning():
    literata = text.face("Literata-Italic-opsz12")
    assert "ff" not in "".join(literata.glyphs("different"))
    assert len(literata.glyphs("different")) == len("different") - 1
    # letter-spacing turns optional ligatures off, as in Chrome
    assert len(literata.glyphs("different", ligatures=False)) == len("different")
    serif = text.face("YoungSerif-Regular")
    plain = sum(serif.advance[c] for c in "AV") * 36 / serif.upm
    assert serif.width("AV", 36) < plain


@pytest.mark.parametrize(
    ("font", "size", "top", "line_height", "baseline"),
    [
        ("Figtree-600", 14, 140, 14, 151),
        ("Literata-Italic-opsz18", 18, 200, 18, 216),
        ("YoungSerif-Regular", 36, 50, 36, 80),
        ("YoungSerif-Regular", 15, 79, 16.5, 92),
    ],
)
def test_baselines_follow_blink(font, size, top, line_height, baseline):
    assert text.baseline_y(text.face(font), size, top, line_height) == baseline


@pytest.mark.parametrize(
    ("classes", "expected"),
    [
        (set(), ("", 0, 0.0)),
        ({"sel"}, ("sel", -6, 0.0)),
        ({"sel", "ref"}, ("ref", -8, 0.0)),
        ({"hover", "sel"}, ("sel", -6, 0.0)),
        ({"hover"}, ("hover", -6, -0.6)),
        ({"target"}, ("target", 0, 0.0)),
        ({"evidence", "target"}, ("target", -8, 0.0)),
    ],
)
def test_card_classes_resolve_like_the_css_cascade(classes, expected):
    assert cards.resolve(classes) == expected


@pytest.mark.parametrize("filename", PRODUCTION)
def test_every_production_dog_and_tab_has_a_sprite(filename):
    board = load_puzzle(ROOT / "puzzles" / filename).board
    sizes = {3: (109, 65), 4: (84, 50), 5: (62, 28)}[board.size] + (226,)
    for cell in board.cells:
        for expression in ("neutral", "happy", "smug"):
            key = sprites.dog_key(cell.name, cell.occupation, expression)
            assert all(sprites.has(f"dogs-{size}", key) for size in sizes), key
        assert sprites.has("tabs", f"tab:{cell.id}")
        assert sprites.has("tabs", f"tab-big-CRIMINAL:{cell.id}")


def test_board_cards_compose_closed_open_and_dimmed():
    pygame.display.init()
    try:
        closed, ox, oy = cards.board_card(cards.Face("B1", "Ben", "Baker"))
        opened, _, _ = cards.board_card(
            cards.Face("A1", "Alice", "Teacher", "INNOCENT", "Alice is innocent.", "I", "sel")
        )
        dim, _, _ = cards.board_card(cards.Face("C1", "Clara", "Nurse", dim=True))
        assert closed.get_size() == opened.get_size() == dim.get_size()
        assert (ox, oy) == (40, 40)
        # the card face is the mockup's cream, the dimmed card is translucent
        assert closed.get_at((ox + 110, oy + 146))[:3] == cards.CARD
        assert dim.get_at((ox + 110, oy + 146)).a < 255
    finally:
        pygame.display.quit()
