"""Render the Pygame sprites from the frozen mockup with headless Chromium.

Each group in tools/sprites.html becomes one PNG atlas plus a JSON index
(name -> [x, y, w, h, ox, oy], where (ox, oy) is the element origin inside the crop).

    .venv/bin/python design/dachshund/tools/build_sprites.py [group ...]

With --sharp the groups are drawn at twice the size into art/tabletop/2x/, which the game
scales down for windows larger than 1280×720. Run that after the 1x build:

    uv run --no-project --with pillow --with numpy python \
        design/dachshund/tools/build_sprites.py --sharp [group ...]
"""

import html
import io
import json
import os
import re
import subprocess
import sys
import tempfile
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
    "--virtual-time-budget=6000",
]


def chrome(*args: str, factor: int = 1) -> str:
    flags = [*FLAGS, f"--force-device-scale-factor={factor}"]
    run = subprocess.run([str(CHROME), *flags, *args], capture_output=True, text=True, timeout=600)
    return run.stdout


def shoot(group: str, shot: Path, factor: int = 1) -> dict:
    """Screenshot a group's sheet and return its manifest (in CSS pixels). Text lays out a
    little differently at 2x, so the manifest is read at the same factor as the screenshot."""
    url = f"file://{PAGE}#{group}"
    dom = chrome("--dump-dom", url, factor=factor)
    found = re.search(r'<pre id="manifest">(.*?)</pre>', dom, re.S)
    data = json.loads(html.unescape(found.group(1)))
    chrome(
        "--default-background-color=00000000",
        f"--window-size={data['width']},{data['height']}",
        f"--screenshot={shot}",
        url,
        factor=factor,
    )
    return data


def build(group: str) -> None:
    shot = OUT / f"{group}.png"
    data = shoot(group, shot)
    index = {s["name"]: [s["x"], s["y"], s["w"], s["h"], s["ox"], s["oy"]] for s in data["sprites"]}
    for s in data["sprites"]:
        extra = {k: s[k] for k in ("bw", "bh", "meta") if k in s}
        if extra:
            index[s["name"]].append(extra)
    (OUT / f"{group}.json").write_text(json.dumps(index, separators=(",", ":")))
    print(group, len(index), "sprites", shot.stat().st_size // 1024, "KB")


def bleed(pixels, passes: int = 4):
    """Give the transparent pixels around a sprite the colour of their painted neighbours, so
    scaling it down does not darken its edges."""
    import numpy as np

    colour = pixels[..., :3].astype(np.uint32)
    known = pixels[..., 3] > 0
    for _ in range(passes):
        total = np.zeros_like(colour)
        count = np.zeros(known.shape, np.uint32)
        for shift in ((1, 0), (-1, 0), (1, 1), (-1, 1)):
            near = np.roll(known, *shift)
            total += np.roll(colour, *shift) * near[..., None]
            count += near
        fill = ~known & (count > 0)
        colour[fill] = total[fill] // count[fill][:, None]
        known = known | fill
    pixels[..., :3] = colour
    return pixels


def build_sharp(group: str) -> None:
    """The group at 2x, one PNG per sprite cropped to its painted pixels, concatenated into
    <group>.pack so the game decodes only the sprites it shows. The index is
    name -> [offset, length, dx, dy], (dx, dy) placing the crop inside the 2x cell."""
    import numpy as np
    from PIL import Image

    Image.MAX_IMAGE_PIXELS = None
    out = OUT / "2x"
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as folder:
        shot = Path(folder) / "sheet.png"
        data = shoot(group, shot, factor=2)
        sheet = Image.open(shot).convert("RGBA")
    assert sheet.size == (2 * data["width"], 2 * data["height"]), (group, sheet.size)
    if group == "felt":  # one opaque picture
        sheet.save(out / "felt.png", compress_level=9)
        print(group, "2x", (out / "felt.png").stat().st_size // 1024, "KB")
        return
    one = json.loads((OUT / f"{group}.json").read_text(encoding="utf-8"))
    assert {s["name"] for s in data["sprites"]} == set(one), f"{group}: build 1x first"
    pack, index, lost = io.BytesIO(), {}, []
    for s in data["sprites"]:
        box = (2 * s["x"], 2 * s["y"], 2 * (s["x"] + s["w"]), 2 * (s["y"] + s["h"]))
        cell = sheet.crop(box)
        painted = cell.getchannel("A").getbbox() or (0, 0, 1, 1)
        left, top = max(0, painted[0] - 4), max(0, painted[1] - 4)
        right = min(cell.width, painted[2] + 4)
        bottom = min(cell.height, painted[3] + 4)
        crop = bleed(np.array(cell.crop((left, top, right, bottom))))
        start = pack.tell()
        Image.fromarray(crop, "RGBA").save(pack, "PNG", compress_level=9)
        index[s["name"]] = [start, pack.tell() - start, left, top]
        # the game keeps the 1x cell as the sprite's geometry: report what would not fit
        w, h = one[s["name"]][2:4]
        if painted[2] > 2 * w or painted[3] > 2 * h:
            lost.append((s["name"], max(painted[2] - 2 * w, painted[3] - 2 * h)))
    (out / f"{group}.pack").write_bytes(pack.getvalue())
    (out / f"{group}.json").write_text(json.dumps(index, separators=(",", ":")))
    print(group, "2x", len(index), "sprites", len(pack.getvalue()) // 1024, "KB")
    if lost:
        print("  painted beyond the 1x cell (2x px):", lost[:8], len(lost))


if __name__ == "__main__":
    os.environ.setdefault("TZ", "UTC")
    OUT.mkdir(parents=True, exist_ok=True)
    arguments = sys.argv[1:]
    make = build_sharp if "--sharp" in arguments else build
    for name in [a for a in arguments if a != "--sharp"] or GROUPS:
        make(name)
