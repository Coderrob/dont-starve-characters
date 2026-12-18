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
from collections.abc import Callable, Iterable, Sequence
from typing import TypedDict

import numpy as np
from numpy.typing import NDArray
from PIL import Image, ImageDraw, ImageFilter

import concept_face

Point = tuple[float, float]
# A mouth name, or a mouth name with its size as a fraction of her smile's width: (name, w, h).
MouthKind = str | tuple[str, float, float]
# Where one of her eyes goes: face-local centre, kx, ky, and which piece.
PlacedEye = tuple[Point, float, float, str]


class TemplateEye(TypedDict):
    """An open eye's white in a template frame: its mask, centre and size in pixels."""

    mask: NDArray[np.bool_]
    c: Point
    w: int
    h: int


INK = (22, 16, 14)
MOUTH_DARK = (96, 26, 36)
TONGUE = (222, 112, 122)
TEETH = (250, 246, 236)
BLUSH_WASH = (236, 150, 150)
SS = 4

# Each face frame sits at this offset from the head (head-local = face-local + offset), read
# from the game's own animations; frames not listed use frame 0's.
FACE_TO_HEAD = {
    0: (5.45, -62.62),
    1: (5.46, -63.08),
    2: (5.47, -63.03),
    3: (4.98, -54.57),
    9: (5.34, -49.29),
    10: (4.91, -56.46),
    11: (4.85, -62.42),
    15: (5.45, -63.2),
    16: (5.43, -63.11),
    17: (5.45, -63.2),
    20: (5.99, -58.64),
    21: (5.53, -63.16),
    22: (5.41, -63.19),
    23: (-1.99, -53.28),
    27: (5.45, -45.79),
    28: (5.46, -56.64),
    30: (5.23, -45.74),
}
SIDE = {4, 5, 6, 7}  # profile faces (one eye, facing right)
UNTOUCHED = {14}  # glowing eyes in the dark: kept as they are
NO_BLUSH = {13, 14}  # knocked out (X eyes), glowing eyes

# Mouth for each front face: smile (hers), small (a little closed mouth), o (surprised),
# open / yell / frown (open mouth, size as fraction of her smile's width: w, h),
# grimace (clenched teeth: w, h).
MOUTHS: dict[int, MouthKind] = {
    0: "smile",
    1: "smile",
    2: "smile",
    3: "smile",
    8: "smile",
    11: "smile",
    17: "smile",
    19: "smile",
    13: "small",
    22: "small",
    24: "small",
    28: "small",
    29: "small",
    30: "small",
    31: "o",
    9: ("open", 0.6, 0.42),
    10: ("open", 0.78, 0.62),
    12: ("open", 0.45, 0.38),
    15: ("open", 0.8, 0.8),
    16: ("open", 0.72, 0.58),
    18: ("open", 0.52, 0.4),
    20: ("open", 0.72, 0.55),
    23: ("yell", 0.95, 1.1),
    32: ("frown", 0.9, 0.7),
    21: ("grimace", 0.9, 0.38),
    25: ("grimace", 0.95, 0.42),
    26: ("grimace", 0.95, 0.42),
    27: ("grimace", 0.7, 0.32),
}


# --------------------------------------------------------------------------- template eyes


def template_eyes(img: Image.Image, max_y: float | None = None, min_size: int = 30) -> list[TemplateEye]:
    """Find the open eyes in a template frame, with each white's mask, centre and size.

    Whites lower than max_y (teeth in an open mouth) aren't eyes.
    """
    a = np.asarray(img)
    white = (a[..., 3] > 200) & (a[..., :3].min(2) > 200)
    eyes: list[TemplateEye] = []
    for ys, xs in concept_face.components(white):
        if len(ys) < min_size or (max_y is not None and ys.mean() > max_y):
            continue
        m = np.zeros(white.shape, bool)
        m[ys, xs] = True
        eyes.append(
            {"mask": m, "c": (xs.mean(), ys.mean()), "w": int(np.ptp(xs)) + 1, "h": int(np.ptp(ys)) + 1}
        )
    return sorted(eyes, key=lambda e: e["c"][0])


def _grow(m: NDArray[np.bool_], px: int) -> NDArray[np.bool_]:
    img = Image.fromarray((m * 255).astype(np.uint8))
    return np.asarray(img.filter(ImageFilter.MaxFilter(2 * px + 1))) > 127


