"""Build Isla's 33 face expressions from the template's, with her own features.

The template's face frames give each expression its timing and shape: where the eyes are,
how big they are, eyebrows, closed lids, tears. Those strokes are kept (brows, lids, ...),
but the cat parts are replaced with Isla's features from her painting (concept_face.py):

  * eyes: every open template eye becomes her round, ringed eye with lashes, placed and
    sized from the template eye, so wide, squinting and scared faces still read the same;
  * nose: her small nose stroke on every front-facing face (the cat nose is removed);
  * blush: her hatched pink cheeks, with a soft pink wash so it shows at game size;
  * mouth: her smile on smiling faces; open mouths become a rounded girl's mouth with a
    tongue (no fangs), grimaces a flat row of teeth.

On the resting face (frame 0) everything lands exactly where the painting has it.
"""
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import concept_face

INK = (22, 16, 14)
MOUTH_DARK = (96, 26, 36)
TONGUE = (222, 112, 122)
TEETH = (250, 246, 236)
BLUSH_WASH = (236, 150, 150)
SS = 4

# Each face frame sits at this offset from the head (head-local = face-local + offset), read
# from the game's own animations; frames not listed use frame 0's.
FACE_TO_HEAD = {0: (5.45, -62.62), 1: (5.46, -63.08), 2: (5.47, -63.03), 3: (4.98, -54.57),
                9: (5.34, -49.29), 10: (4.91, -56.46), 11: (4.85, -62.42), 15: (5.45, -63.2),
                16: (5.43, -63.11), 17: (5.45, -63.2), 20: (5.99, -58.64), 21: (5.53, -63.16),
                22: (5.41, -63.19), 23: (-1.99, -53.28), 27: (5.45, -45.79), 28: (5.46, -56.64),
                30: (5.23, -45.74)}
SIDE = {4, 5, 6, 7}         # profile faces (one eye, facing right)
UNTOUCHED = {14}            # glowing eyes in the dark: kept as they are
NO_BLUSH = {13, 14}         # knocked out (X eyes), glowing eyes

# Mouth for each front face: smile (hers), small (a little closed mouth), o (surprised),
# open / yell / frown (open mouth, size as fraction of her smile's width: w, h),
# grimace (clenched teeth: w, h).
MOUTHS = {0: "smile", 1: "smile", 2: "smile", 3: "smile", 8: "smile", 11: "smile",
          17: "smile", 19: "smile",
          13: "small", 22: "small", 24: "small", 28: "small", 29: "small", 30: "small",
          31: "o",
          9: ("open", 0.6, 0.42), 10: ("open", 0.78, 0.62), 12: ("open", 0.45, 0.38),
          15: ("open", 0.8, 0.8), 16: ("open", 0.72, 0.58), 18: ("open", 0.52, 0.4),
          20: ("open", 0.72, 0.55), 23: ("yell", 0.95, 1.1), 32: ("frown", 0.9, 0.7),
          21: ("grimace", 0.9, 0.38), 25: ("grimace", 0.95, 0.42), 26: ("grimace", 0.95, 0.42),
          27: ("grimace", 0.7, 0.32)}


# --------------------------------------------------------------------------- template eyes

def template_eyes(img, max_y=None, min_size=30):
    """Open eyes in a template frame: list of dicts with the white's mask, centre and size.
    Whites lower than max_y (teeth in an open mouth) aren't eyes."""
    a = np.asarray(img)
    white = (a[..., 3] > 200) & (a[..., :3].min(2) > 200)
    eyes = []
    for ys, xs in concept_face._label(white):
        if len(ys) < min_size or max_y is not None and ys.mean() > max_y:
            continue
        m = np.zeros(white.shape, bool)
        m[ys, xs] = True
        eyes.append(dict(mask=m, c=(xs.mean(), ys.mean()), w=np.ptp(xs) + 1, h=np.ptp(ys) + 1))
    return sorted(eyes, key=lambda e: e["c"][0])


