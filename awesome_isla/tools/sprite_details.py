"""Detail pass for Awesome Isla's in-game body parts.

The template parts are flat, single-colour shapes. These functions add the
Don't Starve finish on top of the recoloured parts: pen-hatched shading,
rim shadow and highlight, and clothing details (ribbed collar, raglan seams
with stitches, hem stitching, folds, ribbed cuffs, shoe soles and laces,
knee creases, knuckle creases). Everything is clipped to the part's own
silhouette, so pivots and outlines stay exactly as in the template.
"""

import itertools
import math
import random
from collections.abc import Sequence
from dataclasses import dataclass, replace
from typing import NamedTuple

import numpy as np
from numpy.typing import NDArray
from PIL import Image, ImageDraw, ImageFilter

# Letter strokes on a unit box (x right, y down) for the letters on the shirt.
GLYPHS = {
    "I": [[(0.5, 0.0), (0.5, 1.0)], [(0.2, 0.0), (0.8, 0.0)], [(0.2, 1.0), (0.8, 1.0)]],
    "S": [
        [
            (0.95, 0.18),
            (0.75, 0.02),
            (0.4, 0.0),
            (0.12, 0.12),
            (0.08, 0.32),
            (0.3, 0.47),
            (0.7, 0.55),
            (0.92, 0.7),
            (0.88, 0.9),
            (0.6, 1.0),
            (0.25, 0.98),
            (0.04, 0.82),
        ]
    ],
    "L": [[(0.1, 0.0), (0.1, 1.0), (0.9, 1.0)]],
    "A": [[(0.0, 1.0), (0.5, 0.0), (1.0, 1.0)], [(0.22, 0.62), (0.78, 0.62)]],
}


SS = 4
INK = (22, 16, 14)

Color = Sequence[int]
Point = tuple[float, float]
# Left x, top y, right x, bottom y (inclusive).
Box = tuple[int, int, int, int]


class Tee(NamedTuple):
    """The tee's colours: its body, the raglan yokes, their stitching and the shirt text."""

    body: Color
    yoke: Color
    stitching: Color
    letters: Color


@dataclass(frozen=True)
class Hatching:
    """Pen hatching over one side of a shape, and the share of the shape it covers."""

    side: str = "right"
    spacing: float = 4.0
    angle: float = 65
    width: float = 1.1
    frac: float = 0.4
    alpha: int = 210


PEN = Hatching()
# The hatching volume() adds over a whole part.
BODY_HATCH = Hatching(width=1.0, frac=0.38)


# --------------------------------------------------------------------------- #
# masks and pixel helpers
# --------------------------------------------------------------------------- #
def _alpha(img: Image.Image) -> NDArray[np.uint8]:
    return np.asarray(img.getchannel("A"))


def silhouette(img: Image.Image) -> NDArray[np.bool_]:
    """Return a mask of the pixels that are mostly opaque (alpha above 128)."""
    return _alpha(img) > 128


def erode(mask: NDArray[np.bool_], px: int) -> NDArray[np.bool_]:
    """Return the mask shrunk by PX pixels on every side."""
    if px <= 0:
        return mask
    m = Image.fromarray((mask * 255).astype(np.uint8), "L").filter(ImageFilter.MinFilter(px * 2 + 1))
    return np.asarray(m) > 0


def interior(img: Image.Image, px: int = 3) -> NDArray[np.bool_]:
    """Return the silhouette minus the ink outline: where fills and details may go."""
    a = np.asarray(img.convert("RGBA")).astype(np.int32)
    sil = a[:, :, 3] > 128
    not_ink = a[:, :, :3].max(2) > 70
    return erode(sil, px) & erode(not_ink | ~sil, 1) | (erode(sil, px + 2))


def flatten(img: Image.Image, color: Color, px: int = 3) -> tuple[Image.Image, NDArray[np.bool_]]:
    """Paint the interior one flat colour (drops template fringes, hearts, etc.)."""
    a = np.asarray(img.convert("RGBA")).copy()
    m = interior(img, px)
    a[m, :3] = color
    return Image.fromarray(a, "RGBA"), m


def shade_px(img: Image.Image, mask: NDArray[np.bool_], factor: float) -> Image.Image:
    """Return the image with the colour of the masked pixels multiplied by FACTOR (below 1 darkens)."""
    a = np.asarray(img).copy().astype(np.float32)
    a[mask, :3] = np.clip(a[mask, :3] * factor, 0, 255)
    return Image.fromarray(a.astype(np.uint8), "RGBA")


