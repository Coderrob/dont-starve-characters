"""Generate Awesome Isla's body-part PNGs from the Extended Sample Character
template parts.

Isla: long light-brown hair parted in the middle, a fluffy hot-pink bow
headband, a grey tee with maroon raglan sleeves, leggings and pink sneakers.

usage: python make_isla_art.py <template_exported_dir> <out_dir>
The template parts are the esctemplate parts from git history
(exported/esctemplate at commit 77fe75b).
"""
import math
import os
import random
import re
import shutil
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import sprite_details as sd
import concept_head
import hair_split
import leftover_frames
import ghost_art
import face_frames

SS = 4  # supersampling for anti-aliased hand-drawn shapes

INK = (22, 16, 14)
SKIN = (241, 218, 188)  # matches the concept art
SKIN_SH = (228, 190, 172)
HAIR = (150, 112, 76)
HAIR_LT = (186, 148, 104)
HAIR_DK = (92, 64, 40)
PINK = (236, 64, 132)
PINK_LT = (255, 132, 182)
PINK_DK = (176, 30, 92)
# concept art outfit: warm light-grey raglan tee, magenta-purple sleeves and "ISLA",
# near-black leggings, purple shoes
TEE = (196, 182, 168)
PURPLE = (134, 56, 114)
PURPLE_LT = (164, 86, 142)
LETTER = (124, 50, 108)
LEGGING = (38, 32, 30)
SHOE = (134, 56, 114)
BLUSH = (240, 140, 150)

rng = random.Random(10)


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #
def recolor(img, ref, target, tol=60):
    """Recolour pixels lying on the black->ref ramp to the black->target ramp,
    keeping the template's ink outlines and anti-aliasing."""
    a = np.asarray(img.convert("RGBA")).astype(np.float32)
    rgb = a[:, :, :3]
    r = np.array(ref, np.float32)
    t = np.clip((rgb @ r) / (r @ r), 0, 1.15)
    resid = np.linalg.norm(rgb - t[:, :, None] * r, axis=2)
    mask = (resid < tol) & (t > 0.35) & (a[:, :, 3] > 0)
    new = np.clip(t[:, :, None] * np.array(target, np.float32), 0, 255)
    rgb[mask] = new[mask]
    a[:, :, :3] = rgb
    return Image.fromarray(a.astype(np.uint8), "RGBA")


def blank(size):
    return Image.new("RGBA", size, (0, 0, 0, 0))


def wobble(points, amt=1.2, seed=None):
    r = random.Random(seed)
    return [(x + r.uniform(-amt, amt), y + r.uniform(-amt, amt)) for x, y in points]


def bezier(p0, p1, p2, p3=None, n=24):
    out = []
    for i in range(n + 1):
        t = i / n
        if p3 is None:
            x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0]
            y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]
        else:
            x = ((1 - t) ** 3 * p0[0] + 3 * (1 - t) ** 2 * t * p1[0] + 3 * (1 - t) * t * t * p2[0]
                 + t ** 3 * p3[0])
            y = ((1 - t) ** 3 * p0[1] + 3 * (1 - t) ** 2 * t * p1[1] + 3 * (1 - t) * t * t * p2[1]
                 + t ** 3 * p3[1])
        out.append((x, y))
    return out


