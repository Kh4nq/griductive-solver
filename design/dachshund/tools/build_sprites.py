"""Render the Pygame sprites from the frozen mockup with headless Chromium.

Each group in tools/sprites.html becomes one PNG atlas plus a JSON index
(name -> [x, y, w, h, ox, oy], where (ox, oy) is the element origin inside the crop).

    .venv/bin/python design/dachshund/tools/build_sprites.py [group ...]
"""

import html
import json
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PAGE = HERE / "sprites.html"
OUT = HERE.parents[2] / "src" / "griductive" / "ui" / "art" / "tabletop"
CHROME = Path.home() / ".cache/ms-playwright/chromium-1254/chrome-linux64/chrome"
DOG_SIZES = (226, 84, 50, 109, 65, 62, 28)
GROUPS = ["felt", "chrome", "tabs", "ui", "chips", "screens", "board3", "board5"] + [
    f"dogs-{s}" for s in DOG_SIZES
]
FLAGS = [
    "--headless=new",
    "--no-sandbox",
    "--disable-gpu",
    "--hide-scrollbars",
    "--force-device-scale-factor=1",
    "--virtual-time-budget=6000",
]


def chrome(*args: str) -> str:
    run = subprocess.run([str(CHROME), *FLAGS, *args], capture_output=True, text=True, timeout=240)
    return run.stdout


def build(group: str) -> None:
    url = f"file://{PAGE}#{group}"
    dom = chrome("--dump-dom", url)
    found = re.search(r'<pre id="manifest">(.*?)</pre>', dom, re.S)
    data = json.loads(html.unescape(found.group(1)))
    shot = OUT / f"{group}.png"
    chrome(
        "--default-background-color=00000000",
        f"--window-size={data['width']},{data['height']}",
        f"--screenshot={shot}",
        url,
    )
    index = {s["name"]: [s["x"], s["y"], s["w"], s["h"], s["ox"], s["oy"]] for s in data["sprites"]}
    for s in data["sprites"]:
        extra = {k: s[k] for k in ("bw", "bh", "meta") if k in s}
        if extra:
            index[s["name"]].append(extra)
    (OUT / f"{group}.json").write_text(json.dumps(index, separators=(",", ":")))
    print(group, len(index), "sprites", shot.stat().st_size // 1024, "KB")


if __name__ == "__main__":
    os.environ.setdefault("TZ", "UTC")
    OUT.mkdir(parents=True, exist_ok=True)
    for name in sys.argv[1:] or GROUPS:
        build(name)
