#!/usr/bin/env python3
"""Turn a photo into scripts/portrait.txt, the ASCII portrait on the boot screen.

LOCAL ONLY. Needs Pillow (pip install pillow); the Profile workflow never runs it.

    python scripts/make_portrait.py path/to/photo.jpg [--cols 80]
    python scripts/make_portrait.py path/to/photo.jpg --both

--both writes portrait-dark.txt (bright = dense) and portrait-light.txt
(inverted, dark = dense) beside --out instead of a single file.

80 columns (the default) fills the portrait screen and still reads as a face
at the size GitHub shows the card. For a low-contrast or busy photo, try
--style blocks --cols 64 instead.

The photo is only read, never copied. Keep it outside this repository and
commit just the resulting scripts/portrait.txt.

Steps: crop to a centred square, convert to greyscale, stretch and boost the
contrast, then map each cell's brightness to a character. The dark theme
draws the portrait in a light colour on a dark screen, so bright areas get
the dense characters; the light theme draws the inverted file (see --both)
in dark ink on a light screen.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUT = ROOT / "scripts" / "portrait.txt"

# A character cell on the boot screen is 0.6 em wide. ASCII rows are drawn
# 1.2 em tall and block rows 1.3 em (see ADV, PORTRAIT_LH and BLOCK_LH in
# build_profile.py). Rows are scaled by this so a square photo stays square.
CELL_ASPECT = {"ascii": 0.6 / 1.2, "blocks": 0.6 / 1.3}

RAMPS = {
    "ascii": " .:-=+*#%@",         # dark -> bright
    "blocks": " ░▒▓█",  # space, light/medium/dark shade, full block
}
IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".heic", ".tif", ".tiff"}


def render(img, cols: int, rows: int, ramp: str, invert: bool, gamma: float) -> list[str]:
    """Map each cell of the resized greyscale image to a ramp character."""
    top = len(ramp) - 1
    lines = []
    for y in range(rows):
        row = []
        for x in range(cols):
            v = img.getpixel((x, y)) / 255
            if invert:
                v = 1 - v
            v = v ** gamma
            row.append(ramp[min(top, int(v * len(ramp)))])
        lines.append("".join(row).rstrip())
    return lines


def main() -> int:
    ap = argparse.ArgumentParser(description="Convert a photo to scripts/portrait.txt.")
    ap.add_argument("photo", help="path to the photo (keep it outside the repo)")
    ap.add_argument("--cols", type=int, default=80, help="width in characters (default 80)")
    ap.add_argument("--style", choices=sorted(RAMPS), default="ascii",
                    help="character set (default ascii; blocks suits low-contrast photos)")
    ap.add_argument("--contrast", type=float, default=1.5,
                    help="contrast boost after auto-levels (default 1.5)")
    ap.add_argument("--gamma", type=float, default=1.0,
                    help="above 1 darkens mid-tones, below 1 lightens them (default 1.0)")
    ap.add_argument("--invert", action="store_true",
                    help="swap dark and bright (try it for a light background)")
    ap.add_argument("--out", default=str(DEFAULT_OUT), help="output text file")
    ap.add_argument("--both", action="store_true",
                    help="write portrait-dark.txt (bright = dense) and portrait-light.txt "
                         "(inverted) next to --out in one run; --invert is ignored")
    args = ap.parse_args()

    try:
        from PIL import Image, ImageEnhance, ImageOps
    except ImportError:
        print("Pillow is needed: pip install pillow", file=sys.stderr)
        return 1

    if not 8 <= args.cols <= 160:
        print("--cols must be between 8 and 160", file=sys.stderr)
        return 1
    if args.gamma <= 0 or args.contrast <= 0:
        print("--gamma and --contrast must be above 0", file=sys.stderr)
        return 1
    photo = Path(args.photo).expanduser().resolve()
    if not photo.is_file():
        print(f"no such file: {photo}", file=sys.stderr)
        return 1
    out = Path(args.out).expanduser().resolve()
    if out.suffix.lower() in IMAGE_SUFFIXES:
        print(f"refusing to write an image path: {out}", file=sys.stderr)
        return 1
    if ROOT in photo.parents:
        print("warning: the photo is inside the repository. Move it out, or at least "
              "never commit it.", file=sys.stderr)

    img = ImageOps.exif_transpose(Image.open(photo)).convert("L")
    w, h = img.size
    side = min(w, h)
    img = img.crop(((w - side) // 2, (h - side) // 2, (w - side) // 2 + side, (h - side) // 2 + side))
    img = ImageOps.autocontrast(img, cutoff=2)
    img = ImageEnhance.Contrast(img).enhance(args.contrast)

    rows = max(1, round(args.cols * CELL_ASPECT[args.style]))
    lanczos = getattr(getattr(Image, "Resampling", Image), "LANCZOS")
    img = img.resize((args.cols, rows), lanczos)

    ramp = RAMPS[args.style]
    if args.both:
        targets = [(out.parent / "portrait-dark.txt", False),
                   (out.parent / "portrait-light.txt", True)]
    else:
        targets = [(out, args.invert)]
    out.parent.mkdir(parents=True, exist_ok=True)
    for path, invert in targets:
        lines = render(img, args.cols, rows, ramp, invert, args.gamma)
        path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
        print(f"wrote {path} ({args.cols} x {rows})")
    print("next: python scripts/build_profile.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
