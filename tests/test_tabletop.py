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

    monkeypatch.setenv("GRIDUCTIVE_PROGRESS", str(tmp_path / "progress.json"))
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
        # The guide's thanks come after the flips, the accepted slip and "Case closed".
        for _ in range(3200 // 16):
            frame()
        assert app.selected is None and targets("speech")
        while app.screen != "board":
            click("speech")
        assert app.state.status == BoardStatus.SOLVED
    finally:
        app._cancel()
        pygame.display.quit()


def test_motion_follows_css_easing_keyframes_and_transitions():
    from griductive.ui.tabletop import motion

    ease = motion.bezier(0.25, 0.1, 0.25, 1)  # CSS `ease`
    assert ease(0) == 0 and ease(1) == 1
    assert abs(ease(0.5) - 0.8024) < 0.002
    spring = motion.bezier(0.2, 1.3, 0.35, 1)
    assert max(spring(t / 100) for t in range(101)) > 1.0  # overshoots, like the mockup
    # A property missing from a middle keyframe is skipped, not reset (Web Animations).
    deal = motion.Anim(
        0, 100, [(0, {"tx": -100, "opacity": 0}), (0.15, {"opacity": 1}), (1, {"rot": 2})]
    )
    halfway = deal.value(50)
    assert halfway["tx"] == -50 and halfway["opacity"] == 1 and halfway["rot"] == 1
    # A retargeted transition starts from where it is, not from its old start.
    lift = motion.Transition(0.0, 100, motion.LINEAR)
    lift.set(-10.0, 0)
    lift.set(0.0, 50)
    assert lift.get(50) == -5 and lift.get(100) == -2.5 and lift.get(150) == 0


def test_motion_draws_scaled_rotated_and_faded_about_an_origin():
    from griductive.ui.tabletop import motion
    from griductive.ui.tabletop.pixels import Layer

    target = Layer.new((100, 100))
    square = Layer.new((10, 10))
    square.fill((255, 0, 0, 255))
    motion.draw(target, square, 0, 0, 40, 40, {"tx": 5}, (5, 5))
    assert target.get_at((50, 45)).r == 255 and target.get_at((44, 45)).a == 0
    target.fill((0, 0, 0, 0))
    motion.draw(target, square, 0, 0, 40, 40, {"sx": 2, "sy": 2}, (5, 5))  # about the centre
    assert target.get_at((36, 36)).r == 255 and target.get_at((34, 34)).a == 0
    target.fill((0, 0, 0, 0))
    motion.draw(target, square, 0, 0, 40, 40, {"opacity": 0.5}, (5, 5))
    assert 120 <= target.get_at((45, 45)).a <= 135
    assert square.surface.get_alpha() in (None, 255)  # the shared surface is left untouched


def test_accepting_a_verdict_plays_the_mockup_sequence(monkeypatch, tmp_path):
    import time

    from griductive.application.controller import Controller
    from griductive.domain.models import Verdict
    from griductive.ui.app import Preview
    from griductive.ui.tabletop import view as tabletop_view

    monkeypatch.setenv("GRIDUCTIVE_PROGRESS", str(tmp_path / "progress.json"))
    pygame.display.init()
    pygame.font.init()
    pygame.display.set_mode((1280, 720))
    app = Preview(Controller(None), demo=False)
    clock = [1000]

    def frame(step=16):
        clock[0] += step
        app.tick(clock[0])
        app.view.draw(app, (-1, -1))

    def settle(ms=0):
        for _ in range(3000):
            frame()
            if app.pending is None:
                break
            time.sleep(0.002)
        for _ in range(ms // 16):
            frame()

    def verdict_hits():
        return [v for _, name, v in app.view.hits if name == "verdict"]

    try:
        app.act("case", 1)
        app.act("board")
        frame()
        assert app.view.animating(clock[0])  # the deal is running
        settle(3000)
        assert not app.view.animating(clock[0])
        app.act("card", "B1")
        settle(800)
        assert verdict_hits()
        app.act("verdict", Verdict.CRIMINAL)
        settle()
        accepted = app.flip[1]
        assert not verdict_hits() and app.view.motion.accept[0] == "B1"
        # The counts and the opened card's highlights wait until both flips end.
        while clock[0] < accepted + tabletop_view.AFTER_FLIP - 20:
            frame()
            assert app.view._slip_content(app, *_known_and_names(app)) is None
        settle(200)
        slip = app.view._slip_content(app, *_known_and_names(app))
        assert slip and slip.title == "Ben took the sausages."
    finally:
        app._cancel()
        pygame.display.quit()


def _known_and_names(app):
    pairs = zip(app.state.known, app.state.revealed_clues, strict=True)
    known = {item.cell_id: (item.verdict.value, clue) for item, clue in pairs}
    return known, {cell.id: cell.name for cell in app.state.board.cells}


def test_compact_cards_clamp_long_clues():
    clue = "Exactly 2 criminals among Ada, Hadi, Ina, Suri, Emil and every dog on row 5."
    lines = cards.clamp(clue)
    assert len(lines) == 4 and lines[-1] == cards.READ_FULL and lines[-2].endswith("…")
    short = cards.clamp("Alice is innocent.")  # wraps in the 85px column but is not clamped
    assert cards.READ_FULL not in short and " ".join(short) == "Alice is innocent."


def test_tabletop_screens_notebook_mark_and_dialogs_through_hit_targets(monkeypatch, tmp_path):
    import time

    from griductive.application.controller import Controller
    from griductive.ui.app import Preview

    monkeypatch.setenv("GRIDUCTIVE_PROGRESS", str(tmp_path / "progress.json"))
    pygame.display.init()
    pygame.font.init()
    pygame.display.set_mode((1280, 720))
    viewport = pygame.Rect(0, 0, 1280, 720)
    app = Preview(Controller(None), demo=False)
    clock = [1000]

    def frame(ms=16):
        for _ in range(max(1, ms // 16)):
            clock[0] += 16
            app.tick(clock[0])
            app.view.draw(app, (-1, -1))

    def targets(action):
        return {value: rect for rect, name, value in app.view.hits if name == action}

    def click(action, value=None):
        rect = targets(action).get(value)
        assert rect is not None, (app.screen, action, value)
        app.handle(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=rect.center), viewport)
        for _ in range(3000):
            frame()
            if app.pending is None:
                return
            time.sleep(0.002)

    try:
        frame()
        click("help")
        assert app.screen == "help" and targets("title")
        click("area", 1)  # How to play's Play deals the chosen area
        assert app.screen == "cases" and set(targets("case")) == {1, 5, 6}
        click("case", 1)
        assert app.screen == "opening" and targets("speech") and targets("board")
        click("board")
        frame(3000)
        assert set(targets("tab")) == {"details", "clues", "history", "stats"}
        click("card", "B4")
        click("tab", "clues")
        assert app.tab == "clues" and targets("clue") and app.view.record_area.width
        click("tab", "details")
        click("card", "B4")
        click("mark")
        assert app.mark_palette and targets("verdict")  # the pair stays beside the palette
        click("mark-color", "Sky")
        frame(1000)
        assert app.marks == {"B4": "Sky"}
        click("auto")
        assert app.dialog == "auto" and set(targets("dismiss-dialog")) == {None}
        assert not targets("card")  # only the dialog responds
        click("dismiss-dialog")
        click("card", "B4")
        click("verdict", __import__("griductive.domain.models").domain.models.Verdict.INNOCENT)
        click("cases")
        assert app.dialog == "leave" or app.screen == "cases"
    finally:
        app._cancel()
        pygame.display.quit()


def test_a_refused_verdict_after_the_hint_shows_its_own_slip(monkeypatch, tmp_path):
    import time

    from griductive.application.controller import Controller
    from griductive.domain.models import Verdict
    from griductive.ui.app import Preview

    monkeypatch.setenv("GRIDUCTIVE_PROGRESS", str(tmp_path / "progress.json"))
    pygame.display.init()
    pygame.font.init()
    pygame.display.set_mode((1280, 720))
    app = Preview(Controller(None), demo=False)
    clock = [1000]

    def frame(ms=16):
        for _ in range(ms // 16):
            clock[0] += 16
            app.tick(clock[0])
            app.view.draw(app, (-1, -1))

    def act(action, value=None):
        app.act(action, value)
        for _ in range(3000):
            frame()
            if app.pending is None and app.hint_ready_at is None:
                return
            time.sleep(0.002)

    try:
        act("case", 1)
        act("board")
        frame(3000)
        act("hint")
        act("next-hint")
        frame(4000)  # the hinted card is selected and its slip times out
        cell, move = app.hint_cell, app.hint_evidence.move.verdict
        wrong = Verdict.INNOCENT if move == Verdict.CRIMINAL else Verdict.CRIMINAL
        assert app.selected == cell and app.tab == "details"
        act("verdict", wrong)
        frame(600)
        assert app.view.motion.slip_shown.kind == "CONTRADICTED"
        assert app.view.motion.slip_o.get(clock[0]) > 0.9
        act("dismiss-hint")
        act("hint")
        assert not app.error and app.view.motion.slip_shown.title == "Evidence"
    finally:
        app._cancel()
        pygame.display.quit()


def test_the_view_draws_at_the_resolution_of_the_window(monkeypatch, tmp_path):
    import time

    from griductive.application.controller import Controller
    from griductive.ui.app import Preview
    from griductive.ui.tabletop import pixels

    monkeypatch.setenv("GRIDUCTIVE_PROGRESS", str(tmp_path / "progress.json"))
    pygame.display.init()
    pygame.font.init()
    pygame.display.set_mode((1920, 1080))
    viewport = pygame.Rect(0, 0, 1920, 1080)
    app = Preview(Controller(None), demo=False)
    view, clock = app.view, [1000]

    def frame(width=1920, count=1):
        for _ in range(count):
            clock[0] += 16
            app.tick(clock[0])
            view.follow(width, clock[0])
            view.draw(app, (-1, -1))

    def click(action, value=None):
        rect = next(r for r, name, v in view.hits if name == action and v == value)
        # a click arrives in window pixels, hit targets are in design units
        spot = (rect.centerx * 3 // 2, rect.centery * 3 // 2)
        app.handle(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=spot), viewport)
        for _ in range(3000):
            frame()
            if app.pending is None:
                return
            time.sleep(0.002)

    try:
        frame()  # the first frame takes the window's scale at once
        assert pixels.scale() == 1.5 and view.canvas.surface.get_size() == (1920, 1080)
        assert view.canvas.get_size() == (1280, 720)
        click("area", 1)
        click("case", 1)
        click("board")
        frame(count=200)
        click("card", "B1")
        assert app.selected == "B1"
        click("verdict", __import__("griductive.domain.models").domain.models.Verdict.CRIMINAL)
        frame(count=100)
        assert len(app.state.known) == 3
        # a resize keeps the old picture until the new size holds
        frame(width=1600)
        assert pixels.scale() == 1.5
        frame(width=1600, count=20)
        assert pixels.scale() == 1.25 and view.canvas.surface.get_size() == (1600, 900)
        frame(width=900, count=20)  # smaller windows shrink the 1× picture
        assert pixels.scale() == 1 and view.canvas.surface.get_size() == (1280, 720)
        frame(width=5000, count=20)  # and there is no sharper than 2×
        assert pixels.scale() == pixels.MAX_SCALE
    finally:
        app._cancel()
        pixels.set_scale(1)
        pygame.display.quit()
