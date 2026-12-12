"""Detail pass for Awesome Isla's in-game body parts.

The template parts are flat, single-colour shapes. These functions add the
Don't Starve finish on top of the recoloured parts: pen-hatched shading,
rim shadow and highlight, and clothing details (ribbed collar, raglan seams
with stitches, hem stitching, folds, ribbed cuffs, shoe soles and laces,
knee creases, knuckle creases). Everything is clipped to the part's own
silhouette, so pivots and outlines stay exactly as in the template.
"""
import math
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter


# Letters printed on the front of the shirt. Only letters drawn in GLYPHS below can be used;
# "" gives a plain shirt.
SHIRT_TEXT = "ISLA"

# Letter strokes on a unit box (x right, y down) for the letters on the shirt.
GLYPHS = {
    "I": [[(0.5, 0.0), (0.5, 1.0)], [(0.2, 0.0), (0.8, 0.0)], [(0.2, 1.0), (0.8, 1.0)]],
    "S": [[(0.95, 0.18), (0.75, 0.02), (0.4, 0.0), (0.12, 0.12), (0.08, 0.32), (0.3, 0.47),
           (0.7, 0.55), (0.92, 0.7), (0.88, 0.9), (0.6, 1.0), (0.25, 0.98), (0.04, 0.82)]],
    "L": [[(0.1, 0.0), (0.1, 1.0), (0.9, 1.0)]],
    "A": [[(0.0, 1.0), (0.5, 0.0), (1.0, 1.0)], [(0.22, 0.62), (0.78, 0.62)]],
}


SS = 4
INK = (22, 16, 14)


# --------------------------------------------------------------------------- #
# masks and pixel helpers
# --------------------------------------------------------------------------- #
def _alpha(img):
    return np.asarray(img.getchannel("A"))


def silhouette(img):
    return _alpha(img) > 128


def erode(mask, px):
    if px <= 0:
        return mask
    m = Image.fromarray((mask * 255).astype(np.uint8), "L").filter(ImageFilter.MinFilter(px * 2 + 1))
    return np.asarray(m) > 0


def interior(img, px=3):
    """Silhouette minus the ink outline: where fills and details may go."""
    a = np.asarray(img.convert("RGBA")).astype(np.int32)
    sil = a[:, :, 3] > 128
    not_ink = a[:, :, :3].max(2) > 70
    return erode(sil, px) & erode(not_ink | ~sil, 1) | (erode(sil, px + 2))


def flatten(img, color, px=3):
    """Paint the interior one flat colour (drops template fringes, hearts, etc.)."""
    a = np.asarray(img.convert("RGBA")).copy()
    m = interior(img, px)
    a[m, :3] = color
    return Image.fromarray(a, "RGBA"), m


def shade_px(img, mask, factor):
    a = np.asarray(img).copy().astype(np.float32)
    a[mask, :3] = np.clip(a[mask, :3] * factor, 0, 255)
    return Image.fromarray(a.astype(np.uint8), "RGBA")


def darker(c, f=0.62):
    return tuple(int(v * f) for v in c)


def lighter(c, f=0.35):
    return tuple(int(v + (255 - v) * f) for v in c)


def bbox(mask):
    ys, xs = np.nonzero(mask)
    if not len(xs):
        return None
    return xs.min(), ys.min(), xs.max(), ys.max()


# --------------------------------------------------------------------------- #
# supersampled overlay, clipped to a mask
# --------------------------------------------------------------------------- #
class Layer:
    def __init__(self, size, seed=0):
        self.size = size
        self.r = random.Random(seed)
        self.img = Image.new("RGBA", (size[0] * SS, size[1] * SS))
        self.d = ImageDraw.Draw(self.img)

    def line(self, pts, color, width=1.4, alpha=255):
        self.d.line([(x * SS, y * SS) for x, y in pts], fill=tuple(color) + (alpha,),
                    width=max(1, int(width * SS)), joint="curve")

    def poly(self, pts, color, alpha=255):
        self.d.polygon([(x * SS, y * SS) for x, y in pts], fill=tuple(color) + (alpha,))

    def apply(self, img, mask):
        lay = self.img.resize(self.size, Image.LANCZOS)
        a = np.asarray(lay).copy()
        a[:, :, 3] = (a[:, :, 3].astype(np.float32) * mask).astype(np.uint8)
        out = img.copy()
        out.alpha_composite(Image.fromarray(a, "RGBA"))
        return out


