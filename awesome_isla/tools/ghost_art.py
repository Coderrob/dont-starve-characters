"""Isla's ghost, from the template's ghost (tools/templates/ghost_parts).

The template ghost is the template cat's: almond cat eyes and two tufts that stick out at
its sides. Isla's ghost instead has:
  * round eyes (the open, angry and sad ones are made as wide as they are tall, keeping
    their lashes and expression; the closed ones stay as they are),
  * no side tufts (ghost_hairpigtails is emptied, like the game's own kid ghosts),
  * her purple bow on top of her head, cut from the painting, on every whole-ghost frame.

Called by make_isla_art.py; it writes exported/ghost_<name>_build next to the player art.
"""
import os
import re
import shutil

import numpy as np
from PIL import Image, ImageFilter

import concept_head

SCML_ENTRY = r'name="%s" width="(\d+)" height="(\d+)" pivot_x="([^"]+)" pivot_y="([^"]+)"'
ROUND_EYES = (0, 1, 2)       # open, angry, sad; 3 is closed
BOW_WIDTH = 0.55             # bow width, as a share of the ghost's body width
BOW_DOWN = 0.30              # how much of the bow's height overlaps the top of the head


def _components(mask):
    """Connected parts of a mask, as lists of (y, x) arrays (8-connected flood)."""
    seen = np.zeros_like(mask)
    parts = []
    for y, x in zip(*np.nonzero(mask)):
        if seen[y, x]:
            continue
        stack, ys, xs = [(y, x)], [], []
        seen[y, x] = True
        while stack:
            cy, cx = stack.pop()
            ys.append(cy)
            xs.append(cx)
            for ny in (cy - 1, cy, cy + 1):
                for nx in (cx - 1, cx, cx + 1):
                    if 0 <= ny < mask.shape[0] and 0 <= nx < mask.shape[1] and mask[ny, nx] and not seen[ny, nx]:
                        seen[ny, nx] = True
                        stack.append((ny, nx))
        parts.append((np.array(ys), np.array(xs)))
    return parts


def round_eyes(img):
    """Each eye (white plus its ink ring and lashes) stretched so its white is round."""
    a = np.asarray(img.convert("RGBA"))
    grown = np.asarray(Image.fromarray(((a[..., 3] > 20) * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(5))) > 127
    out = Image.new("RGBA", img.size)
    for ys, xs in _components(grown):
        if len(ys) < 30:
            continue
        x0, y0, x1, y1 = xs.min(), ys.min(), xs.max() + 1, ys.max() + 1
        piece = np.zeros_like(a)
        piece[ys, xs] = a[ys, xs]
        crop = Image.fromarray(piece[y0:y1, x0:x1], "RGBA")
        sub = piece[y0:y1, x0:x1]
        white = (sub[..., 3] > 200) & (sub[..., :3].min(2) > 200)
        if white.sum() < 10:
            out.alpha_composite(crop, (int(x0), int(y0)))
            continue
        wy, wx = np.nonzero(white)
        w, h = np.ptp(wx) + 1, np.ptp(wy) + 1
        kx, ky = np.sqrt(h / w), np.sqrt(w / h)
        cx, cy = x0 + wx.mean(), y0 + wy.mean()
        size = (max(1, int(round(crop.width * kx))), max(1, int(round(crop.height * ky))))
        crop = crop.resize(size, Image.LANCZOS)
        pos = (int(round(cx - (cx - x0) * kx)), int(round(cy - (cy - y0) * ky)))
        out.alpha_composite(crop, pos)
    return out


def bow():
    """The purple bow from the painting (with its ink outline), cropped to its bounding box."""
    rgb, alpha, face, ears, purple, fbox = concept_head.load()
    top = int(fbox[1] - (fbox[3] - fbox[1]) * 0.42)       # above the band: just the bow
    keep = np.asarray(Image.fromarray((purple * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(15))) > 127
    keep[top:] = False
    arr = np.dstack([np.clip(rgb, 0, 255), np.where(keep, alpha, 0)]).astype(np.uint8)
    img = Image.fromarray(arr, "RGBA")
    return img.crop(img.getbbox())


def body_with_bow(body, pivot):
    """The ghost body with the bow on top. Returns (image, new pivot in pixels)."""
    bb = body.getbbox()
    b = bow()
    w = int((bb[2] - bb[0]) * BOW_WIDTH)
    b = b.resize((w, int(b.height * w / b.width)), Image.LANCZOS)
    top = bb[1] - int(b.height * (1 - BOW_DOWN))
    extra = max(0, -top)
    out = Image.new("RGBA", (body.width, body.height + extra))
    out.alpha_composite(body, (0, extra))
    out.alpha_composite(b, ((bb[0] + bb[2] - w) // 2, top + extra))
    return out, (pivot[0], pivot[1] + extra)


def make(src, dst):
    """Copy the template ghost from src to dst and make it Isla's."""
    name = os.path.basename(dst.rstrip("/\\"))
    for folder in os.listdir(src):
        p = os.path.join(src, folder)
        if os.path.isdir(p):
            shutil.copytree(p, os.path.join(dst, folder), dirs_exist_ok=True)
    scml = open(os.path.join(src, "ghost_template.scml"), encoding="utf-8").read()

    for i in ROUND_EYES:
        p = os.path.join(dst, "ghost_eyes", "ghost_eyes-%d.png" % i)
        round_eyes(Image.open(p)).save(p)
    tufts = os.path.join(dst, "ghost_hairpigtails")
    for f in os.listdir(tufts):
        p = os.path.join(tufts, f)
        Image.new("RGBA", Image.open(p).size).save(p)

    # the bow goes on every whole-ghost frame: ghost_tail is the floating ghost, ghost_body
    # the one used when it's hit
    for folder in ("ghost_body", "ghost_tail"):
        for f in sorted(os.listdir(os.path.join(dst, folder))):
            entry = "%s/%s" % (folder, f)
            m = re.search(SCML_ENTRY % re.escape(entry), scml)
            if not m:
                continue
            w, h, px, py = m.groups()
            path = os.path.join(dst, folder, f)
            img, (qx, qy) = body_with_bow(Image.open(path).convert("RGBA"),
                                          (float(px) * int(w), (1 - float(py)) * int(h)))
            img.save(path)
            scml = re.sub(SCML_ENTRY % re.escape(entry), 'name="%s" width="%d" height="%d" pivot_x="%.6f" pivot_y="%.6f"' % (
                entry, img.width, img.height, qx / img.width, 1 - qy / img.height), scml)
    with open(os.path.join(dst, name + ".scml"), "w", encoding="utf-8") as f:
        f.write(scml)