def _grow(m, px):
    img = Image.fromarray((m * 255).astype(np.uint8))
    return np.asarray(img.filter(ImageFilter.MaxFilter(2 * px + 1))) > 127


def erase_eyes(arr, eyes):
    """Remove each template eye: its white, its ring and any ink stroke touching the ring."""
    ink = arr[..., 3] > 20  # every stroke, faint edges included
    for e in eyes:
        zone = _grow(e["mask"], 7)
        for ys, xs in concept_face._label(ink):
            if zone[ys, xs].any():
                arr[ys, xs, 3] = 0
        arr[zone, 3] = 0


def erase_below(arr, y, x0, x1):
    """Remove the template's nose and mouth: everything below y between x0 and x1."""
    arr[int(y):, max(0, int(x0)):int(x1), 3] = 0


def scale_about(img, pivot, k):
    """Scale an image's content by k around pivot, keeping the canvas size."""
    w, h = img.size
    big = img.resize((round(w * k), round(h * k)), Image.LANCZOS)
    out = Image.new("RGBA", (w, h))
    out.alpha_composite(big, (0, 0), (round(pivot[0] * k - pivot[0]), round(pivot[1] * k - pivot[1])))
    return out


# --------------------------------------------------------------------------- her features

def white_centre(piece):
    """Centre of an eye piece's white (the lashes make its box lopsided)."""
    a = np.asarray(piece)
    ys, xs = np.nonzero((a[..., 3] > 230) & (a[..., :3].min(2) > 200))
    return xs.mean(), ys.mean()


def paste(dst, piece, centre, kx, ky=None, at=None):
    """Composite a piece scaled by (kx, ky) so that its point `at` (default: its centre)
    lands on `centre`."""
    ky = kx if ky is None else ky
    at = at or (piece.width / 2, piece.height / 2)
    w, h = max(1, round(piece.width * kx)), max(1, round(piece.height * ky))
    small = piece.resize((w, h), Image.LANCZOS)
    x, y = round(centre[0] - at[0] * kx), round(centre[1] - at[1] * ky)
    layer = Image.new("RGBA", dst.size)
    layer.alpha_composite(small, (max(0, x), max(0, y)), (max(0, -x), max(0, -y)))
    dst.alpha_composite(layer)


def blush(dst, piece, centre, k):
    """Her hatched blush over a soft pink wash."""
    w, h = piece.width * k, piece.height * k
    wash = Image.new("RGBA", dst.size)
    d = ImageDraw.Draw(wash)
    d.ellipse((centre[0] - w * 0.36, centre[1] - h * 0.3, centre[0] + w * 0.36, centre[1] + h * 0.3),
              fill=BLUSH_WASH + (120,))
    dst.alpha_composite(wash.filter(ImageFilter.GaussianBlur(float(max(1.0, w * 0.06)))))
    paste(dst, piece, centre, k)


# --------------------------------------------------------------------------- mouths

def _poly(d, pts, fill):
    d.polygon([(x * SS, y * SS) for x, y in pts], fill=fill + (255,))


def _outline(d, pts, width):
    sp = [(x * SS, y * SS) for x, y in pts + pts[:1]]
    w = max(1, int(width * SS))
    d.line(sp, fill=INK + (255,), width=w, joint="curve")


