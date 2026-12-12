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


def cutout(src):
    with Image.open(src) as original:
        im = original.convert("RGB")
    a = np.asarray(im).astype(np.int32)
    h, w, _ = a.shape
    border = np.concatenate([a[0], a[-1], a[:, 0], a[:, -1]])
    bg = np.median(border, axis=0)
    dist = np.abs(a - bg).max(axis=2)

    # 1. background reachable from the border
    cand = Image.fromarray(np.where(dist < 22, 255, 0).astype(np.uint8))
    for x in range(0, w, 8):
        for y in (0, h - 1):
            if cand.getpixel((x, y)) == 255:
                ImageDraw.floodfill(cand, (x, y), 128)
    for y in range(0, h, 8):
        for x in (0, w - 1):
            if cand.getpixel((x, y)) == 255:
                ImageDraw.floodfill(cand, (x, y), 128)
    c = np.asarray(cand)
    bgmask = c == 128

    # 2. enclosed pockets that are essentially pure background colour
    tight = Image.fromarray(np.where((dist < 12) & ~bgmask, 255, 0).astype(np.uint8))
    t = np.asarray(tight).copy()
    ys, xs = np.nonzero(t == 255)
    done = np.zeros_like(t, bool)
    for y, x in zip(ys, xs):
        if done[y, x] or tight.getpixel((int(x), int(y))) != 255:
            continue
        ImageDraw.floodfill(tight, (int(x), int(y)), 100)
        comp = np.asarray(tight) == 100
        done |= comp
        if comp.sum() >= 150:
            bgmask |= comp
        tight.paste(0, mask=Image.fromarray((comp * 255).astype(np.uint8)))

    # 3. alpha: figure = not background, feathered by a pixel
    alpha = Image.fromarray(np.where(bgmask, 0, 255).astype(np.uint8))
    alpha = alpha.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(0.8))
    al = np.asarray(alpha).astype(np.float32) / 255

    # un-mix the grey background out of semi-transparent edge pixels
    rgb = a.astype(np.float32)
    edge = (al > 0.02) & (al < 0.98)
    fg = (rgb - bg * (1 - al[..., None])) / np.maximum(al[..., None], 0.02)
    rgb[edge] = np.clip(fg[edge], 0, 255)
    out = np.dstack([rgb, al * 255]).astype(np.uint8)
    img = Image.fromarray(out, "RGBA")
    return img.crop(img.getbbox())


def save_cutout(src, dst):
    dst = Path(dst)
    if Path(src).resolve() == dst.resolve():
        raise ValueError("The cutout needs a separate output file")
    dst.parent.mkdir(parents=True, exist_ok=True)
    img = cutout(src)
    if not img.width or not img.height:
        raise ValueError(f"No foreground detected in {src}")
    img.save(dst)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    save_cutout(args.source, args.output)
