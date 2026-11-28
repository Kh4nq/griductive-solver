"""Record the Tabletop view playing Night Market to a video, at 60 frames per second.

    .venv/bin/python design/dachshund/tools/record_motion.py OUT.mp4
Deal, hover, pick a card, a refused verdict (tilt), a contradicted one (shake), a hint with
its next step, accepted verdicts (flip), then the rest solved to the closing wave.
"""

import subprocess
import sys
import tempfile
import time
from pathlib import Path

import pygame
from render_states import ORDER, Driver

from griductive.domain.models import Verdict


class Recorder(Driver):
    def __init__(self, folder: Path):
        super().__init__()
        self.folder, self.count, self.mouse = folder, 0, (-100, -100)

    def shoot(self, ms: int) -> None:
        for _ in range(max(1, round(ms / 16.67))):
            self.now += 17
            self.app.tick(self.now)
            self.app.view.draw(self.app, self.mouse)
            pygame.image.save(self.app.view.canvas.surface, self.folder / f"{self.count:05d}.png")
            self.count += 1

    def act(self, *args):
        self.app.act(*args)
        for _ in range(2000):  # wait for reasoning in real time, then show its frames
            if self.app.pending is None or self.app.completed.qsize():
                break
            time.sleep(0.002)
        self.shoot(17)

    def verdict(self, cell, letter, pause=700):
        self.act("card", cell)
        self.shoot(pause)
        self.act("verdict", Verdict.CRIMINAL if letter == "C" else Verdict.INNOCENT)


def encode(folder: str, out: Path) -> None:
    subprocess.run(
        [
            "ffmpeg",
            "-loglevel",
            "error",
            "-y",
            "-framerate",
            "60",
            "-i",
            f"{folder}/%05d.png",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-crf",
            "20",
            str(out),
        ],
        check=True,
    )


def tour(r: Recorder) -> None:
    """Every screen beyond the board: title hover, help, case list, opening, then the
    notebook, Mark, a dialog and the 3×3 and 5×5 boards."""
    for x, y in ((630, 440), (830, 440), (1030, 440), (900, 900)):
        r.mouse = (x, y)
        r.shoot(320)
    r.act("pick-area", 0)
    r.shoot(500)
    r.act("pick-area", 1)
    r.shoot(500)
    r.act("help")
    r.shoot(1600)
    r.act("area", 1)
    r.shoot(1700)
    r.mouse = (640, 400)
    r.shoot(600)
    r.mouse = (-100, -100)
    r.act("case", 1)
    r.shoot(3800)  # the guide's card slides in and the first line types out
    r.act("speech")
    r.shoot(2600)
    r.act("board")
    r.shoot(2600)
    r.act("card", "A1")
    r.shoot(800)
    for tab in ("clues", "history", "stats", "details"):
        r.act("tab", tab)
        r.shoot(900)
    r.act("card", "B4")
    r.shoot(600)
    r.act("mark")
    r.shoot(600)
    r.act("mark-color", "Sky")
    r.shoot(1000)
    r.act("auto")
    r.shoot(900)
    r.act("dismiss-dialog")
    r.shoot(400)
    r.act("cases")
    r.shoot(400)
    r.act("areas")
    r.shoot(600)
    for index in (0, 2):
        r.act("case", index)
        r.act("board")
        r.shoot(2800)
        r.act("cases")
        r.act("areas")


def main() -> None:
    out = Path(sys.argv[1])
    pygame.display.init()
    pygame.font.init()
    pygame.display.set_mode((1280, 720))
    with tempfile.TemporaryDirectory() as tmp:
        r = Recorder(Path(tmp))
        if len(sys.argv) > 2 and sys.argv[2] == "tour":
            r.shoot(200)
            tour(r)
            encode(tmp, out)
            print(out, r.count, "frames")
            return
        r.app.act("case", 1)
        r.act("board")
        r.shoot(2600)  # the deal and the two opening flips
        for x, y in ((260, 150), (400, 150), (530, 300), (900, 900)):
            r.mouse = (x, y)
            r.shoot(380)  # hover lifts and settles
        r.mouse = (-100, -100)
        r.act("card", "A1")
        r.shoot(1300)  # Alice's clue raises Ben, Clara and Finn
        r.verdict("B4", "I")
        r.shoot(1500)  # not provable: tilt and slip
        r.verdict("B1", "I")
        r.shoot(1500)  # contradicted: shake
        r.act("hint")
        r.shoot(1500)
        r.act("next-hint")
        r.shoot(1700)  # the hinted card wiggles and is picked up
        for cell, letter in ORDER:
            r.verdict(cell, letter, pause=520)
            r.shoot(900)
        r.shoot(3500)  # case closed and the wave
        encode(tmp, out)
    print(out, r.count, "frames")


if __name__ == "__main__":
    main()
