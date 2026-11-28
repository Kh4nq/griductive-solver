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


NIGHT_MARKET_ORDER = [
    ("B1", "CRIMINAL"),
    ("C1", "CRIMINAL"),
    ("B2", "INNOCENT"),
    ("C2", "INNOCENT"),
    ("A2", "CRIMINAL"),
    ("D2", "CRIMINAL"),
    ("A3", "INNOCENT"),
    ("B3", "CRIMINAL"),
    ("C3", "CRIMINAL"),
    ("D3", "INNOCENT"),
    ("A4", "CRIMINAL"),
    ("B4", "INNOCENT"),
    ("C4", "INNOCENT"),
    ("D4", "CRIMINAL"),
]


def test_tabletop_view_plays_night_market_through_its_hit_targets(monkeypatch, tmp_path):
    import time

    from griductive.application.controller import Controller
    from griductive.domain.models import BoardStatus, Verdict
    from griductive.game.engine import SubmitStatus
    from griductive.ui.app import Preview
    from griductive.ui.tabletop.view import TabletopView

    monkeypatch.setenv("GRIDUCTIVE_VIEW", "tabletop")
    monkeypatch.setenv("LAST_LANTERN_PROGRESS", str(tmp_path / "progress.json"))
    pygame.display.init()
    pygame.font.init()  # the case list is still drawn by the classic view
    pygame.display.set_mode((1280, 720))
    viewport = pygame.Rect(0, 0, 1280, 720)
    app = Preview(Controller(None), demo=False)
    clock = [1000]
    assert isinstance(app.view, TabletopView)

    def frame():
        clock[0] += 16
        app.tick(clock[0])
        app.view.draw(app, (-1, -1))

    def settle():
        for _ in range(3000):
            frame()
            if app.pending is None:
                return
            time.sleep(0.002)
        pytest.fail("reasoning did not finish")

    def targets(action):
        return {value: rect for rect, name, value in app.view.hits if name == action}

    def click(action, value=None):
        rect = targets(action).get(value)
        assert rect is not None, (app.screen, action, value)
        event = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=rect.center)
        app.handle(event, viewport)
        settle()

    try:
        frame()
        assert set(targets("pick-area")) == {0, 1, 2} and app.title_area == 1
        click("pick-area", 0)
        assert app.title_area == 0 and set(targets("area")) == {0}
        click("pick-area", 1)
        click("area", 1)
        click("case", 1)
        click("board")
        assert app.screen == "board" and len(targets("card")) == 16

        click("card", "B4")
        click("verdict", Verdict.INNOCENT)
        assert app.rejection == SubmitStatus.NOT_PROVABLE and not targets("verdict")
        clock[0] += 3000  # the slip leaves after 2.6 s and the verdict buttons return
        frame()
        assert targets("verdict")

        for cell, verdict in NIGHT_MARKET_ORDER:
            click("card", cell)
            click("verdict", Verdict(verdict))
            assert app.rejection is None
        assert app.state.status == BoardStatus.SOLVED and app.screen == "closed"
        assert app.selected is None and targets("speech")
        while app.screen != "board":
            click("speech")
        assert app.state.status == BoardStatus.SOLVED
    finally:
        app._cancel()
        pygame.display.quit()
