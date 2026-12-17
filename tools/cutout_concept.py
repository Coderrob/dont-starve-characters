"""Cut a character painting out of a uniform background.

    python tools/cutout_concept.py concept.png out.png

The concept has a uniform background and a closed ink outline, so the background
is flood-filled from the image border, plus any enclosed pockets of pure
background colour (between the legs, under the arms). The edge is feathered and
the grey fringe is un-mixed so the figure sits cleanly on any colour.
"""

import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

# Mask values used while flood-filling a greyscale working image.
CANDIDATE = 255  # close enough to the background colour
REACHED = 128  # background reachable from the border
POCKET = 100  # the enclosed pocket being measured

BACKGROUND_DISTANCE = 22  # max channel difference from the background colour
POCKET_DISTANCE = 12  # stricter difference for enclosed pockets
MIN_POCKET = 150  # smaller enclosed pockets are paint, not background
EDGE_MIN, EDGE_MAX = 0.02, 0.98  # alpha range of the feathered edge


def cutout(src: Path | str) -> Image.Image:
    with Image.open(src) as original:
        im = original.convert("RGB")
    a = np.asarray(im).astype(np.int32)
    h, w, _ = a.shape
    border = np.concatenate([a[0], a[-1], a[:, 0], a[:, -1]])
    bg = np.median(border, axis=0)
    dist = np.abs(a - bg).max(axis=2)

    # 1. background reachable from the border
    cand = Image.fromarray(np.where(dist < BACKGROUND_DISTANCE, CANDIDATE, 0).astype(np.uint8))
    for x in range(0, w, 8):
        for y in (0, h - 1):
            if cand.getpixel((x, y)) == CANDIDATE:
                ImageDraw.floodfill(cand, (x, y), REACHED)
    for y in range(0, h, 8):
        for x in (0, w - 1):
            if cand.getpixel((x, y)) == CANDIDATE:
                ImageDraw.floodfill(cand, (x, y), REACHED)
    c = np.asarray(cand)
    bgmask = c == REACHED

    # 2. enclosed pockets that are essentially pure background colour
    tight = Image.fromarray(np.where((dist < POCKET_DISTANCE) & ~bgmask, CANDIDATE, 0).astype(np.uint8))
    t = np.asarray(tight).copy()
    ys, xs = np.nonzero(t == CANDIDATE)
    done = np.zeros_like(t, bool)
    for y, x in zip(ys, xs, strict=True):
        if done[y, x] or tight.getpixel((int(x), int(y))) != CANDIDATE:
            continue
        ImageDraw.floodfill(tight, (int(x), int(y)), POCKET)
        comp = np.asarray(tight) == POCKET
        done |= comp
        if comp.sum() >= MIN_POCKET:
            bgmask |= comp
        tight.paste(0, mask=Image.fromarray((comp * 255).astype(np.uint8)))

    # 3. alpha: figure = not background, feathered by a pixel
    alpha = Image.fromarray(np.where(bgmask, 0, 255).astype(np.uint8))
    alpha = alpha.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(0.8))
    al = np.asarray(alpha).astype(np.float32) / 255

    # un-mix the grey background out of semi-transparent edge pixels
    rgb = a.astype(np.float32)
    edge = (al > EDGE_MIN) & (al < EDGE_MAX)
    fg = (rgb - bg * (1 - al[..., None])) / np.maximum(al[..., None], 0.02)
    rgb[edge] = np.clip(fg[edge], 0, 255)
    out = np.dstack([rgb, al * 255]).astype(np.uint8)
    img = Image.fromarray(out, "RGBA")
    return img.crop(img.getbbox())


def save_cutout(src: Path | str, dst: Path | str) -> None:
    output = Path(dst)
    if Path(src).resolve() == output.resolve():
        raise ValueError("The cutout needs a separate output file")
    output.parent.mkdir(parents=True, exist_ok=True)
    img = cutout(src)
    if not img.width or not img.height:
        raise ValueError(f"No foreground detected in {src}")
    img.save(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    save_cutout(args.source, args.output)