def hatch(img, mask, color, side="right", spacing=4.0, angle=65, width=1.1, frac=0.4, seed=0, alpha=210):
    """Pen hatching over one side of the mask."""
    bb = bbox(mask)
    if bb is None:
        return img
    x0, y0, x1, y1 = bb
    lay = Layer(img.size, seed)
    sel = np.zeros_like(mask)
    split = x1 - (x1 - x0) * frac if side == "right" else x0 + (x1 - x0) * frac
    xs = np.arange(mask.shape[1])[None, :]
    sel = mask & ((xs >= split) if side == "right" else (xs <= split))
    ca, sa = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    L = (y1 - y0) + (x1 - x0)
    t = -L
    while t < L:
        bx = x0 + t
        jitter = lay.r.uniform(-0.6, 0.6)
        lay.line([(bx + jitter, y0 - 2), (bx + ca * L + jitter, y0 - 2 + sa * L)], color, width * lay.r.uniform(0.8, 1.2), alpha)
        t += spacing * lay.r.uniform(0.85, 1.25)
    return lay.apply(img, sel)


def volume(img, mask, fill, seed=0, hatch_it=True, hatch_frac=0.38, spacing=4.0):
    """Rim shadow on the right/bottom, soft highlight on the left, plus hatching."""
    bb = bbox(mask)
    if bb is None:
        return img
    x0, y0, x1, y1 = bb
    cx = (x0 + x1) / 2
    xs = np.arange(mask.shape[1])[None, :]
    rim = mask & ~erode(mask, 3)
    img = shade_px(img, rim & (xs > cx), 0.82)
    hl = mask & ~erode(mask, 2) & (xs < x0 + (x1 - x0) * 0.3)
    img = shade_px(img, hl, 1.12)
    if hatch_it and (x1 - x0) > 6:
        img = hatch(img, mask, darker(fill, 0.55), "right", spacing, 65, 1.0, hatch_frac, seed)
    return img


def column_bottoms(mask):
    out = {}
    for x in range(mask.shape[1]):
        ys = np.nonzero(mask[:, x])[0]
        if len(ys):
            out[x] = (ys.min(), ys.max())
    return out


def stitch_line(lay, pts, color, dash=2.2, gap=2.0, width=1.1):
    acc, on = 0.0, True
    for (xa, ya), (xb, yb) in zip(pts, pts[1:]):
        seg = math.hypot(xb - xa, yb - ya)
        if seg == 0:
            continue
        pos = 0.0
        while pos < seg:
            step = min((dash if on else gap) - acc, seg - pos)
            if on:
                t0, t1 = pos / seg, (pos + step) / seg
                lay.line([(xa + (xb - xa) * t0, ya + (yb - ya) * t0), (xa + (xb - xa) * t1, ya + (yb - ya) * t1)],
                         color, width)
            pos += step
            acc += step
            if acc >= (dash if on else gap) - 1e-6:
                acc, on = 0.0, not on


def hem(img, mask, color, inset=4, seed=0):
    """Dashed stitching following the bottom edge."""
    cols = column_bottoms(mask)
    xs = sorted(cols)
    if len(xs) < 6:
        return img
    pts = [(x, cols[x][1] - inset) for x in xs[2:-2]]
    lay = Layer(img.size, seed)
    stitch_line(lay, pts, color)
    return lay.apply(img, mask)