def erase_eyes(arr: NDArray[np.uint8], eyes: Iterable[TemplateEye]) -> None:
    """Remove each template eye: its white, its ring and any ink stroke touching the ring."""
    ink = arr[..., 3] > 20  # every stroke, faint edges included
    for e in eyes:
        zone = _grow(e["mask"], 7)
        for ys, xs in concept_face.components(ink):
            if zone[ys, xs].any():
                arr[ys, xs, 3] = 0
        arr[zone, 3] = 0


def erase_below(arr: NDArray[np.uint8], y: float, x0: float, x1: float) -> None:
    """Remove the template's nose and mouth: everything below y between x0 and x1."""
    arr[int(y) :, max(0, int(x0)) : int(x1), 3] = 0


def scale_about(img: Image.Image, pivot: Point, k: float) -> Image.Image:
    """Scale an image's content by k around pivot, keeping the canvas size."""
    w, h = img.size
    big = img.resize((round(w * k), round(h * k)), Image.Resampling.LANCZOS)
    out = Image.new("RGBA", (w, h))
    out.alpha_composite(big, (0, 0), (round(pivot[0] * k - pivot[0]), round(pivot[1] * k - pivot[1])))
    return out


# --------------------------------------------------------------------------- her features


def white_centre(piece: Image.Image) -> Point:
    """Find the centre of an eye piece's white (the lashes make its box lopsided)."""
    a = np.asarray(piece)
    ys, xs = np.nonzero((a[..., 3] > 230) & (a[..., :3].min(2) > 200))
    return xs.mean(), ys.mean()


def paste(
    dst: Image.Image, piece: Image.Image, centre: Point, scale: float | Point, at: Point | None = None
) -> None:
    """Composite a piece scaled by `scale` so that its point `at` lands on `centre`.

    `scale` is one factor for both axes or (kx, ky); `at` defaults to the piece's centre.
    """
    kx, ky = scale if isinstance(scale, tuple) else (scale, scale)
    at = at or (piece.width / 2, piece.height / 2)
    w, h = max(1, round(piece.width * kx)), max(1, round(piece.height * ky))
    small = piece.resize((w, h), Image.Resampling.LANCZOS)
    x, y = round(centre[0] - at[0] * kx), round(centre[1] - at[1] * ky)
    layer = Image.new("RGBA", dst.size)
    layer.alpha_composite(small, (max(0, x), max(0, y)), (max(0, -x), max(0, -y)))
    dst.alpha_composite(layer)


def blush(dst: Image.Image, piece: Image.Image, centre: Point, k: float) -> None:
    """Draw her hatched blush over a soft pink wash."""
    w, h = piece.width * k, piece.height * k
    wash = Image.new("RGBA", dst.size)
    d = ImageDraw.Draw(wash)
    d.ellipse(
        (centre[0] - w * 0.36, centre[1] - h * 0.3, centre[0] + w * 0.36, centre[1] + h * 0.3),
        fill=(*BLUSH_WASH, 120),
    )
    dst.alpha_composite(wash.filter(ImageFilter.GaussianBlur(float(max(1.0, w * 0.06)))))
    paste(dst, piece, centre, k)


# --------------------------------------------------------------------------- mouths


def _poly(d: ImageDraw.ImageDraw, pts: Sequence[Point], fill: tuple[int, int, int]) -> None:
    d.polygon([(x * SS, y * SS) for x, y in pts], fill=(*fill, 255))


def _outline(d: ImageDraw.ImageDraw, pts: Sequence[Point], width: float) -> None:
    sp = [(x * SS, y * SS) for x, y in [*pts, *pts[:1]]]
    w = max(1, int(width * SS))
    d.line(sp, fill=(*INK, 255), width=w, joint="curve")


def _arc(centre: Point, radii: Point, a0: float, a1: float, n: int = 24) -> list[Point]:
    """Return n + 1 points along an elliptical arc from angle a0 to a1, in degrees."""
    cx, cy = centre
    rx, ry = radii
    return [
        (
            cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
            cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / n)),
        )
        for i in range(n + 1)
    ]


