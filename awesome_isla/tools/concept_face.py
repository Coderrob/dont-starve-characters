"""Isla's facial features, lifted from her concept painting.

The template's face frames belong to a cat character: almond eyes with a spike at the
corner, a cat nose, and mouths with fangs. Isla's face in the painting is different: big
round white eyes in heavy black rings with lashes, a small nose stroke, hatched pink blush
on both cheeks and a gentle smile. This module cuts those features out of the painting
(tools/concept/awesome_isla_cutout.png), with clean transparency, so make_isla_art.py can
build every face expression from them.

The features are the holes in the face's skin: flood the skin, and whatever it surrounds
(eyes, nose, mouth, blush hatching) is a feature. Blush is pink skin, not a hole, so each
blush is the pink area around its hatching.
"""
import numpy as np
from PIL import Image

import concept_head as ch


def _label(mask):
    """Connected components of a boolean mask: list of (ys, xs) index arrays, biggest first."""
    seen = np.zeros_like(mask, bool)
    h, w = mask.shape
    comps = []
    for y0, x0 in zip(*np.nonzero(mask)):
        if seen[y0, x0]:
            continue
        stack, ys, xs = [(y0, x0)], [], []
        seen[y0, x0] = True
        while stack:
            y, x = stack.pop()
            ys.append(y)
            xs.append(x)
            for ny, nx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
                if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and not seen[ny, nx]:
                    seen[ny, nx] = True
                    stack.append((ny, nx))
        comps.append((np.array(ys), np.array(xs)))
    return sorted(comps, key=lambda c: -len(c[0]))


def _bbox(comp):
    ys, xs = comp
    return xs.min(), ys.min(), xs.max() + 1, ys.max() + 1


def _cut(rgb, alpha_map, box, pad):
    """RGBA piece of the painting inside box (+pad), with the skin colour taken back out
    of its semi-transparent pixels so it composites cleanly over any skin."""
    x0, y0, x1, y1 = box
    x0, y0, x1, y1 = max(0, x0 - pad), max(0, y0 - pad), x1 + pad, y1 + pad
    c = rgb[y0:y1, x0:x1].astype(np.float32)
    a = alpha_map[y0:y1, x0:x1, None]
    col = np.where(a > 0.02, (c - (1 - a) * ch.SKIN) / np.maximum(a, 0.02), c)
    out = np.dstack([np.clip(col, 0, 255), np.clip(a[..., 0] * 255, 0, 255)]).astype(np.uint8)
    return Image.fromarray(out, "RGBA"), (x0, y0)


def features():
    """{name: (piece image, (x, y) of its top-left corner in the cutout)} for
    eye_left, eye_right, nose, mouth, blush_left and blush_right."""
    a = np.asarray(Image.open(ch.CUTOUT).convert("RGBA")).astype(np.float32)
    rgb, solid = a[..., :3], a[..., 3] > 200
    h, w = solid.shape
    near_skin = (np.abs(rgb - ch.SKIN).max(2) < 34) & solid
    face = ch._flood(ch._mask(near_skin), (w // 2, int(h * 0.45)))
    outside = ch._flood(ch._mask(~face), (0, 0))
    holes = (face | ~outside) & ~face

    comps = _label(holes)
    eyes = sorted(comps[:2], key=lambda c: c[1].mean())
    eye_bottom = max(_bbox(e)[3] for e in eyes)
    mid_x = (eyes[0][1].mean() + eyes[1][1].mean()) / 2
    rest = [c for c in comps[2:] if len(c[0]) > 12 and _bbox(c)[1] > eye_bottom - 40]
    mouth = max(rest, key=lambda c: _bbox(c)[2] - _bbox(c)[0])
    rest = [c for c in rest if c is not mouth]
    nose = min(rest, key=lambda c: abs(c[1].mean() - mid_x) + abs(c[0].mean() - eye_bottom))
    hatches = [c for c in rest if c is not nose and abs(c[1].mean() - mid_x) > 40]

    # alpha: features are dark ink (and the eyes' white) against skin
    dist = np.abs(rgb - ch.SKIN).max(2)
    ink_alpha = np.clip((dist - 14) / 50, 0, 1) * solid

    out = {}
    eyes_area = np.zeros((h, w), bool)
    for name, eye in zip(("eye_left", "eye_right"), eyes):
        box = _bbox(eye)
        m = np.zeros((h, w), bool)
        m[eye] = True
        filled = ~ch._flood(ch._mask(~m), (0, 0)) | m  # ring, lashes and the white inside
        eyes_area |= filled
        alpha = np.where(ch._grow(filled, 1), np.maximum(ink_alpha, filled * 1.0), 0)
        out[name] = _cut(rgb, alpha, box, 4)
    for name, comp in (("nose", nose), ("mouth", mouth)):
        m = ch._grow(_comp_mask(comp, h, w), 3)
        out[name] = _cut(rgb, ink_alpha * m, _bbox(comp), 4)

    # blush: the pink around each cheek's hatching, softly (kept clear of the jaw outline)
    edge = ch._grow(outside, 8) | ch._grow(eyes_area, 4)
    pink = np.clip((ch.SKIN[1] - rgb[..., 1] - (ch.SKIN[2] - rgb[..., 2]) * 0.4 - 4) / 16, 0, 0.9) * solid
    for name, side in (("blush_left", [c for c in hatches if c[1].mean() < mid_x]),
                       ("blush_right", [c for c in hatches if c[1].mean() >= mid_x])):
        boxes = [_bbox(c) for c in side]
        box = (min(b[0] for b in boxes) - 22, min(b[1] for b in boxes) - 14,
               max(b[2] for b in boxes) + 22, max(b[3] for b in boxes) + 14)
        m = np.zeros((h, w), bool)
        m[box[1]:box[3], box[0]:box[2]] = True
        hatch = np.zeros((h, w), bool)
        for c in side:
            hatch[c] = True
        alpha = np.where(ch._grow(hatch, 2), np.maximum(ink_alpha, pink), pink) * m * ~edge
        out[name] = _cut(rgb, alpha, box, 0)
    return out


def _comp_mask(comp, h, w):
    m = np.zeros((h, w), bool)
    m[comp] = True
    return m


if __name__ == "__main__":
    import sys
    dst = sys.argv[1]
    for name, (img, (x, y)) in features().items():
        print(name, "at", (x, y), "size", img.size)
        img.save("%s/%s.png" % (dst, name))