def darker(c: Color, f: float = 0.62) -> tuple[int, ...]:
    """Return the colour with each channel scaled down by F."""
    return tuple(int(v * f) for v in c)


def lighter(c: Color, f: float = 0.35) -> tuple[int, ...]:
    """Return the colour moved F of the way toward white."""
    return tuple(int(v + (255 - v) * f) for v in c)


def bbox(mask: NDArray[np.bool_]) -> Box | None:
    """Return the (left, top, right, bottom) of the mask's set pixels, or None if it is empty."""
    ys, xs = np.nonzero(mask)
    if not len(xs):
        return None
    return int(np.min(xs)), int(np.min(ys)), int(np.max(xs)), int(np.max(ys))


# --------------------------------------------------------------------------- #
# supersampled overlay, clipped to a mask
# --------------------------------------------------------------------------- #
class Layer:
    """A transparent drawing layer, drawn at a higher resolution then shrunk, to put strokes on a sprite."""

    def __init__(self, size: tuple[int, int], seed: int = 0) -> None:
        """Make an empty layer for an image of SIZE; SEED sets the random jitter."""
        self.size = size
        self.r = random.Random(seed)  # noqa: S311 - seeded jitter so the art is reproducible, not security
        self.img = Image.new("RGBA", (size[0] * SS, size[1] * SS))
        self.d = ImageDraw.Draw(self.img)

    def line(self, pts: Sequence[Point], color: Color, width: float = 1.4, alpha: int = 255) -> None:
        """Draw a smooth line through PTS (in sprite pixels)."""
        self.d.line(
            [(x * SS, y * SS) for x, y in pts],
            fill=(*color, alpha),
            width=max(1, int(width * SS)),
            joint="curve",
        )

    def poly(self, pts: Sequence[Point], color: Color, alpha: int = 255) -> None:
        """Draw a filled polygon through PTS (in sprite pixels)."""
        self.d.polygon([(x * SS, y * SS) for x, y in pts], fill=(*color, alpha))

    def apply(self, img: Image.Image, mask: NDArray[np.bool_]) -> Image.Image:
        """Return a copy of IMG with this layer drawn on top, only where MASK is set."""
        lay = self.img.resize(self.size, Image.Resampling.LANCZOS)
        a = np.asarray(lay).copy()
        a[:, :, 3] = (a[:, :, 3].astype(np.float32) * mask).astype(np.uint8)
        out = img.copy()
        out.alpha_composite(Image.fromarray(a, "RGBA"))
        return out


def hatch(
    img: Image.Image, mask: NDArray[np.bool_], color: Color, style: Hatching = PEN, seed: int = 0
) -> Image.Image:
    """Draw pen hatching over one side of the mask."""
    bb = bbox(mask)
    if bb is None:
        return img
    x0, y0, x1, y1 = bb
    lay = Layer(img.size, seed)
    sel = np.zeros_like(mask)
    frac = style.frac
    split = x1 - (x1 - x0) * frac if style.side == "right" else x0 + (x1 - x0) * frac
    xs = np.arange(mask.shape[1])[None, :]
    sel = mask & ((xs >= split) if style.side == "right" else (xs <= split))
    ca, sa = math.cos(math.radians(style.angle)), math.sin(math.radians(style.angle))
    span = (y1 - y0) + (x1 - x0)
    t: float = -span
    while t < span:
        bx = x0 + t
        jitter = lay.r.uniform(-0.6, 0.6)
        lay.line(
            [(bx + jitter, y0 - 2), (bx + ca * span + jitter, y0 - 2 + sa * span)],
            color,
            style.width * lay.r.uniform(0.8, 1.2),
            style.alpha,
        )
        t += style.spacing * lay.r.uniform(0.85, 1.25)
    return lay.apply(img, sel)


def volume(
    img: Image.Image,
    mask: NDArray[np.bool_],
    fill: Color,
    seed: int = 0,
    hatching: Hatching | None = BODY_HATCH,
) -> Image.Image:
    """Add a rim shadow on the right/bottom, a soft highlight on the left, plus hatching."""
    bb = bbox(mask)
    if bb is None:
        return img
    x0, _, x1, _ = bb
    cx = (x0 + x1) / 2
    xs = np.arange(mask.shape[1])[None, :]
    rim = mask & ~erode(mask, 3)
    img = shade_px(img, rim & (xs > cx), 0.82)
    hl = mask & ~erode(mask, 2) & (xs < x0 + (x1 - x0) * 0.3)
    img = shade_px(img, hl, 1.12)
    if hatching is not None and (x1 - x0) > 6:
        img = hatch(img, mask, darker(fill, 0.55), hatching, seed)
    return img


