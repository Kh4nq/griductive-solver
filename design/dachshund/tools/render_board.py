"""Render a board state of the Pygame port to PNG, for comparison with the mockup.

    .venv/bin/python design/dachshund/tools/render_board.py board out.png
States: board (initial Night Market), mid (six proved verdicts, Clara selected).
"""

import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import pygame  # noqa: E402

from griductive.application.controller import Controller  # noqa: E402
from griductive.ui.tabletop import cards, sprites, text, wording  # noqa: E402
from griductive.ui.tabletop.pixels import Layer  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
LABEL = (0x9F, 0xB2, 0xAC)


def state_for(name: str):
    controller = Controller(None)
    state = controller.load_puzzle(ROOT / "puzzles" / "night-market-4x4.json")
    selected, refs = None, ()
    if name == "mid":
        for _ in range(6):
            state = controller.solve_one_step(work=controller.prepare_reasoning()).submission.state
        selected = "C1"
        refs = controller.get_clue_cells("clue-C1")
    return state, selected, refs


def render(name: str, out: str) -> None:
    pygame.display.init()
    pygame.display.set_mode((1, 1))
    state, selected, refs = state_for(name)
    canvas = Layer(pygame.Surface((1280, 720)), (1280, 720))
    canvas.blit(sprites.felt(), (0, 0))
    names = {cell.id: cell.name for cell in state.board.cells}
    pairs = zip(state.known, state.revealed_clues, strict=True)
    known = {k.cell_id: (k.verdict.value, c) for k, c in pairs}
    # deck pile and its label (.deckpile, .deckpile p, .deckpile p b)
    sprites.blit(canvas, "chrome", "deckpile", 44, 250)
    hidden = str(len(state.board.cells) - len(state.known))
    text.draw(
        canvas,
        "YoungSerif-Regular",
        hidden,
        30,
        (0xF1, 0xEA, 0xDB),
        31,
        406,
        40.5,
        align="center",
        box_width=130,
    )
    text.draw(
        canvas,
        "Figtree-500",
        "clues still face-down",
        13,
        (0xC8, 0xD3, 0xCE),
        31,
        446.5,
        17.55,
        align="center",
        box_width=130,
    )
    # column letters and row numbers (.collab, .rowlab)
    for i, letter in enumerate("ABCD"):
        text.draw(
            canvas,
            "Figtree-600",
            letter,
            12,
            LABEL,
            192 + i * 134,
            56,
            14,
            align="center",
            box_width=122,
        )
    for n in range(1, 5):
        text.draw(canvas, "Figtree-600", str(n), 12, LABEL, 174, 72 + (n - 1) * 162 + 66, 14)
    for cell in state.board.cells:
        col, row = "ABCD".index(cell.id[0]), int(cell.id[1:]) - 1
        verdict, clue = known.get(cell.id, (None, None))
        classes = set()
        if cell.id == selected:
            classes.add("sel")
        if selected in known and cell.id in refs:
            classes.add("ref")
        dim = selected in known and cell.id != selected and cell.id not in refs
        variant, lift, _ = cards.resolve(classes)
        face = cards.Face(
            cell.id,
            cell.name,
            cell.occupation,
            verdict,
            wording.clue_text(clue, names) if clue else "",
            wording.tab_chip(clue) if clue else "",
            variant,
            dim,
        )
        surface, ox, oy = cards.board_card(face)
        canvas.blit(surface, (192 + col * 134 - ox, 72 + row * 162 + lift - oy))
    pygame.image.save(canvas.surface, out)


if __name__ == "__main__":
    render(sys.argv[1], sys.argv[2])
