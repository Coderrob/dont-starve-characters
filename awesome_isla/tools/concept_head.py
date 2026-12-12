"""In-game head sprites (headbase / headbase_hat, front / side / back) cut from the
concept art (tools/concept/awesome_isla_cutout.png).

The game draws the eyes and mouth from the separate, animated "face" symbol, so the
head itself must have a blank face, sitting where the template expects it:
  * the face is found by flood-filling the skin, and its holes (eyes, nose, mouth,
    blush) are filled with smoothly interpolated, lightly textured skin;
  * everything below the chin that belongs to the body (neck, shirt, arms, hands)
    is removed, keeping the long hair that hangs beside it;
  * back view: all hair, with strands flowing from the crown (paint_hair);
    side view: a profile face facing right, with an ear, hair over the top and down
    the back (side_view). The side face sprite draws the eye where the profile expects;
  * hat versions drop the bow and band (a hat covers the top of the head).
The result is scaled so the blank face matches the old head's face box, which is
what the template face/eye frames are drawn for.
"""
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
CUTOUT = os.path.join(HERE, "concept", "awesome_isla_cutout.png")

FRAME_W = 300
FRAME_H = 320            # template heads are 300px; 20px more for the shoulder-length tips
# In game the head is drawn over the arms, so her long hair is spliced to shoulder
# length: the hair down to just below the jaw, then the concept's own pointed tips.
SPLICE_BELOW_CHIN = 12   # concept px below the chin (clear of its outline) where tips join
TIPS_LEN = 100           # concept px of hair tips kept
SPLICE_BLEND = 18
# where the blank face must land in the 300px-wide frames (from the template-fitted head)
FACE_FRONT = (94, 136, 218)      # left x, top y, right x
FACE_SIDE_CX = 180.5             # centre of the face in the side frame
SIDE_SQUEEZE = 0.9

SKIN = np.array([241, 218, 188])
INK = np.array([16, 12, 9])


def _mask(arr):
    return Image.fromarray((arr * 255).astype(np.uint8)).copy()


def _flood(mask_img, seed, value=128):
    ImageDraw.floodfill(mask_img, seed, value)
    return np.asarray(mask_img) == value


def _grow(m, px):
    return np.asarray(_mask(m).filter(ImageFilter.MaxFilter(px * 2 + 1))) > 127