def folds(img, mask, color, n=3, seed=0, from_bottom=True):
    bb = bbox(mask)
    if bb is None:
        return img
    x0, y0, x1, y1 = bb
    r = random.Random(seed)
    lay = Layer(img.size, seed)
    for i in range(n):
        x = x0 + (x1 - x0) * (i + 1) / (n + 1) + r.uniform(-2, 2)
        ya = y1 - 2 if from_bottom else y0 + 2
        yb = ya - (y1 - y0) * r.uniform(0.25, 0.45) * (1 if from_bottom else -1)
        lay.line([(x, ya), (x + r.uniform(-2, 2), (ya + yb) / 2), (x + r.uniform(-1.5, 1.5), yb)], color, 1.2, 200)
    return lay.apply(img, mask)


# --------------------------------------------------------------------------- #
# per-part details
# --------------------------------------------------------------------------- #
def torso(img, idx, GREY, MAROON, MAROON_LT, LETTER):
    """Tee front/back: GREY is the body colour, MAROON/MAROON_LT the yoke and stitching."""
    front = idx in (0, 1, 2, 3, 4, 5)
    img, m = flatten(img, GREY)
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
        tri = [(edge - side * 2, y0 - 2), (cx + side * w * 0.12, y0 - 2), (edge - side * 1, y0 + (y1 - y0) * 0.42)]
        lay.poly(tri, MAROON)
        seam = [(cx + side * w * 0.12, y0 + 1), (edge - side * 1, y0 + (y1 - y0) * 0.42)]
        lay.line(seam, INK, 1.5)
        mid = [((seam[0][0] * (1 - t) + seam[1][0] * t), (seam[0][1] * (1 - t) + seam[1][1] * t)) for t in (0.2, 0.4, 0.6, 0.8)]
        for (sx, sy) in mid:
            lay.line([(sx - side * 2.5, sy - 1), (sx + side * 0.5, sy + 1.5)], MAROON_LT, 1.0)
    # ribbed collar
    dip = 4 if front else 1.5
    collar_top = [(x0 + w * 0.22 + i * w * 0.56 / 10, y0 + 1 + dip * math.sin(math.pi * i / 10)) for i in range(11)]
    for (px, py) in collar_top:
        lay.line([(px, py - 1), (px, py + 4)], MAROON, 3.2)
    lay.line([(x, y + 4.5) for x, y in collar_top], INK, 1.3)
    for (px, py) in collar_top[1:-1]:
        lay.line([(px, py), (px, py + 3.5)], darker(MAROON, 0.6), 0.8)
    if front and SHIRT_TEXT:
        # the shirt text, hand-lettered in an arc across the chest (same glyphs as the portrait)
        n = len(SHIRT_TEXT)
        h = max(5.0, w * 0.17)
        lw, gap = h * 0.62, h * 0.3
        x = cx - (n * lw + (n - 1) * gap) / 2 + (2 if idx in (4, 5) else 0)
        top = y0 + (y1 - y0) * 0.36
        for i, ch in enumerate(SHIRT_TEXT):
            k = i - (n - 1) / 2
            y = top + k * k * h * 0.06
            for stroke in GLYPHS.get(ch, []):  # bold purple varsity letters, as in the concept art
                pts = [(x + px * lw, y + py * h) for px, py in stroke]
                lay.line(pts, LETTER, max(1.4, h * 0.26))
            x += lw + gap
    img = lay.apply(img, m)
    img = folds(img, m, darker(GREY, 0.55), 2, idx)
    img = hem(img, m, darker(GREY, 0.62), 3, idx)
    return volume(img, m, GREY, idx)


def torso_pelvis(img, idx, COLOR):
    """Hips of her jeans (waistband stitching along the top)."""
    img, m = flatten(img, COLOR)
    img = folds(img, m, darker(COLOR, 0.55), 2, idx + 20, from_bottom=False)
    img = hem(img, m, lighter(COLOR, 0.3), 3, idx)
    return volume(img, m, COLOR, idx + 20)


def skirt(img, idx, GREY):
    """The template tutu becomes the flared hem of her long tee."""
    img, m = flatten(img, GREY, px=2)
    img = folds(img, m, darker(GREY, 0.5), 5, idx + 40)
    img = hem(img, m, darker(GREY, 0.6), 3, idx)
    return volume(img, m, GREY, idx + 40)