def column_bottoms(mask: NDArray[np.bool_]) -> dict[int, tuple[int, int]]:
    """Return, for each column of the mask, its top-most and bottom-most set rows."""
    out = {}
    for x in range(mask.shape[1]):
        ys = np.nonzero(mask[:, x])[0]
        if len(ys):
            out[x] = (int(np.min(ys)), int(np.max(ys)))
    return out


def stitch_line(
    lay: Layer, pts: Sequence[Point], color: Color, pattern: Point = (2.2, 2.0), width: float = 1.1
) -> None:
    """Draw a dashed stitch along pts; pattern is the (dash, gap) length."""
    dash, gap = pattern
    acc, on = 0.0, True
    for (xa, ya), (xb, yb) in itertools.pairwise(pts):
        seg = math.hypot(xb - xa, yb - ya)
        if seg == 0:
            continue
        pos = 0.0
        while pos < seg:
            step = min((dash if on else gap) - acc, seg - pos)
            if on:
                t0, t1 = pos / seg, (pos + step) / seg
                lay.line(
                    [(xa + (xb - xa) * t0, ya + (yb - ya) * t0), (xa + (xb - xa) * t1, ya + (yb - ya) * t1)],
                    color,
                    width,
                )
            pos += step
            acc += step
            if acc >= (dash if on else gap) - 1e-6:
                acc, on = 0.0, not on


def hem(
    img: Image.Image, mask: NDArray[np.bool_], color: Color, inset: int = 4, seed: int = 0
) -> Image.Image:
    """Draw dashed stitching following the bottom edge."""
    cols = column_bottoms(mask)
    xs = sorted(cols)
    if len(xs) < 6:
        return img
    pts = [(x, cols[x][1] - inset) for x in xs[2:-2]]
    lay = Layer(img.size, seed)
    stitch_line(lay, pts, color)
    return lay.apply(img, mask)


def folds(  # noqa: PLR0913 - a drawing recipe's knobs; from_bottom is keyword-only
    img: Image.Image,
    mask: NDArray[np.bool_],
    color: Color,
    n: int = 3,
    seed: int = 0,
    *,
    from_bottom: bool = True,
) -> Image.Image:
    """Return the image with N short curved fold lines drawn in the mask, from the bottom (or top)."""
    bb = bbox(mask)
    if bb is None:
        return img
    x0, y0, x1, y1 = bb
    r = random.Random(seed)  # noqa: S311 - seeded jitter so the art is reproducible, not security
    lay = Layer(img.size, seed)
    for i in range(n):
        x = x0 + (x1 - x0) * (i + 1) / (n + 1) + r.uniform(-2, 2)
        ya = y1 - 2 if from_bottom else y0 + 2
        yb = ya - (y1 - y0) * r.uniform(0.25, 0.45) * (1 if from_bottom else -1)
        lay.line(
            [(x, ya), (x + r.uniform(-2, 2), (ya + yb) / 2), (x + r.uniform(-1.5, 1.5), yb)], color, 1.2, 200
        )
    return lay.apply(img, mask)