def _arc(cx, cy, rx, ry, a0, a1, n=24):
    return [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
             cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


def draw_mouth(dst, kind, centre, width):
    """Draw an open mouth, a grimace or a small 'o' centred on `centre`."""
    name, fw, fh = kind if isinstance(kind, tuple) else (kind, 0.22, 0.3)
    w, h = width * fw, width * fh
    cx, top = centre[0], centre[1] - h * 0.25
    canvas = Image.new("RGBA", (dst.width * SS, dst.height * SS))
    d = ImageDraw.Draw(canvas)
    line = max(1.8, width * 0.035)
    if name in ("open", "yell"):
        lip = [(cx - w / 2 + w * i / 16, top + h * 0.14 * math.sin(math.pi * i / 16)) for i in range(17)]
        shape = lip + _arc(cx, top, w / 2, h, 0, 180)[1:-1]
        _poly(d, shape, MOUTH_DARK)
        ty = top + h * (0.72 if name == "open" else 0.7)
        d.ellipse(((cx - w * 0.28) * SS, ty * SS, (cx + w * 0.28) * SS, (top + h * 0.98) * SS), fill=TONGUE + (255,))
        _outline(d, shape, line)
    elif name == "frown":
        bottom = top + h
        lip = [(cx - w / 2 + w * i / 16, bottom - h * 0.12 * math.sin(math.pi * i / 16)) for i in range(17)]
        shape = lip + _arc(cx, bottom, w / 2, h, 0, -180)[1:-1]
        _poly(d, shape, MOUTH_DARK)
        _outline(d, shape, line)
    elif name == "grimace":
        shape = _arc(cx - w / 2 + h / 2, top + h / 2, h / 2, h / 2, 90, 270, 8) + \
            _arc(cx + w / 2 - h / 2, top + h / 2, h / 2, h / 2, -90, 90, 8)
        _poly(d, shape, TEETH)
        mid = [(cx - w / 2 + h * 0.3 + (w - h * 0.6) * i / 10, top + h / 2 + math.sin(i * 1.3) * h * 0.05) for i in range(11)]
        d.line([(x * SS, y * SS) for x, y in mid], fill=INK + (255,), width=max(1, int(line * 0.7 * SS)))
        for i in (1, 2, 3):
            x = cx - w / 2 + w * i / 4
            d.line([(x * SS, (top + h * 0.15) * SS), (x * SS, (top + h * 0.85) * SS)], fill=INK + (255,),
                   width=max(1, int(line * 0.5 * SS)))
        _outline(d, shape, line)
    else:  # "o": small surprised mouth
        shape = _arc(cx, centre[1], w / 2, h / 2, 0, 360, 20)[:-1]
        _poly(d, shape, MOUTH_DARK)
        _outline(d, shape, line)
    dst.alpha_composite(canvas.resize(dst.size, Image.LANCZOS))


# --------------------------------------------------------------------------- whole faces

class FaceBuilder:
    """Builds face frames. `place` maps a point in the painting (cutout pixels) to frame 0's
    face-local coordinates; `face_scale` is how much the template's strokes are enlarged
    (her eyes are bigger than the template's); `k` scales painting pixels to sprite pixels."""

    def __init__(self, place, k, face_scale, template0, pivot0):
        self.k, self.face_scale = float(k), float(face_scale)
        self.f = concept_face.features()
        self.at = {}  # feature centre in frame-0 face-local coords
        for name, (img, (x, y)) in self.f.items():
            cx, cy = white_centre(img) if name.startswith("eye") else (img.width / 2, img.height / 2)
            self.at[name] = place(x + cx, y + cy)
        self.mid0 = ((self.at["eye_left"][0] + self.at["eye_right"][0]) / 2,
                     (self.at["eye_left"][1] + self.at["eye_right"][1]) / 2)
        eyes0 = template_eyes(template0)
        self.eye0 = [dict(e, c=(e["c"][0] - pivot0[0], e["c"][1] - pivot0[1])) for e in eyes0]
        self.mouth_w = self.f["mouth"][0].width * k

    def shift(self, idx):
        """How far a fixed point of the head moves in frame idx's face-local coordinates."""
        t0, t = FACE_TO_HEAD[0], FACE_TO_HEAD.get(idx, FACE_TO_HEAD[0])
        return t0[0] - t[0], t0[1] - t[1]

    def new_eyes(self, idx, eyes, pivot):
        """Where her eyes go (face-local centre, kx, ky, which piece) for template eyes."""
        out = []
        for e in eyes:
            c = (e["c"][0] - pivot[0], e["c"][1] - pivot[1])
            if idx in SIDE:
                ref = self.eye0[1]
                k = self.k * (e["h"] / ref["h"])
                cen = (c[0] * self.face_scale, c[1] * self.face_scale)
                out.append((cen, k * 0.82, k, "eye_right"))
                continue
            side = 0 if c[0] < (self.eye0[0]["c"][0] + self.eye0[1]["c"][0]) / 2 else 1
            ref = self.eye0[side]
            name = ("eye_left", "eye_right")[side]
            base = self.at[name]
            cen = (base[0] + self.face_scale * (c[0] - ref["c"][0]), base[1] + self.face_scale * (c[1] - ref["c"][1]))
            kx, ky = e["w"] / ref["w"], e["h"] / ref["h"]
            if 0.8 < kx / ky < 1.25:  # keep round unless the template squints
                kx = ky = (kx + ky) / 2
            out.append((cen, self.k * kx, self.k * ky, name))
        return out

    def build(self, idx, img, pivot):
        img = img.convert("RGBA")
        if idx in UNTOUCHED:
            return scale_about(img, pivot, self.face_scale)
        arr = np.asarray(img).copy()
        sx, sy = self.shift(idx)
        ref = self.eye0[0]
        eyes = template_eyes(img, pivot[1] + ref["c"][1] + sy / self.face_scale + ref["h"] * 0.9)
        if idx not in SIDE:  # a front eye sits near one of the resting eyes, not between them
            gap = self.eye0[1]["c"][0] - self.eye0[0]["c"][0]
            eyes = [e for e in eyes if min(abs(e["c"][0] - pivot[0] - r["c"][0]) for r in self.eye0) < gap * 0.3]
        erase_eyes(arr, template_eyes(img, min_size=5))  # eyes, and any white that isn't (teeth)
        if idx not in SIDE:
            line_y = max([e["c"][1] + e["h"] / 2 + 6 for e in eyes] or
                         [pivot[1] + self.eye0[0]["c"][1] + self.eye0[0]["h"] / 2 + 6 + sy / self.face_scale])
            mx = pivot[0] + (self.eye0[0]["c"][0] + self.eye0[1]["c"][0]) / 2
            erase_below(arr, line_y, mx - 75, mx + 75)
        out = scale_about(Image.fromarray(arr, "RGBA"), pivot, self.face_scale)

        def px(p):  # face-local -> pixel
            return p[0] + pivot[0], p[1] + pivot[1]

        placed = self.new_eyes(idx, eyes, pivot)
        if idx in SIDE:
            for cen, kx, ky, name in placed:
                piece = self.f[name][0]
                paste(out, piece, px(cen), kx, ky, white_centre(piece))
                # in profile the near cheek is below the eye and toward the nose
                bl = (cen[0] + piece.width * kx * 0.4,
                      cen[1] + (self.at["blush_right"][1] - self.at["eye_right"][1]) * 0.85)
                blush(out, self.f["blush_right"][0], px(bl), self.k * 0.8)
            return out

        if len(placed) == 2:
            mid = ((placed[0][0][0] + placed[1][0][0]) / 2, (placed[0][0][1] + placed[1][0][1]) / 2)
        else:
            mid = (self.mid0[0] + sx, self.mid0[1] + sy)

        def rel(name):  # a feature's place relative to the eyes' midpoint
            return px((mid[0] + self.at[name][0] - self.mid0[0], mid[1] + self.at[name][1] - self.mid0[1]))

        if idx not in NO_BLUSH:
            for name in ("blush_left", "blush_right"):
                blush(out, self.f[name][0], rel(name), self.k)
        for cen, kx, ky, name in placed:
            piece = self.f[name][0]
            paste(out, piece, px(cen), kx, ky, white_centre(piece))
        paste(out, self.f["nose"][0], rel("nose"), self.k)
        kind = MOUTHS.get(idx, "small")
        if kind == "smile":
            paste(out, self.f["mouth"][0], rel("mouth"), self.k)
        elif kind == "small":
            paste(out, self.f["mouth"][0], rel("mouth"), self.k * 0.55, self.k * 0.5)
        else:
            draw_mouth(out, kind, rel("mouth"), self.mouth_w)
        return out
