"""In-game head sprites (headbase / headbase_hat, front / side / back) cut from the
concept art (tools/concept/awesome_isla_cutout.png).

The game draws the eyes and mouth from the separate, animated "face" symbol, so the
head itself must have a blank face, sitting where the template expects it:
  * the face is found by flood-filling the skin, and its holes (eyes, nose, mouth,
    blush) are filled with smoothly interpolated, lightly textured skin;
  * everything below the chin that belongs to the body (neck, shirt, arms, hands)
    is removed, keeping the long hair that hangs beside it;
  * side and back views use the matching turnaround sheets;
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
FRAME_H = 360  # include the full hair length before splitting off the moving locks
# where the blank face must land in the 300px-wide frames (from the template-fitted head)
FACE_FRONT = (94, 136, 218)      # left x, top y, right x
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


def compose(rgb, alpha, ox, oy, s):
    img = Image.fromarray(np.dstack([np.clip(rgb, 0, 255), alpha]).astype(np.uint8), "RGBA")
    W = int(img.width * s)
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


def turnaround(filename):
    """Register the two views to the face, chin and crown of the front frame.
    Both sheets share coordinates so changing hats leaves the eye and hair in place.
    """
    sheet = Image.open(os.path.join(HERE, "concept", filename)).convert("RGBA")
    if sheet.size != (1774, 887):
        raise ValueError(f"Unexpected turnaround size for {filename}: {sheet.size}")
    for frame, left, x in [(1, 200, 39), (2, 1020, 42)]:
        tile = sheet.crop((left, 0, left + 560, 887))
        tile = tile.resize((224, 355), Image.LANCZOS)
        # Drop low-alpha speckles around the ink before atlas compression.
        tile.putalpha(tile.getchannel("A").point(lambda v: v if v >= 12 else 0))
        canvas = Image.new("RGBA", (FRAME_W, FRAME_H))
        canvas.alpha_composite(tile, (x, 1))
        yield frame, canvas


def frames():
    rgb, alpha, _, _, purple, fbox = load()
    s, ox, oy = placement(fbox)
    result = {("headbase", 0): compose(rgb, alpha, ox, oy, s)}

    # The front hat hides the crown. Fill the band with hair under its brim.
    crown = ((fbox[0] + fbox[2]) / 2, fbox[1] - 0.25 * (fbox[3] - fbox[1]))
    hair = paint_hair(alpha > 0, crown, seed=10)
    alpha[:int(fbox[1] - (fbox[3] - fbox[1]) * 0.30)] = 0
    band = _grow(purple, 9) & (alpha > 0)
    rgb[band] = hair[band]
    rgb, alpha = outline(rgb, alpha, width=6)
    result[("headbase_hat", 0)] = compose(rgb, alpha, ox, oy, s)

    for folder, sheet in [("headbase", "turnaround.png"), ("headbase_hat", "turnaround_hat.png")]:
        for i, img in turnaround(sheet):
            result[folder, i] = img
    return result


if __name__ == "__main__":
    import sys
    dst = sys.argv[1] if len(sys.argv) > 1 else "."
    for (folder, i), img in frames().items():
        os.makedirs(os.path.join(dst, folder), exist_ok=True)
        img.save(os.path.join(dst, folder, "%s-%d.png" % (folder, i)))
    print("wrote head frames to", dst)