def sleeve_upper(img, idx, MAROON, MAROON_LT):
    img, m = flatten(img, MAROON)
    bb = bbox(m)
    if bb is None:
        return img
    x0, y0, x1, y1 = bb
    lay = Layer(img.size, idx)
    if (y1 - y0) > 12:  # raglan seam stitched down the arm
        sx = x0 + (x1 - x0) * 0.3
        stitch_line(lay, [(sx, y0 + 2), (sx + 1, y1 - 2)], MAROON_LT, 2.0, 1.8, 1.0)
        lay.line([(sx - 1.5, y0 + 2), (sx - 0.5, y1 - 2)], darker(MAROON, 0.5), 0.9)
    img = lay.apply(img, m)
    return volume(img, m, MAROON, idx + 60, spacing=3.5)


def sleeve_lower(img, idx, pivot, MAROON, MAROON_LT):
    """Forearm sleeve with a ribbed cuff at the end farthest from the elbow pivot."""
    img, m = flatten(img, MAROON)
    ys, xs = np.nonzero(m)
    if not len(xs):
        return img
    px, py = pivot
    d = np.hypot(xs - px, ys - py)
    far = d.max()
    cuff_len = min(7.0, (far - d.min()) * 0.3)
    a = np.asarray(img).copy()
    cuff = d > far - cuff_len
    a[ys[cuff], xs[cuff], :3] = MAROON_LT
    # ribs: alternate darker stripes across the cuff, running toward the pivot
    ang = np.arctan2(ys - py, xs - px)
    ribs = cuff & ((np.floor(ang * far / 2.6).astype(int) % 2) == 0)
    a[ys[ribs], xs[ribs], :3] = darker(MAROON_LT, 0.78)
    edge = (d > far - cuff_len - 1.1) & (d <= far - cuff_len + 0.3)
    a[ys[edge], xs[edge], :3] = INK
    img = Image.fromarray(a, "RGBA")
    return volume(img, m, MAROON, idx + 80, spacing=3.5)


def hand(img, idx, SKIN):
    m = interior(img, 2)
    img = volume(img, m, SKIN, idx + 100, hatch_it=False)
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
        lay.line([(x0 + (x1 - x0) * 0.3, cy), ((x0 + x1) / 2, cy + 1.2), (x0 + (x1 - x0) * 0.7, cy)],
                 darker(SKIN, 0.72), 1.0, 220)
    return lay.apply(img, m)


def foot(img, idx, SHOE):
    """Sneaker: white rubber sole along the bottom, white laces, a toe-cap line."""
    m = interior(img, 2)
    cols = column_bottoms(m)
    if not cols:
        return img
    a = np.asarray(img).copy()
    sole_h = 3
    for x, (top, bot) in cols.items():
        if bot - top < 4:
            continue
        a[bot - sole_h + 1:bot + 1, x, :3] = (242, 238, 232)
        a[bot - sole_h, x, :3] = INK
    img = Image.fromarray(a, "RGBA")
    bb = bbox(m)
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
        lay.line([(tx, y0 + h * 0.25), (tx - 1, y1 - sole_h - 1)], darker(SHOE, 0.55), 1.0)
    img = lay.apply(img, m)
    return volume(img, m & erode(m, 0), SHOE, idx + 120, hatch_it=False)


def leg(img, idx, LEGGING):
    m = interior(img, 2)
    bb = bbox(m)
    if bb is None:
        return img
    x0, y0, x1, y1 = bb
    img = volume(img, m, LEGGING, idx + 140, spacing=3.2, hatch_frac=0.45)
    lay = Layer(img.size, idx)
    ys, xs = np.nonzero(m)
    order = np.argsort(ys)
    mid = order[len(order) // 2]
    kx, ky = xs[mid], ys[mid]
    lay.line([(kx - 3, ky - 0.5), (kx, ky + 1), (kx + 3, ky - 0.5)], darker(LEGGING, 0.5), 1.1)
    lay.line([(x0 + 2, y0 + 3), (x0 + 2.5, y1 - 3)], lighter(LEGGING, 0.25), 1.0, 160)
    return lay.apply(img, m)
