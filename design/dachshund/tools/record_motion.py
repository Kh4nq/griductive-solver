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
            pygame.image.save(self.app.view.canvas, self.folder / f"{self.count:05d}.png")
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


def main() -> None:
    out = Path(sys.argv[1])
    pygame.display.init()
    pygame.font.init()
    pygame.display.set_mode((1280, 720))
    with tempfile.TemporaryDirectory() as tmp:
        r = Recorder(Path(tmp))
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
        subprocess.run(
            [
                "ffmpeg",
                "-loglevel",
                "error",
                "-y",
                "-framerate",
                "60",
                "-i",
                f"{tmp}/%05d.png",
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
    print(out, r.count, "frames")


if __name__ == "__main__":
    main()