# --------------------------------------------------------------------------- #
# per-part details
# --------------------------------------------------------------------------- #
def torso(img: Image.Image, idx: int, tee: Tee, shirt_text: str) -> Image.Image:
    """Draw the tee's front/back: the body colour, with the yokes and stitching."""
    grey, maroon, maroon_lt, letter = tee
    front = idx in (0, 1, 2, 3, 4, 5)
    img, m = flatten(img, grey)
    bb = bbox(m)
    if bb is None:
        return img
    x0, y0, x1, y1 = bb
    w = x1 - x0
    cx = (x0 + x1) / 2
    lay = Layer(img.size, idx)
    # raglan shoulder yokes in maroon with an inked, stitched seam
    for side in (-1, 1):
        edge = x0 if side < 0 else x1
        tri = [
            (edge - side * 2, y0 - 2),
            (cx + side * w * 0.12, y0 - 2),
            (edge - side * 1, y0 + (y1 - y0) * 0.42),
        ]
        lay.poly(tri, maroon)
        seam = [(cx + side * w * 0.12, y0 + 1), (edge - side * 1, y0 + (y1 - y0) * 0.42)]
        lay.line(seam, INK, 1.5)
        mid = [
            ((seam[0][0] * (1 - t) + seam[1][0] * t), (seam[0][1] * (1 - t) + seam[1][1] * t))
            for t in (0.2, 0.4, 0.6, 0.8)
        ]
        for sx, sy in mid:
            lay.line([(sx - side * 2.5, sy - 1), (sx + side * 0.5, sy + 1.5)], maroon_lt, 1.0)
    # ribbed collar
    dip = 4 if front else 1.5
    collar_top = [
        (x0 + w * 0.22 + i * w * 0.56 / 10, y0 + 1 + dip * math.sin(math.pi * i / 10)) for i in range(11)
    ]
    for px, py in collar_top:
        lay.line([(px, py - 1), (px, py + 4)], maroon, 3.2)
    lay.line([(x, y + 4.5) for x, y in collar_top], INK, 1.3)
    for px, py in collar_top[1:-1]:
        lay.line([(px, py), (px, py + 3.5)], darker(maroon, 0.6), 0.8)
    if front and shirt_text:
        # the shirt text, hand-lettered in an arc across the chest (same glyphs as the portrait)
        n = len(shirt_text)
        h = max(5.0, w * 0.21)
        lw, gap = h * 0.55, h * 0.29
        x = cx - (n * lw + (n - 1) * gap) / 2 + (2 if idx in (4, 5) else 0)
        top = y0 + (y1 - y0) * 0.32
        for i, ch in enumerate(shirt_text):
            k = i - (n - 1) / 2
            y = top + k * k * h * 0.06
            for stroke in GLYPHS.get(ch, []):  # bold purple varsity letters, as in the concept art
                pts = [(x + px * lw, y + py * h) for px, py in stroke]
                lay.line(pts, letter, max(1.4, h * 0.26))
            x += lw + gap
    img = lay.apply(img, m)
    img = folds(img, m, darker(grey, 0.55), 2, idx)
    img = hem(img, m, darker(grey, 0.62), 3, idx)
    return volume(img, m, grey, idx)


def torso_pelvis(img: Image.Image, idx: int, color: Color) -> Image.Image:
    """Draw the hips of her jeans (waistband stitching along the top)."""
    img, m = flatten(img, color)
    img = folds(img, m, darker(color, 0.55), 2, idx + 20, from_bottom=False)
    img = hem(img, m, lighter(color, 0.3), 3, idx)
    return volume(img, m, color, idx + 20)


def skirt(img: Image.Image, idx: int, grey: Color) -> Image.Image:
    """Turn the template tutu into the flared hem of her long tee."""
    img, m = flatten(img, grey, px=2)
    img = folds(img, m, darker(grey, 0.5), 5, idx + 40)
    img = hem(img, m, darker(grey, 0.6), 3, idx)
    return volume(img, m, grey, idx + 40)


def sleeve_upper(img: Image.Image, idx: int, maroon: Color, maroon_lt: Color) -> Image.Image:
    """Draw the upper sleeve: flat maroon with a raglan seam stitched down the arm, then hatched shading."""
    img, m = flatten(img, maroon)
    bb = bbox(m)
    if bb is None:
        return img
    x0, y0, x1, y1 = bb
    lay = Layer(img.size, idx)
    if (y1 - y0) > 12:  # raglan seam stitched down the arm
        sx = x0 + (x1 - x0) * 0.3
        stitch_line(lay, [(sx, y0 + 2), (sx + 1, y1 - 2)], maroon_lt, (2.0, 1.8), 1.0)
        lay.line([(sx - 1.5, y0 + 2), (sx - 0.5, y1 - 2)], darker(maroon, 0.5), 0.9)
    img = lay.apply(img, m)
    return volume(img, m, maroon, idx + 60, replace(BODY_HATCH, spacing=3.5))