def draw_mouth(dst: Image.Image, kind: MouthKind, centre: Point, width: float) -> None:
    """Draw an open mouth, a grimace or a small 'o' centred on `centre`."""
    name, fw, fh = kind if isinstance(kind, tuple) else (kind, 0.22, 0.3)
    w, h = width * fw, width * fh
    cx, top = centre[0], centre[1] - h * 0.25
    canvas = Image.new("RGBA", (dst.width * SS, dst.height * SS))
    d = ImageDraw.Draw(canvas)
    line = max(1.8, width * 0.035)
    if name in {"open", "yell"}:
        lip = [(cx - w / 2 + w * i / 16, top + h * 0.14 * math.sin(math.pi * i / 16)) for i in range(17)]
        shape = lip + _arc((cx, top), (w / 2, h), 0, 180)[1:-1]
        _poly(d, shape, MOUTH_DARK)
        ty = top + h * (0.72 if name == "open" else 0.7)
        d.ellipse(
            ((cx - w * 0.28) * SS, ty * SS, (cx + w * 0.28) * SS, (top + h * 0.98) * SS),
            fill=(*TONGUE, 255),
        )
        _outline(d, shape, line)
    elif name == "frown":
        bottom = top + h
        lip = [(cx - w / 2 + w * i / 16, bottom - h * 0.12 * math.sin(math.pi * i / 16)) for i in range(17)]
        shape = lip + _arc((cx, bottom), (w / 2, h), 0, -180)[1:-1]
        _poly(d, shape, MOUTH_DARK)
        _outline(d, shape, line)
    elif name == "grimace":
        shape = _arc((cx - w / 2 + h / 2, top + h / 2), (h / 2, h / 2), 90, 270, 8) + _arc(
            (cx + w / 2 - h / 2, top + h / 2), (h / 2, h / 2), -90, 90, 8
        )
        _poly(d, shape, TEETH)
        mid = [
            (cx - w / 2 + h * 0.3 + (w - h * 0.6) * i / 10, top + h / 2 + math.sin(i * 1.3) * h * 0.05)
            for i in range(11)
        ]
        d.line([(x * SS, y * SS) for x, y in mid], fill=(*INK, 255), width=max(1, int(line * 0.7 * SS)))
        for i in (1, 2, 3):
            x = cx - w / 2 + w * i / 4
            d.line(
                [(x * SS, (top + h * 0.15) * SS), (x * SS, (top + h * 0.85) * SS)],
                fill=(*INK, 255),
                width=max(1, int(line * 0.5 * SS)),
            )
        _outline(d, shape, line)
    else:  # "o": small surprised mouth
        shape = _arc(centre, (w / 2, h / 2), 0, 360, 20)[:-1]
        _poly(d, shape, MOUTH_DARK)
        _outline(d, shape, line)
    dst.alpha_composite(canvas.resize(dst.size, Image.Resampling.LANCZOS))


# --------------------------------------------------------------------------- whole faces


def _to_pixel(p: Point, pivot: Point) -> Point:
    """Convert a face-local point to a pixel of the frame."""
    return p[0] + pivot[0], p[1] + pivot[1]