def _fill_from(rgb, valid, holes, radius=18):
    """Normalized convolution: fill holes with a smooth average of the valid pixels."""
    out = rgb.copy()
    for r in (radius, radius * 2, radius * 4):
        w = Image.fromarray((valid * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(r))
        w = np.asarray(w).astype(np.float32) / 255
        acc = np.zeros_like(rgb, dtype=np.float32)
        for c in range(3):
            ch = Image.fromarray((rgb[..., c] * valid).astype(np.uint8)).filter(ImageFilter.GaussianBlur(r))
            acc[..., c] = np.asarray(ch).astype(np.float32)
        ok = holes & (w > 0.05)
        out[ok] = acc[ok] / w[ok, None]
        holes = holes & ~ok
        if not holes.any():
            break
    return out


def _texture(shape, amp, seed, scale=3):
    rng = np.random.default_rng(seed)
    n = rng.normal(0, 1, (shape[0] // scale + 1, shape[1] // scale + 1)).astype(np.float32)
    n = np.asarray(Image.fromarray(((n - n.min()) / np.ptp(n) * 255).astype(np.uint8))
                   .resize((shape[1], shape[0]), Image.BICUBIC)).astype(np.float32) / 255 - 0.5
    return 1 + amp * n


def load():
    a = np.asarray(Image.open(CUTOUT).convert("RGBA")).astype(np.float32)
    rgb, alpha = a[..., :3].copy(), a[..., 3].copy()
    h, w = alpha.shape
    solid = alpha > 200

    # --- face: flood the skin from the middle of the forehead, then fill its holes
    near_skin = (np.abs(rgb - SKIN).max(2) < 34) & solid
    face = _flood(_mask(near_skin), (w // 2, int(h * 0.45)))
    outside = _flood(_mask(~face), (0, 0))
    filled = face | ~outside
    holes = _grow(filled & ~face, 3) & filled
    tex = _texture(rgb.shape[:2], 0.05, 3)[..., None]
    rgb_face = _fill_from(rgb, face & ~holes, holes)
    rgb[holes] = np.clip(rgb_face[holes] * tex[holes], 0, 255)

    ys, xs = np.nonzero(face)
    fbox = (xs.min(), ys.min(), xs.max(), ys.max())

    # --- remove the body below the chin; keep the hair hanging beside it
    purple = (rgb[..., 0] - rgb[..., 1] > 40) & (rgb[..., 2] - rgb[..., 1] > 25)
    shirt = (rgb[..., 0] > 150) & (rgb[..., 1] > 135) & (np.abs(rgb[..., 0] - rgb[..., 2]) < 50)
    skin = (rgb[..., 0] > 215) & (rgb[..., 1] > 185)
    body = (purple | shirt | skin) & solid
    chin = fbox[3]
    # below the chin keep only the hanging hair: brown strands plus the ink right around them
    brown = ((rgb[..., 0] - rgb[..., 1] > 28) & (rgb[..., 0] - rgb[..., 2] > 35) & ~purple
             & (rgb[..., 1] < 185) & (alpha > 60))
    hair_cols = _grow(brown, 5) & ~_grow(body & ~brown, 2)
    keep = np.ones_like(solid)
    keep[chin + 4:] = hair_cols[chin + 4:]
    # neck, collar and the hair behind the neck: everything under the jaw line, across the face
    # widening V under the jaw, so the locks fall away diagonally (behind the shoulders)
    ccx = (fbox[0] + fbox[2]) // 2
    fw = fbox[2] - fbox[0]
    jaw = np.full(w, chin)
    for x in range(fbox[0], fbox[2] + 1):
        col = np.nonzero(filled[:, x])[0]
        if len(col):
            jaw[x] = col.max() + 12
    for y in range(int(fbox[1] + (chin - fbox[1]) * 0.6), h):
        half = int(fw * 0.12 + max(0, y - chin + 40) * 0.9)
        x0, x1 = max(0, ccx - half), min(w, ccx + half + 1)
        cols = np.arange(x0, x1)
        under = cols[y >= jaw[cols]]
        keep[y, under] = False
    keep[int(h * 0.965):] = False  # below the hair tips: only feet down there
    alpha = np.where(keep, alpha, 0)
    alpha[alpha < 40] = 0
    # drop stray bits (hand/shirt outline fragments) not connected to the head
    head = _flood(_mask(alpha > 0), (w // 2, int(h * 0.45)))
    alpha = np.where(head, alpha, 0)

    # ears: skin outside the face, beside it
    ears = skin & solid & ~filled
    ears[: fbox[1] + (fbox[3] - fbox[1]) // 4] = False
    ears[chin - 40:] = False
    return rgb, alpha, filled, ears, purple & solid, fbox


# hair colours, from the painting's hair (shadow, middle, light) and its darkest strands
HAIR_SHADOW = np.array([112, 68, 37])
HAIR_MID = np.array([150, 100, 56])
HAIR_LIGHT = np.array([184, 128, 76])
HAIR_LINE = np.array([88, 50, 26])


def paint_hair(region, crown, seed, strands=260):
    """Paint hair over `region` (painting-sized mask) as the painting draws it: brown,
    darker towards the edges, with strands that flow out of the crown and fall down.
    Returns an RGB array the size of the painting (only `region` is meaningful)."""
    h, w = region.shape
    m = Image.fromarray((region * 255).astype(np.uint8))
    depth = np.asarray(m.filter(ImageFilter.GaussianBlur(28))).astype(np.float32) / 255
    depth = np.clip((depth - 0.35) / 0.5, 0, 1)[..., None]
    base = HAIR_SHADOW + (HAIR_MID - HAIR_SHADOW) * depth
    base = base * _texture((h, w), 0.08, seed + 1, scale=6)[..., None]
    img = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8), "RGB")
    draw = ImageDraw.Draw(img)
    rng = np.random.default_rng(seed)
    inside = _grow(region, 6)
    cx, cy = crown
    for k in range(strands):
        ang = rng.uniform(-0.15, np.pi + 0.15)           # 0 = right, pi/2 = straight down
        r0 = rng.uniform(0, 50)
        x, y = cx + r0 * np.cos(ang), cy + r0 * np.sin(ang)
        dx, dy = np.cos(ang), np.sin(ang)
        pts = [(x, y)]
        for _ in range(400):
            dy += 0.035                                  # hair falls: bend towards straight down
            dx += rng.normal(0, 0.02)
            n = np.hypot(dx, dy)
            dx, dy = dx / n, dy / n
            x, y = x + dx * 7, y + dy * 7
            if not (0 <= x < w and 0 <= y < h) or not inside[int(y), int(x)]:
                break
            pts.append((x, y))
        if len(pts) < 4:
            continue
        kind = rng.random()
        if kind < 0.55:
            draw.line(pts, fill=tuple(HAIR_LINE), width=int(rng.integers(3, 6)), joint="curve")
        elif kind < 0.85:
            draw.line(pts, fill=tuple(HAIR_LIGHT), width=int(rng.integers(2, 5)), joint="curve")
        else:
            draw.line(pts, fill=tuple(INK), width=4, joint="curve")
    return np.asarray(img).astype(np.float32)


def outline(rgb, alpha, width=10):
    """Ink along the outside edge of the shape, like the painting's thick outline."""
    solid = alpha > 127
    alpha[~solid] = 0                  # faint leftovers would otherwise become ink lines
    shrunk = np.asarray(_mask(solid).filter(ImageFilter.MinFilter(width * 2 + 1))) > 127
    rgb[solid & ~shrunk] = INK
    alpha[solid & ~shrunk] = 255
    return rgb, alpha


def _poly_mask(shape, pts):
    m = Image.new("L", (shape[1], shape[0]))
    ImageDraw.Draw(m).polygon([tuple(map(float, p)) for p in pts], fill=255)
    return np.asarray(m) > 127


def _smooth(pts, n=12):
    """Catmull-Rom curve through the points (closed)."""
    p = np.array(pts, dtype=np.float32)
    out = []
    for i in range(len(p)):
        p0, p1, p2, p3 = p[i - 1], p[i], p[(i + 1) % len(p)], p[(i + 2) % len(p)]
        for t in np.linspace(0, 1, n, endpoint=False):
            t2, t3 = t * t, t * t * t
            out.append(0.5 * (2 * p1 + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2
                              + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    return out


def _fill_below_chin(alpha, fbox):
    """Back view: hair also hangs down the middle, where the chin and neck were, ending
    in pointed tips of different sizes like the painting's hair ends.

    `alpha` is the front head after splice(), so the hair is already shoulder length: the
    bottom edge runs from the left hair's ends to the right hair's ends."""
    out = alpha.copy()
    h, w = alpha.shape
    solid = alpha > 127
    cols = np.nonzero(solid.any(0))[0]
    x0, x1 = cols.min(), cols.max()
    bottoms = np.array([np.nonzero(solid[:, x])[0].max() if solid[:, x].any() else 0 for x in range(w)])
    left = bottoms[x0:x0 + (x1 - x0) // 4].max()
    right = bottoms[x1 - (x1 - x0) // 4:x1 + 1].max()
    rng = np.random.default_rng(7)
    edge = np.zeros(w)
    x = x0
    while x <= x1:                                   # one pointed tip at a time
        tw = int(rng.integers(45, 85))
        depth = rng.uniform(60, 120)
        t = (np.arange(tw) + 0.5) / tw
        seg = depth * (1 - np.abs(2 * t - 1)) ** 0.8
        edge[x:x + tw] = seg[:len(edge[x:x + tw])]
        x += tw
    for xx in range(x0, x1 + 1):
        f = (xx - x0) / max(1, x1 - x0)
        base = left * (1 - f) + right * f - 110     # tips hang below this line
        bottom = base + edge[xx]
        top = np.nonzero(solid[:, xx])[0]
        start = top.min() if len(top) else fbox[1]
        start = max(start, fbox[1])
        out[start:int(bottom) + 1, xx] = 255
    return out


def back_view(rgb, alpha, purple, fbox):
    """The back of her head: all hair (strands from the crown under the bow), the bow
    and band on top, and her thick outline. Returns (rgb, alpha, hair-only rgb)."""
    a = _fill_below_chin(alpha, fbox)
    region = a > 0
    cx = (fbox[0] + fbox[2]) / 2
    top = np.nonzero(region[:, int(cx)] & ~purple[:, int(cx)])[0]
    crown = (cx, top.min() + 40 if len(top) else fbox[1])
    hair = paint_hair(region, crown, seed=11)
    r = hair.copy()
    keep_band = _grow(purple, 10) & (alpha > 0)
    r[keep_band] = rgb[keep_band]
    r, a = outline(r, a.astype(np.float32), width=7)
    hair_o, _ = outline(hair.copy(), a.copy(), width=7)
    return r, a, hair_o


# Her face from the side, facing right, as (u, v) shares of the front face box, drawn like
# the game's girls (Wendy, Willow): the face sits close to the eye, a small pointed,
# slightly upturned nose, little lips, a pointed chin and a fairly straight jaw back to
# the ear. "*" marks a sharp corner; the rest is a smooth curve.
PROFILE = [
    (0.60, 0.06), (0.72, 0.16), (0.78, 0.30), (0.79, 0.44), (0.80, 0.52),   # forehead, brow
    (0.885, 0.625, "*"),                                                     # nose tip
    (0.815, 0.665), (0.80, 0.70),                                            # under the nose
    (0.815, 0.745), (0.795, 0.775, "*"), (0.805, 0.805),                     # lips
    (0.78, 0.88), (0.74, 0.965, "*"),                                        # chin
    (0.55, 0.925), (0.34, 0.85), (0.16, 0.72),                               # jaw to the ear
    (0.10, 0.50), (0.20, 0.22), (0.38, 0.07),                                # back, under the hair
]


def side_profile(fbox):
    """Outline (painting pixels) of her profile, from PROFILE: a closed curve, with the
    nose tip, mouth corner and chin kept sharp. The side face sprite draws her eye at
    about x 320-410, y 655-790 (see face_frames), just behind the brow."""
    x0, y0, x1, y1 = fbox
    W, H = x1 - x0, y1 - y0
    pts = []
    for p in PROFILE:
        q = (x0 + p[0] * W, y0 + p[1] * H)
        pts += [q, q] if len(p) > 2 else [q]   # a doubled point makes a sharp corner
    return pts


def side_view(rgb, alpha, purple, fbox):
    """Her head from the side, facing right: a profile face with an ear, hair over the
    top and down the back, the bow on top. Returns (rgb, alpha, hair-only rgb)."""
    h, w = alpha.shape
    x0, y0, x1, y1 = fbox
    W, H = x1 - x0, y1 - y0
    face = _poly_mask(alpha.shape, _smooth(side_profile(fbox)))
    xs, ys = np.nonzero(face)[1], np.nonzero(face)[0]
    # the head: the painting's silhouette, cut back to the profile in front of the face
    front_edge = np.full(h, w, dtype=np.float32)
    for y in range(h):
        c = np.nonzero(face[y])[0]
        if len(c):
            front_edge[y] = c.max()
    fringe_bottom = y0 + 0.22 * H
    yy, xx = np.mgrid[0:h, 0:w]
    cut = np.zeros_like(face)
    lower = yy > fringe_bottom
    cut |= lower & (xx > front_edge[:, None] + 2) & (yy < y1 + 0.02 * H)
    cut |= (yy >= y1 - 0.10 * H) & (xx > x0 + 0.15 * W)            # hair hangs behind, not in front
    # above the brow: the round top of the head, with the fringe just past the forehead
    ecx, ecy, erx, ery = x0 + 0.40 * W, y0 + 0.35 * H, 0.44 * W, 0.80 * H
    dome = ((xx - ecx) / erx) ** 2 + ((yy - ecy) / ery) ** 2 <= 1
    cut |= ~lower & (xx > ecx) & ~dome
    a = np.where(cut & ~face, 0, alpha)
    a = np.where(face, 255, a).astype(np.float32)
    # hairline: hair covers the top and back of the face
    hairline = _poly_mask(alpha.shape, _smooth([
        (x0 + u * W, y0 + v * H) for u, v in [
            (-0.2, -0.4), (0.95, -0.4), (0.93, 0.14), (0.70, 0.19), (0.45, 0.21), (0.27, 0.28),
            (0.15, 0.42), (0.12, 0.60), (0.15, 0.78), (0.05, 1.3), (-0.2, 1.3)]], n=10))
    skin = face & ~hairline
    hair_region = (a > 0) & ~skin
    crown = (x0 + 0.42 * W, y0 - 0.12 * H)
    hair = paint_hair(hair_region | skin, crown, seed=12)
    r = hair.copy()
    # face: smooth skin, a touch darker under the hair
    shade = np.asarray(_mask(hairline).filter(ImageFilter.GaussianBlur(14))).astype(np.float32)[..., None] / 255
    sk = SKIN * (1 - 0.12 * shade) * _texture((h, w), 0.04, 5)[..., None]
    r[skin] = sk[skin]
    # ear, on the hairline at eye level
    ear_c = (x0 + 0.17 * W, y0 + 0.60 * H)
    ear = Image.new("L", (w, h))
    d = ImageDraw.Draw(ear)
    ex, ey = 0.075 * W, 0.11 * H
    d.ellipse([ear_c[0] - ex, ear_c[1] - ey, ear_c[0] + ex, ear_c[1] + ey], fill=255)
    ear = np.asarray(ear) > 127
    r[ear] = SKIN * 0.97
    inner = np.zeros_like(ear)
    yy0, xx0 = np.mgrid[0:h, 0:w]
    inner |= ((xx0 - ear_c[0] + ex * 0.05) / (ex * 0.5)) ** 2 + ((yy0 - ear_c[1]) / (ey * 0.6)) ** 2 <= 1
    r[inner & ear] = SKIN * np.array([0.90, 0.80, 0.78])   # the shadowed inside of the ear
    rim = ear & ~(np.asarray(_mask(ear).filter(ImageFilter.MinFilter(11))) > 127)
    r[rim] = INK
    img = Image.fromarray(np.clip(r, 0, 255).astype(np.uint8))
    ImageDraw.Draw(img).arc([ear_c[0] - ex * 0.55, ear_c[1] - ey * 0.6, ear_c[0] + ex * 0.45, ear_c[1] + ey * 0.55],
                            200, 80, fill=tuple(INK), width=5)
    r = np.asarray(img).astype(np.float32).copy()
    # ink where the hair meets the face
    edge = skin & ~(np.asarray(_mask(skin).filter(ImageFilter.MinFilter(11))) > 127) & _grow(hair_region, 2)
    r[edge] = INK
    # her mouth: a short line in from the lips, turned up at the back in a little smile
    img = Image.fromarray(np.clip(r, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(img)
    d.line([(x0 + 0.715 * W, y0 + 0.758 * H), (x0 + 0.745 * W, y0 + 0.778 * H), (x0 + 0.80 * W, y0 + 0.776 * H)],
           fill=tuple(INK), width=6, joint="curve")
    r = np.asarray(img).astype(np.float32).copy()
    # the whole bow and the top of the band stay as painted (the round head-top cut must not
    # clip the bow's loops)
    dark = rgb.max(2) < 90             # the bow's own ink outline, not the front hair around it
    keep_band = (purple | (_grow(purple, 10) & dark)) & (alpha > 127) & (yy < y0 - 0.02 * H)
    r[keep_band] = rgb[keep_band]
    a = np.where(keep_band, alpha, a)
    r, a = outline(r, a)
    hair_o = hair.copy()
    hair_o[skin | ear] = r[skin | ear]
    hair_o, _ = outline(hair_o, a.copy())
    return r, a, hair_o


def splice(rgb, alpha, chin):
    """Shorten the hanging hair: rows below the splice point are replaced by the bottom
    TIPS_LEN rows of the hair (its pointed tips), crossfaded over SPLICE_BLEND rows."""
    rows = np.nonzero(alpha.max(1) > 0)[0]
    bottom = rows.max() + 1
    y0 = chin + SPLICE_BELOW_CHIN
    t0 = bottom - TIPS_LEN
    if t0 <= y0:
        return rgb, alpha
    r2, a2 = rgb.copy(), alpha.copy()
    r2[y0:], a2[y0:] = 0, 0
    seg_r, seg_a = rgb[t0 - SPLICE_BLEND:bottom], alpha[t0 - SPLICE_BLEND:bottom]
    dst0 = y0 - SPLICE_BLEND
    n = seg_a.shape[0]
    # crossfade: above the splice keep the original, fading into the tips segment
    for k in range(SPLICE_BLEND):
        f = (k + 0.5) / SPLICE_BLEND
        y = dst0 + k
        r2[y] = rgb[y] * (1 - f) + seg_r[k] * f
        a2[y] = alpha[y] * (1 - f) + seg_a[k] * f
    r2[y0:dst0 + n] = seg_r[SPLICE_BLEND:]
    a2[y0:dst0 + n] = seg_a[SPLICE_BLEND:]
    return r2, a2


def compose(rgb, alpha, sx, ox, oy, s):
    img = Image.fromarray(np.dstack([np.clip(rgb, 0, 255), alpha]).astype(np.uint8), "RGBA")
    W = int(img.width * s * sx)
    H = int(img.height * s)
    img = img.resize((W, H), Image.LANCZOS)
    out = Image.new("RGBA", (FRAME_W, FRAME_H))
    out.alpha_composite(img, (int(round(ox)), int(round(oy))))
    arr = np.asarray(out).copy()
    arr[arr[..., 3] < 8] = 0           # resampling haze; the build would show it as a faint line
    return Image.fromarray(arr, "RGBA")


def placement(fbox):
    """Scale and offset that put the painting's face on the front head frame:
    head pixel = painting pixel * s + (ox, oy)."""
    s = (FACE_FRONT[2] - FACE_FRONT[0]) / (fbox[2] - fbox[0])
    return s, FACE_FRONT[0] - fbox[0] * s, FACE_FRONT[1] - fbox[1] * s


def frames():
    rgb, alpha, face, ears, purple, fbox = load()
    s, ox, oy = placement(fbox)
    out = {0: (rgb.copy(), alpha.copy())}
    cx = (fbox[0] + fbox[2]) / 2
    hair_for_hat = {0: paint_hair(alpha > 0, (cx, fbox[1] - 0.25 * (fbox[3] - fbox[1])), seed=10)}
    r, a, hair_for_hat[1] = side_view(rgb, alpha, purple, fbox)
    face_skin_side = _poly_mask(alpha.shape, _smooth(side_profile(fbox)))
    out[1] = (r, a)
    sr, sa = splice(rgb.copy(), alpha.copy(), fbox[3])
    r, a, hair_for_hat[2] = back_view(sr, sa, purple, fbox)
    out[2] = (r, a)

    result = {}
    for i, (r, a) in out.items():
        if i != 2:                     # the back view is made from the spliced front head
            r, a = splice(r, a, fbox[3])
        sx = SIDE_SQUEEZE if i == 1 else 1.0
        if i == 1:
            cx = (fbox[0] + fbox[2]) / 2 * s * sx
            oxi = FACE_SIDE_CX - cx
        else:
            oxi = ox
        result[("headbase", i)] = compose(r, a, sx, oxi, oy, s)
        # hat version: no bow/band; the hat covers the top of the head
        rh, ah = r.copy(), a.copy()
        top = int(fbox[1] - (fbox[3] - fbox[1]) * 0.30)
        ah[:top] = 0
        # the band and its ink outline become hair; then the silhouette gets its outline back
        pr = _grow(purple, 9) & (ah > 0)
        if i == 1:
            pr &= ~_grow(face_skin_side, 2)
        rh[pr] = hair_for_hat[i][pr]
        rh, ah = outline(rh, ah.astype(np.float32), width=6)
        result[("headbase_hat", i)] = compose(rh, ah, sx, oxi, oy, s)
    return result


if __name__ == "__main__":
    import sys
    dst = sys.argv[1] if len(sys.argv) > 1 else "."
    for (folder, i), img in frames().items():
        os.makedirs(os.path.join(dst, folder), exist_ok=True)
        img.save(os.path.join(dst, folder, "%s-%d.png" % (folder, i)))
    print("wrote head frames to", dst)
