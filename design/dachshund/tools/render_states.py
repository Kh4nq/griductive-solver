"""Play the real game into each mockup reference state and save what the Tabletop view draws.

    .venv/bin/python design/dachshund/tools/render_states.py OUT_DIR [state ...]
States: title board closed clue reject hint mid solved (the names of screens/dir-2/*.jpg),
and thanks (the guide's closing slip, which has no mockup reference).
The real Controller, Agent and DPLL run in the background thread exactly as in play.
"""

import os
import sys
import tempfile
import time
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
os.environ["GRIDUCTIVE_VIEW"] = "tabletop"
os.environ["LAST_LANTERN_PROGRESS"] = str(Path(tempfile.mkdtemp()) / "progress.json")

import pygame  # noqa: E402

from griductive.application.controller import Controller  # noqa: E402
from griductive.domain.models import Verdict  # noqa: E402
from griductive.ui.app import Preview  # noqa: E402

STATES = ["title", "board", "closed", "clue", "reject", "hint", "mid", "solved"]
# Night Market's proved order (the real Agent's row-major choice)
ORDER = [
    ("B1", "C"),
    ("C1", "C"),
    ("B2", "I"),
    ("C2", "I"),
    ("A2", "C"),
    ("D2", "C"),
    ("A3", "I"),
    ("B3", "C"),
    ("C3", "C"),
    ("D3", "I"),
    ("A4", "C"),
    ("B4", "I"),
    ("C4", "I"),
    ("D4", "C"),
]


class Driver:
    def __init__(self):
        self.app = Preview(Controller(None), demo=False)
        self.now = 1000

    def settle(self):
        for _ in range(2000):
            self.now += 16
            self.app.tick(self.now)
            self.app.view.draw(self.app, (-100, -100))  # every frame, as the game loop does
            if self.app.pending is None and self.app.hint_ready_at is None:
                return
            time.sleep(0.005)
        raise TimeoutError("reasoning did not finish")

    def act(self, *args):
        self.app.act(*args)
        self.settle()

    def verdict(self, cell, letter):
        self.act("card", cell)
        self.act("verdict", Verdict.CRIMINAL if letter == "C" else Verdict.INNOCENT)

    def wait(self, ms):
        """Let `ms` of game time pass, drawing every frame so animations run their course."""
        for _ in range(ms // 16):
            self.now += 16
            self.app.tick(self.now)
            self.app.view.draw(self.app, (-100, -100))

    def quiet(self):
        """Move time on so animations and transient slips (an accepted verdict) are over."""
        self.wait(4000)


def reach(name: str) -> Preview:
    d = Driver()
    if name == "title":
        return d.app
    d.act("case", 1)  # Night Market
    d.act("board")
    d.quiet()  # the deal
    if name == "closed":
        d.act("card", "B1")
        d.quiet()
    elif name == "clue":
        d.act("card", "A1")
        d.quiet()
    elif name == "reject":
        d.act("card", "B4")
        d.quiet()
        d.verdict("B4", "I")
        d.wait(1200)  # the mockup reference is taken 1.2 s after the verdict
    elif name == "hint":
        d.act("hint")
        d.quiet()
    elif name == "mid":
        for cell, letter in ORDER[:6]:
            d.verdict(cell, letter)
        d.quiet()
        d.act("card", "C1")
        d.quiet()
    elif name == "thanks":
        for cell, letter in ORDER:
            d.verdict(cell, letter)
        d.quiet()
    elif name == "solved":
        for cell, letter in ORDER:
            d.verdict(cell, letter)
        while d.app.screen != "board":
            d.act("speech")
        d.quiet()
    return d.app


def main() -> None:
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    pygame.display.init()
    pygame.font.init()
    pygame.display.set_mode((1280, 720))
    for name in sys.argv[2:] or STATES:
        app = reach(name)
        app.view.draw(app, (-100, -100))
        pygame.image.save(app.view.canvas, out / f"{name}.png")
        app._cancel()
        print(name, "saved")


if __name__ == "__main__":
    main()
