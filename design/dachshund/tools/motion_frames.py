"""Render the Tabletop view at chosen times after an action, to compare motion with Chrome.

    .venv/bin/python design/dachshund/tools/motion_frames.py OUT_DIR SCENARIO T [T ...]
Scenarios match the harness used for the mockup: deal, pick, tilt, shake, flip. Times are
milliseconds after the animation starts (the frame where the view sees the change).
"""

import sys
import time
from pathlib import Path

import pygame
from render_states import Driver

from griductive.domain.models import Verdict


def frame(d: Driver, now: int, out: Path) -> None:
    d.now = now
    d.app.tick(now)
    d.app.view.draw(d.app, (-100, -100))
    pygame.image.save(d.app.view.canvas.surface, out)


def wait_result(d: Driver) -> None:
    """Let the worker finish without moving game time, then process it in one tick."""
    for _ in range(2000):
        if d.app.completed.qsize():
            return
        time.sleep(0.002)


def main() -> None:
    out, scenario, times = Path(sys.argv[1]), sys.argv[2], [int(t) for t in sys.argv[3:]]
    out.mkdir(parents=True, exist_ok=True)
    pygame.display.init()
    pygame.font.init()
    pygame.display.set_mode((1280, 720))
    for t in times:
        d = Driver()
        d.act("case", 1)
        start = None
        if scenario == "deal":
            d.app.act("board")
            start = d.now  # the deal starts on the first board frame
        else:
            d.act("board")
            d.quiet()
            if scenario == "pick":
                d.app.act("card", "B1")
            else:
                card = "B4" if scenario == "tilt" else "B1"
                d.act("card", card)
                d.quiet()
                verdict = Verdict.CRIMINAL if scenario == "flip" else Verdict.INNOCENT
                d.app.act("verdict", verdict)
                wait_result(d)
            start = d.now + 16
        frame(d, start, out / f"{scenario}-start.png")  # the view notices the change here
        frame(d, start + t, out / f"{scenario}-{t}.png")
        d.app._cancel()
    print(scenario, "done")


if __name__ == "__main__":
    main()
