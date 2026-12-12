"""In-game head sprites (headbase / headbase_hat, front / side / back) cut from the
concept art (tools/concept/awesome_isla_cutout.png).

The game draws the eyes and mouth from the separate, animated "face" symbol, so the
head itself must have a blank face, sitting where the template expects it:
  * the face is found by flood-filling the skin, and its holes (eyes, nose, mouth,
    blush) are filled with smoothly interpolated, lightly textured skin;
  * everything below the chin that belongs to the body (neck, shirt, arms, hands)
    is removed, keeping the long hair that hangs beside it;
  * back view: face and ears are replaced with hair; side view: the head is
    narrowed and the back half of the face becomes hair behind a new hairline;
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


def hair_texture(rgb, alpha, shape):
    """Hair texture with its own ink strands: a real patch of the concept's hanging hair,
    tiled across (alternately mirrored so the seams don't show) and stretched down."""
    h, w = alpha.shape
    brown = (rgb[..., 0] - rgb[..., 1] > 28) & (rgb[..., 0] - rgb[..., 2] > 35) & (alpha > 200)
    band = slice(int(h * 0.60), int(h * 0.78))
    good = np.array([brown[band, x].mean() > 0.55 for x in range(w // 2)])
    # longest run of good columns on the left side
    best, cur, start = (0, 0), 0, 0
    for x, g in enumerate(good):
        if g:
            if cur == 0:
                start = x
            cur += 1
            if cur > best[1] - best[0]:
                best = (start, x + 1)
        else:
            cur = 0
    patch = rgb[band, best[0]:best[1]]
    patch = np.asarray(Image.fromarray(patch.astype(np.uint8)).resize((patch.shape[1], shape[0]), Image.BICUBIC))
    tiles = []
    k = 0
    while sum(t.shape[1] for t in tiles) < shape[1]:
        tiles.append(patch if k % 2 == 0 else patch[:, ::-1])
        k += 1
    return np.concatenate(tiles, axis=1)[:, :shape[1]].astype(np.float32)


def _ink_edge(rgb, region, alpha, width=6):
    """Ink line along the edge where region meets transparency or the rest of the head."""
    inside = region & (alpha > 0)
    shrunk = np.asarray(_mask(inside).filter(ImageFilter.MinFilter(width * 2 + 1))) > 127
    edge = inside & ~shrunk
    rgb[edge] = INK
    return rgb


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
    return out


def placement(fbox):
    """Scale and offset that put the painting's face on the front head frame:
    head pixel = painting pixel * s + (ox, oy)."""
    s = (FACE_FRONT[2] - FACE_FRONT[0]) / (fbox[2] - fbox[0])
    return s, FACE_FRONT[0] - fbox[0] * s, FACE_FRONT[1] - fbox[1] * s


def frames():
    rgb, alpha, face, ears, purple, fbox = load()
    s, ox, oy = placement(fbox)
    hair = hair_texture(rgb, alpha, alpha.shape)
    # roll the texture so a tile seam isn't centred on the face
    hair = np.roll(hair, (fbox[0] + fbox[2]) // 2 - 20, axis=1)

    out = {}
    # front
    out[0] = (rgb.copy(), alpha.copy())
    # back: face and ears become hair, with an ink outline along the new silhouette
    back = rgb.copy()
    region = _grow(face | ears, 10) & (alpha > 0)
    back[region] = hair[region]
    back = _ink_edge(back, region & ~_grow(~(alpha > 0), 0), alpha)
    out[2] = (back, alpha.copy())
    # side (facing right): back 45% of the face is hair behind a curved hairline
    side = rgb.copy()
    fx0, fy0, fx1, fy1 = fbox
    xx, yy = np.meshgrid(np.arange(alpha.shape[1]), np.arange(alpha.shape[0]))
    t = np.clip((yy - fy0) / max(1, fy1 - fy0), 0, 1)
    # curved hairline with strand tips flicking forward
    hairline = fx0 + (fx1 - fx0) * (0.40 + 0.12 * np.sin(np.pi * t)) + 16 * np.abs(np.sin(yy * 0.045))
    back_half = (face & (xx < hairline)) | ears
    region = _grow(back_half, 6) & (alpha > 0) & ~(face & (xx >= hairline + 6))
    side[region] = hair[region]
    line = np.abs(xx - hairline) < 4.5
    side[line & face & ~ears] = INK
    out[1] = (side, alpha.copy())

    result = {}
    for i, (r, a) in out.items():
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
        pr = purple & (ah > 0)
        rh[pr] = hair[pr]
        result[("headbase_hat", i)] = compose(rh, ah, sx, oxi, oy, s)
    return result


if __name__ == "__main__":
    import sys
    dst = sys.argv[1] if len(sys.argv) > 1 else "."
    for (folder, i), img in frames().items():
        os.makedirs(os.path.join(dst, folder), exist_ok=True)
        img.save(os.path.join(dst, folder, "%s-%d.png" % (folder, i)))
    print("wrote head frames to", dst)