def ellipse_pts(cx, cy, rx, ry, a0=0, a1=360, n=72):
    return [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
             cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


class Canvas:
    """Supersampled drawing surface with DST-style thick ink outlines."""

    def __init__(self, size):
        self.size = size
        self.img = Image.new("RGBA", (size[0] * SS, size[1] * SS), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.img)

    def _s(self, pts):
        return [(x * SS, y * SS) for x, y in pts]

    def shape(self, pts, fill, outline=INK, width=4.5, seed=None):
        pts = wobble(pts, 0.6, seed)
        self.d.polygon(self._s(pts), fill=fill + (255,))
        if outline:
            self.line(pts + [pts[0]], outline, width)
            # Don't Starve style: extra broken, offset sketch passes
            r = random.Random(seed)
            ring = pts + [pts[0]]
            for _ in range(2):
                i = 0
                while i < len(ring) - 1:
                    j = min(len(ring), i + r.randint(4, 9))
                    if r.random() < 0.65:
                        seg = [(x + r.uniform(-1.6, 1.6), y + r.uniform(-1.6, 1.6)) for x, y in ring[i:j]]
                        if len(seg) > 1:
                            self.taper(seg, outline, width * 0.4)
                    i = j - 1

    def line(self, pts, color=INK, width=2.0):
        sp = self._s(pts)
        w = max(1, int(width * SS))
        self.d.line(sp, fill=color + (255,), width=w, joint="curve")
        r = w / 2
        for x, y in (sp[0], sp[-1]):
            self.d.ellipse((x - r, y - r, x + r, y + r), fill=color + (255,))

    def taper(self, pts, color=INK, width=2.5):
        """Brush stroke thick in the middle, thin at the ends."""
        n = len(pts)
        for i in range(n - 1):
            t = i / max(n - 2, 1)
            w = width * (0.35 + 0.65 * math.sin(math.pi * t))
            self.line([pts[i], pts[i + 1]], color, w)

    def dot(self, x, y, r, color):
        self.d.ellipse(((x - r) * SS, (y - r) * SS, (x + r) * SS, (y + r) * SS), fill=color + (255,))

    def result(self):
        return self.img.resize(self.size, Image.LANCZOS)


def clip_to(img, mask_img):
    """Keep img only where mask_img is opaque."""
    a = np.asarray(img).copy()
    m = np.asarray(mask_img.getchannel("A")).astype(np.float32) / 255
    a[:, :, 3] = (a[:, :, 3] * m).astype(np.uint8)
    return Image.fromarray(a, "RGBA")


# --------------------------------------------------------------------------- #
# clothes
# --------------------------------------------------------------------------- #
YELLOW = (242, 200, 76)


def blush(img):
    """Soft rosy cheek, no outline, inside the template cheek area."""
    bb = img.getbbox() or (0, 0, img.width, img.height)
    c = Canvas(img.size)
    cx, cy = (bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2
    rx, ry = (bb[2] - bb[0]) * 0.32, (bb[3] - bb[1]) * 0.26
    c.d.ellipse(((cx - rx) * SS, (cy - ry) * SS, (cx + rx) * SS, (cy + ry) * SS), fill=BLUSH + (150,))
    return c.result().filter(ImageFilter.GaussianBlur(3))


def load_pivots(src):
    """Pixel pivot of every template part, from the template's .scml."""
    scml = open(os.path.join(src, "esctemplate.scml"), encoding="utf-8").read()
    out = {}
    for m in re.finditer(r'name="([^"]+)" width="(\d+)" height="(\d+)" pivot_x="([^"]+)" pivot_y="([^"]+)"', scml):
        name, w, h, px, py = m.groups()
        out[name] = (float(px) * int(w), (1 - float(py)) * int(h))
    return out


FACE_SCALE = 1.16  # concept eyes span ~122px at sprite scale, the template's ~105px


def build_faces(src, dst, pivots):
    """Every face expression, with her own eyes, nose, blush and mouth (face_frames.py).
    Her features are placed through the same mapping that put her painted head on the
    head frame, then from head to face with the game's own offset."""
    _, _, _, _, _, fbox = concept_head.load()
    s, ox, oy = concept_head.placement(fbox)
    scml = open(os.path.join(dst, os.path.basename(dst.rstrip("/\\")) + ".scml"), encoding="utf-8").read()
    w, h, px, py = re.search(SCML_ENTRY % re.escape("headbase/headbase-0.png"), scml).groups()
    head_pivot = (float(px) * int(w), (1 - float(py)) * int(h))
    t0 = face_frames.FACE_TO_HEAD[0]

    def place(x, y):  # painting pixel -> frame 0 face-local
        return x * s + ox - head_pivot[0] - t0[0], y * s + oy - head_pivot[1] - t0[1]

    template0 = Image.open(os.path.join(src, "face", "face-0.png")).convert("RGBA")
    builder = face_frames.FaceBuilder(place, s, FACE_SCALE, template0, pivots["face/face-0.png"])
    recolor_all(src, dst, "face", lambda im, i: builder.build(i, im, pivots["face/face-%d.png" % i]))


def write_scml(src, dst):
    """Copy the template .scml, resizing the head frames that concept_head made taller."""
    scml = open(os.path.join(src, "esctemplate.scml"), encoding="utf-8").read()

    def fix(m):
        name, w, h, px, py = m.groups()
        folder, idx = re.match(r"(\w+)/\w+-(\d+)\.png", name).groups()
        if folder in ("headbase", "headbase_hat") and int(idx) < 3:
            top = (1 - float(py)) * int(h)  # pivot, in pixels from the top
            h2 = concept_head.FRAME_H
            return 'name="%s" width="%s" height="%d" pivot_x="%s" pivot_y="%.6f"' % (name, w, h2, px, 1 - top / h2)
        return m.group(0)

    scml = re.sub(r'name="([^"]+)" width="(\d+)" height="(\d+)" pivot_x="([^"]+)" pivot_y="([^"]+)"', fix, scml)
    with open(os.path.join(dst, os.path.basename(dst.rstrip("/\\")) + ".scml"), "w", encoding="utf-8") as f:
        f.write(scml)


SCML_ENTRY = r'name="%s" width="(\d+)" height="(\d+)" pivot_x="([^"]+)" pivot_y="([^"]+)"'


def move_long_hair(dst):
    """Move the hair hanging below her ears from the head into the pigtail pieces, which
    the game draws behind her body and arms (see hair_split.py). The head frames worn
    under hats lose the same hair, and the .scml gets each piece's size and pivot."""
    scml_path = os.path.join(dst, os.path.basename(dst.rstrip("/\\")) + ".scml")
    scml = open(scml_path, encoding="utf-8").read()

    def pivot_of(name):
        w, h, px, py = re.search(SCML_ENTRY % re.escape(name), scml).groups()
        return float(px) * int(w), (1 - float(py)) * int(h)

    def path(folder, i):
        return os.path.join(dst, folder, "%s-%d.png" % (folder, i))

    frames = sorted({f for f, _, _, _ in hair_split.PIECES})
    heads = {i: Image.open(path("headbase", i)).convert("RGBA") for i in frames}
    pivots = {i: pivot_of("headbase/headbase-%d.png" % i) for i in frames}
    back = Image.open(path("headbase", 2)).convert("RGBA")
    heads, pieces, masks = hair_split.split(heads, pivots, back)
    for i in sorted(heads):
        heads[i].save(path("headbase", i))
        hat = Image.open(path("headbase_hat", i)).convert("RGBA")
        hair_split.cut_from_head(hat, masks[i]).save(path("headbase_hat", i))
    for i, (img, (px, py)) in pieces.items():
        img.save(path("hairpigtails", i))
        name = "hairpigtails/hairpigtails-%d.png" % i
        entry = 'name="%s" width="%d" height="%d" pivot_x="%.6f" pivot_y="%.6f"' % (
            name, img.width, img.height, px / img.width, 1 - py / img.height)
        scml = re.sub(SCML_ENTRY % re.escape(name), entry.replace("\\", "\\\\"), scml)
    with open(scml_path, "w", encoding="utf-8") as f:
        f.write(scml)


def recolor_all(src_dir, dst_dir, folder, fn):
    os.makedirs(os.path.join(dst_dir, folder), exist_ok=True)
    for f in os.listdir(os.path.join(src_dir, folder)):
        m = re.match(r"%s-(\d+)\.png$" % re.escape(folder), f)
        src = os.path.join(src_dir, folder, f)
        if not m:
            continue
        img = Image.open(src).convert("RGBA")
        fn(img, int(m.group(1))).save(os.path.join(dst_dir, folder, f))


def main(src, dst):
    os.makedirs(dst, exist_ok=True)
    # start from a straight copy so unknown parts (skeleton frames etc.) survive
    for folder in os.listdir(src):
        p = os.path.join(src, folder)
        if os.path.isdir(p):
            shutil.copytree(p, os.path.join(dst, folder), dirs_exist_ok=True,
                            ignore=shutil.ignore_patterns("*.txt", "Texture template.png"))

    # head: cut from the concept art (tools/concept_head.py) with a blank face, since
    # the animated "face" symbol supplies the eyes and mouth. The bow lives in
    # headbase so it can't drift from the head; headbase_hat (worn under hats) drops
    # the bow and band. These frames are taller than the template's, so the .scml
    # entries are rewritten to keep each frame's pivot on the same pixel.
    for (folder, i), img in concept_head.frames().items():
        img.save(os.path.join(dst, folder, "%s-%d.png" % (folder, i)))
    write_scml(src, dst)

    pivots = load_pivots(src)
    recolor_all(src, dst, "hair", lambda im, i: im if i == 3 else blank(im.size))
    recolor_all(src, dst, "hair_hat", lambda im, i: im if i == 3 else blank(im.size))
    recolor_all(src, dst, "hairpigtails", lambda im, i: im if i >= 3 else blank(im.size))
    # her own eyes, nose, blush and mouth on every expression
    build_faces(src, dst, pivots)
    recolor_all(src, dst, "cheeks", lambda im, i: blush(im))
    recolor_all(src, dst, "tail", lambda im, i: blank(im.size))
    # body: recolour the template shapes, then the detail pass (seams, stitching, cuffs, shading...)
    recolor_all(src, dst, "torso", lambda im, i: im if i == 10 else
                sd.torso(recolor(im, YELLOW, TEE, 80), i, TEE, PURPLE, PURPLE_LT, LETTER))
    # pants, not a dress: the hip piece is denim and the template skirt is left empty
    recolor_all(src, dst, "torso_pelvis", lambda im, i: im if i == 10 else
                sd.torso_pelvis(recolor(im, YELLOW, LEGGING, 80), i, LEGGING))
    recolor_all(src, dst, "skirt", lambda im, i: im if i == 4 else blank(im.size))
    recolor_all(src, dst, "arm_upper", lambda im, i: im if i >= 5 else
                sd.sleeve_upper(recolor(im, YELLOW, PURPLE, 80), i, PURPLE, PURPLE_LT))
    recolor_all(src, dst, "arm_upper_skin", lambda im, i: im if i == 2 else
                sd.sleeve_upper(recolor(im, (255, 255, 255), PURPLE, 70), i, PURPLE, PURPLE_LT))
    recolor_all(src, dst, "arm_lower", lambda im, i: sd.sleeve_lower(
        recolor(im, (255, 255, 255), PURPLE, 70), i, pivots["arm_lower/arm_lower-%d.png" % i], PURPLE, PURPLE_LT))
    recolor_all(src, dst, "hand", lambda im, i: im if i == 15 else
                sd.hand(recolor(im, (255, 255, 255), SKIN, 60), i, SKIN))
    recolor_all(src, dst, "leg", lambda im, i: im if i >= 9 else
                sd.leg(recolor(im, (255, 255, 255), LEGGING, 70), i, LEGGING))
    recolor_all(src, dst, "foot", lambda im, i: sd.foot(recolor(im, (255, 255, 255), SHOE, 70), i, SHOE))
    # the frames still left from the cat template: shock x-ray head, icon, unused mouth
    leftover_frames.replace(src, dst, concept_head.CUTOUT)
    # long hair goes behind the body and arms (after the pigtail frames were blanked above)
    move_long_hair(dst)
    # her ghost: round eyes, no cat tufts, her bow (written next to the player art)
    name = os.path.basename(dst.rstrip("/\\"))
    ghost_art.make(os.path.join(os.path.dirname(src.rstrip("/\\")), "ghost_parts"),
                   os.path.join(os.path.dirname(dst.rstrip("/\\")), "ghost_%s_build" % name))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