class FaceBuilder:
    """Build face frames.

    `place` maps a point in the painting (cutout pixels) to frame 0's face-local coordinates;
    `face_scale` is how much the template's strokes are enlarged (her eyes are bigger than the
    template's); `k` scales painting pixels to sprite pixels.
    """

    def __init__(
        self,
        place: Callable[[float, float], Point],
        k: float,
        face_scale: float,
        template0: Image.Image,
        pivot0: Point,
    ) -> None:
        """Work out where each face feature sits in frame 0, and where the template's eyes are."""
        self.k, self.face_scale = float(k), float(face_scale)
        self.f = concept_face.features()
        self.at: dict[str, Point] = {}  # feature centre in frame-0 face-local coords
        for name, (img, (x, y)) in self.f.items():
            cx, cy = white_centre(img) if name.startswith("eye") else (img.width / 2, img.height / 2)
            self.at[name] = place(x + cx, y + cy)
        self.mid0 = (
            (self.at["eye_left"][0] + self.at["eye_right"][0]) / 2,
            (self.at["eye_left"][1] + self.at["eye_right"][1]) / 2,
        )
        eyes0 = template_eyes(template0)
        self.eye0: list[TemplateEye] = [
            {**e, "c": (e["c"][0] - pivot0[0], e["c"][1] - pivot0[1])} for e in eyes0
        ]
        self.mouth_w = self.f["mouth"][0].width * k

    def shift(self, idx: int) -> Point:
        """Return how far a fixed point of the head moves in frame idx's face-local coordinates."""
        t0, t = FACE_TO_HEAD[0], FACE_TO_HEAD.get(idx, FACE_TO_HEAD[0])
        return t0[0] - t[0], t0[1] - t[1]

    def new_eyes(self, idx: int, eyes: Iterable[TemplateEye], pivot: Point) -> list[PlacedEye]:
        """Return where her eyes go (face-local centre, kx, ky, which piece) for template eyes."""
        out: list[PlacedEye] = []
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
            cen = (
                base[0] + self.face_scale * (c[0] - ref["c"][0]),
                base[1] + self.face_scale * (c[1] - ref["c"][1]),
            )
            kx, ky = e["w"] / ref["w"], e["h"] / ref["h"]
            if 0.8 < kx / ky < 1.25:  # keep round unless the template squints
                kx = ky = (kx + ky) / 2
            out.append((cen, self.k * kx, self.k * ky, name))
        return out

    def build(self, idx: int, img: Image.Image, pivot: Point) -> Image.Image:
        """Build face frame idx from the template's frame, with her features."""
        img = img.convert("RGBA")
        if idx in UNTOUCHED:
            return scale_about(img, pivot, self.face_scale)
        eyes, out = self._blank(idx, img, pivot)
        placed = self.new_eyes(idx, eyes, pivot)
        if idx in SIDE:
            self._profile(out, placed, pivot)
        else:
            self._front(idx, out, placed, pivot)
        return out

    def _blank(self, idx: int, img: Image.Image, pivot: Point) -> tuple[list[TemplateEye], Image.Image]:
        """Find the template's open eyes, then erase its eyes (and, facing front, nose and mouth)."""
        arr = np.asarray(img).copy()
        _, sy = self.shift(idx)
        ref = self.eye0[0]
        eyes = template_eyes(img, pivot[1] + ref["c"][1] + sy / self.face_scale + ref["h"] * 0.9)
        if idx not in SIDE:  # a front eye sits near one of the resting eyes, not between them
            gap = self.eye0[1]["c"][0] - self.eye0[0]["c"][0]
            eyes = [
                e for e in eyes if min(abs(e["c"][0] - pivot[0] - r["c"][0]) for r in self.eye0) < gap * 0.3
            ]
        erase_eyes(arr, template_eyes(img, min_size=5))  # eyes, and any white that isn't (teeth)
        if idx not in SIDE:
            line_y = max(
                [e["c"][1] + e["h"] / 2 + 6 for e in eyes]
                or [pivot[1] + self.eye0[0]["c"][1] + self.eye0[0]["h"] / 2 + 6 + sy / self.face_scale]
            )
            mx = pivot[0] + (self.eye0[0]["c"][0] + self.eye0[1]["c"][0]) / 2
            erase_below(arr, line_y, mx - 75, mx + 75)
        return eyes, scale_about(Image.fromarray(arr, "RGBA"), pivot, self.face_scale)

    def _profile(self, out: Image.Image, placed: Iterable[PlacedEye], pivot: Point) -> None:
        """Paste the profile's eye, with the near cheek's blush."""
        for cen, kx, ky, name in placed:
            piece = self.f[name][0]
            paste(out, piece, _to_pixel(cen, pivot), (kx, ky), white_centre(piece))
            # in profile the near cheek is below the eye and toward the nose
            bl = (
                cen[0] + piece.width * kx * 0.4,
                cen[1] + (self.at["blush_right"][1] - self.at["eye_right"][1]) * 0.85,
            )
            blush(out, self.f["blush_right"][0], _to_pixel(bl, pivot), self.k * 0.8)

    def _front(self, idx: int, out: Image.Image, placed: Sequence[PlacedEye], pivot: Point) -> None:
        """Paste the blush, eyes, nose and mouth of a front-facing face."""
        sx, sy = self.shift(idx)
        if len(placed) == 2:
            mid = ((placed[0][0][0] + placed[1][0][0]) / 2, (placed[0][0][1] + placed[1][0][1]) / 2)
        else:
            mid = (self.mid0[0] + sx, self.mid0[1] + sy)

        def rel(name: str) -> Point:  # a feature's place relative to the eyes' midpoint
            return _to_pixel(
                (mid[0] + self.at[name][0] - self.mid0[0], mid[1] + self.at[name][1] - self.mid0[1]), pivot
            )

        if idx not in NO_BLUSH:
            for name in ("blush_left", "blush_right"):
                blush(out, self.f[name][0], rel(name), self.k)
        for cen, kx, ky, name in placed:
            piece = self.f[name][0]
            paste(out, piece, _to_pixel(cen, pivot), (kx, ky), white_centre(piece))
        paste(out, self.f["nose"][0], rel("nose"), self.k)
        self._mouth(out, MOUTHS.get(idx, "small"), rel("mouth"))

    def _mouth(self, out: Image.Image, kind: MouthKind, at: Point) -> None:
        """Paste her smile (full or small), or draw another mouth."""
        if kind == "smile":
            paste(out, self.f["mouth"][0], at, self.k)
        elif kind == "small":
            paste(out, self.f["mouth"][0], at, (self.k * 0.55, self.k * 0.5))
        else:
            draw_mouth(out, kind, at, self.mouth_w)