def sleeve_lower(img: Image.Image, idx: int, pivot: Point, maroon: Color, maroon_lt: Color) -> Image.Image:
    """Draw the forearm sleeve with a ribbed cuff at the end farthest from the elbow pivot."""
    img, m = flatten(img, maroon)
    ys, xs = np.nonzero(m)
    if not len(xs):
        return img
    px, py = pivot
    d = np.hypot(xs - px, ys - py)
    far = np.max(d)
    cuff_len = min(7.0, (far - np.min(d)) * 0.3)
    a = np.asarray(img).copy()
    cuff = d > far - cuff_len
    a[ys[cuff], xs[cuff], :3] = maroon_lt
    # ribs: alternate darker stripes across the cuff, running toward the pivot
    ang = np.arctan2(ys - py, xs - px)
    ribs = cuff & ((np.floor(ang * far / 2.6).astype(int) % 2) == 0)
    a[ys[ribs], xs[ribs], :3] = darker(maroon_lt, 0.78)
    edge = (d > far - cuff_len - 1.1) & (d <= far - cuff_len + 0.3)
    a[ys[edge], xs[edge], :3] = INK
    img = Image.fromarray(a, "RGBA")
    return volume(img, m, maroon, idx + 80, replace(BODY_HATCH, spacing=3.5))


def hand(img: Image.Image, idx: int, skin: Color) -> Image.Image:
    """Draw a hand in the skin colour with shaded right side and a knuckle crease."""
    m = interior(img, 2)
    img = volume(img, m, skin, idx + 100, hatching=None)
    # soft shading toward the right side for roundness
    bb = bbox(m)
    if bb is None:
        return img
    x0, y0, x1, y1 = bb
    xs = np.arange(m.shape[1])[None, :]
    img = shade_px(img, m & (xs > x0 + (x1 - x0) * 0.68), 0.92)
    lay = Layer(img.size, idx)
    if (x1 - x0) > 14 and (y1 - y0) > 12:  # knuckle crease
        cy = y0 + (y1 - y0) * 0.38
        lay.line(
            [(x0 + (x1 - x0) * 0.3, cy), ((x0 + x1) / 2, cy + 1.2), (x0 + (x1 - x0) * 0.7, cy)],
            darker(skin, 0.72),
            1.0,
            220,
        )
    return lay.apply(img, m)


def foot(img: Image.Image, idx: int, shoe: Color) -> Image.Image:
    """Draw a sneaker: white rubber sole along the bottom, white laces, a toe-cap line."""
    m = interior(img, 2)
    cols = column_bottoms(m)
    bb = bbox(m)
    if bb is None:  # no interior: no columns either
        return img
    a = np.asarray(img).copy()
    sole_h = 3
    for x, (top, bot) in cols.items():
        if bot - top < 4:
            continue
        a[bot - sole_h + 1 : bot + 1, x, :3] = (242, 238, 232)
        a[bot - sole_h, x, :3] = INK
    img = Image.fromarray(a, "RGBA")
    x0, y0, x1, y1 = bb
    lay = Layer(img.size, idx)
    cx = (x0 + x1) / 2
    w, h = x1 - x0, y1 - y0
    if w > 10 and h > 7:
        for k in range(2):  # laces: two little white crosses
            lx = cx - 2 + k * 4
            ly = y0 + 2.5
            lay.line([(lx - 1.6, ly - 1.2), (lx + 1.6, ly + 1.2)], (250, 250, 250), 1.1)
            lay.line([(lx - 1.6, ly + 1.2), (lx + 1.6, ly - 1.2)], (250, 250, 250), 1.1)
        tx = x1 - w * 0.3
        lay.line([(tx, y0 + h * 0.25), (tx - 1, y1 - sole_h - 1)], darker(shoe, 0.55), 1.0)
    img = lay.apply(img, m)
    return volume(img, m & erode(m, 0), shoe, idx + 120, hatching=None)


def leg(img: Image.Image, idx: int, legging: Color) -> Image.Image:
    """Draw a leg in the legging colour with hatching, a knee crease and a light edge stroke."""
    m = interior(img, 2)
    bb = bbox(m)
    if bb is None:
        return img
    x0, y0, _, y1 = bb
    img = volume(img, m, legging, idx + 140, replace(BODY_HATCH, spacing=3.2, frac=0.45))
    lay = Layer(img.size, idx)
    ys, xs = np.nonzero(m)
    order = np.argsort(ys)
    mid = order[len(order) // 2]
    kx, ky = int(xs[mid]), int(ys[mid])
    lay.line([(kx - 3, ky - 0.5), (kx, ky + 1), (kx + 3, ky - 0.5)], darker(legging, 0.5), 1.1)
    lay.line([(x0 + 2, y0 + 3), (x0 + 2.5, y1 - 3)], lighter(legging, 0.25), 1.0, 160)
    return lay.apply(img, m)
