"""Play the real game into each mockup reference state and save what the Tabletop view draws.

    .venv/bin/python design/dachshund/tools/render_states.py OUT_DIR [state ...]
States: title board closed clue reject hint mid solved (the names of screens/dir-2/*.jpg),
and thanks (the guide's closing slip, which has no mockup reference).
Set RENDER_SCALE (1 to 2) to draw at a larger window's resolution.
The real Controller, Agent and DPLL run in the background thread exactly as in play.
"""

import os
import sys
import tempfile
import time
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
os.environ["GRIDUCTIVE_PROGRESS"] = str(Path(tempfile.mkdtemp()) / "progress.json")

import pygame  # noqa: E402

from griductive.agent.service import StudentLogicAgent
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
    def __init__(self, demo: bool = False):
        agent = None
        if demo:  # the scripted tutorial agent, as `griductive play --demo` uses
            from griductive.cli import TutorialPreviewAgent

            agent = TutorialPreviewAgent()
        self.app = Preview(Controller(agent), demo=demo)
        # RENDER_SCALE=1.5 draws the states as a 1920×1080 window would show them
        self.app.view.set_scale(float(os.environ.get("RENDER_SCALE", "1")))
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


def proof_order(puzzle: str) -> list[tuple[str, str]]:
    """The real Agent's proof order for a case, from ext/states.js (tools/export_states.py)."""
    import json

    raw = (Path(__file__).resolve().parents[1] / "ext" / "states.js").read_text(encoding="utf-8")
    steps = json.loads(raw[raw.index("{") : raw.rindex(";")])[puzzle]["steps"]
    return [(step["cell"], step["verdict"][0]) for step in steps]


EXTENSION = ("board-clues", "board-history", "board-mark", "dialog-leave", "dialog-auto")
PROGRESS = ("board-stats", "board-hint", "board-hint2", "board-busy", "board-error")


def reach(name: str) -> Preview:
    if name == "village-tutorial":
        d = Driver(demo=True)
        d.act("case", 0)
        d.act("board")
        d.quiet()
        d.act("clue-marker", "clue-A1")
        d.quiet()
        return d.app
    if name in ("help", "cases", "opening"):
        d = Driver()
        d.app.completed_cases = {"night-market-4x4"}
        if name == "help":
            d.act("help")
        elif name == "cases":
            d.act("area", 1)
        else:
            d.act("case", 1)
        d.quiet()
        return d.app
    if name in EXTENSION:
        d = Driver()
        d.act("case", 1)
        d.act("board")
        d.quiet()
        for cell, letter in ORDER[:6]:
            d.verdict(cell, letter)
        d.quiet()
        if name == "board-mark":
            for cell, colour in (("B4", "Sky"), ("C4", "Peach")):
                d.act("card", cell)
                d.act("mark")
                d.act("mark-color", colour)
            d.act("card", "A3")
            d.act("mark")
        else:
            d.act("card", "B2")
            d.quiet()
            if name in ("board-clues", "board-history"):
                d.act("tab", name.split("-")[1])
            elif name == "dialog-leave":
                d.act("cases")
            elif name == "dialog-auto":
                d.act("auto")
        d.quiet()
        return d.app
    if name in PROGRESS:
        return reach_progress(name)
    if name in ("village", "riverside"):
        d = Driver()
        index, puzzle, select = {
            "village": (0, "tutorial-3x3", "A1"),
            "riverside": (2, "riverside-pier-5x5", "B2"),
        }[name]
        d.act("case", index)
        d.act("board")
        d.quiet()
        if name == "riverside":
            for cell, letter in proof_order(puzzle)[:10]:
                d.verdict(cell, letter)
            d.quiet()
        d.act("card", select)
        d.quiet()
        return d.app
    d = Driver()
    if name == "title":
        d.quiet()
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
    elif name == "thanks":  # screens.html#closed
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


def reach_progress(name: str) -> Preview:
    """screens.html frames taken in the middle of play."""
    d = Driver()
    d.act("case", 1)
    d.act("board")
    d.quiet()
    if name == "board-stats":  # Auto solve, nine dogs settled
        d.app.act("auto")
        d.app.act("start-auto")
        while d.app.state.accepted_steps < 9:
            d.now += 16
            d.app.tick(d.now)
            d.app.view.draw(d.app, (-100, -100))
            time.sleep(0.001)
        d.wait(1200)
        return d.app
    if name == "board-error":  # no solver backend: every verdict is refused
        d = Driver()
        d.app.controller = Controller(StudentLogicAgent())
        d.act("case", 1)
        d.act("board")
        d.quiet()
        d.verdict("B1", "C")
        d.wait(1200)
        return d.app
    steps = 6 if name.startswith("board-hint") else 2
    for cell, letter in ORDER[:steps]:
        d.verdict(cell, letter)
    d.quiet()
    if name.startswith("board-hint"):
        d.act("hint")
        d.quiet()
        if name == "board-hint2":
            d.act("next-hint")
            d.quiet()
    elif name == "board-busy":  # the verdict is still being checked
        d.act("card", "B2")
        d.quiet()
        d.app.act("verdict", Verdict.INNOCENT)
        d.app.view.draw(d.app, (-100, -100))
        d.now += 300
        d.app.view.draw(d.app, (-100, -100))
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
        pygame.image.save(app.view.canvas.surface, out / f"{name}.png")
        app._cancel()
        print(name, "saved")


if __name__ == "__main__":
    main()
