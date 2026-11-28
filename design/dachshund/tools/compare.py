"""Compare a Pygame render with the mockup screenshot.

    uv run --no-project --with pillow --with numpy python compare.py ref.png ours.png \
        --region name:x,y,w,h ... [--heat heat.png]
Prints, per region, the mean absolute difference (0-255) and the share of pixels that differ
by more than 16 and 64 levels. The heat map paints differences red over a dimmed copy.
"""

import argparse

import numpy as np
from PIL import Image

parser = argparse.ArgumentParser()
parser.add_argument("reference")
parser.add_argument("candidate")
parser.add_argument("--region", action="append", default=[])
parser.add_argument("--heat")
args = parser.parse_args()
a = np.asarray(Image.open(args.reference).convert("RGB")).astype(int)
b = np.asarray(Image.open(args.candidate).convert("RGB")).astype(int)
d = np.abs(a - b).max(axis=2)
regions = [("all", (0, 0, d.shape[1], d.shape[0]))]
for item in args.region:
    name, box = item.split(":")
    regions.append((name, tuple(int(v) for v in box.split(","))))
for name, (x, y, w, h) in regions:
    part = d[y : y + h, x : x + w]
    print(
        f"{name:>10}: mean {part.mean():6.3f}   >16 {np.mean(part > 16) * 100:6.2f}%   "
        f">64 {np.mean(part > 64) * 100:6.2f}%   max {part.max()}"
    )
if args.heat:
    heat = np.clip(d * 3, 0, 255)
    base = (b * 0.35).astype(int)
    base[..., 0] = np.clip(base[..., 0] + heat, 0, 255)
    Image.fromarray(base.astype(np.uint8)).save(args.heat)
