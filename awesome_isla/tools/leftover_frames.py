"""Isla's versions of the template frames that were still the template's cat.

The character template (esctemplate) is a cat. Most of its frames are replaced elsewhere,
but a few were copied as they were:

  * the electric shock "x-ray" head (headbase-3, headbase_hat-3): a skull with cat ears.
    Here it becomes the template's skull on a black, x-ray version of Isla's own head
    (hair, hanging hair and bow) with white strands, like the game's own characters.
  * the shock cat-ear bones (hair-3, hair_hat-3) and shock tail bones (hairpigtails-3, -4):
    emptied, because Isla's x-ray hair is part of the shock head above.
  * SWAP_ICON-0, a cat head icon: Isla's head on the same paper backing.
  * face_sail-0, a cat mouth no player animation uses: emptied.

Run from make_isla_art.py after the head frames are made and before the long hair is
moved into the pigtail pieces (the shock head shows all of her hair).
"""
import os
import re

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

SCML_ENTRY = r'name="%s" width="(\d+)" height="(\d+)" pivot_x="([^"]+)" pivot_y="([^"]+)"'
INK = (16, 12, 9, 255)
XRAY_STRANDS = 16


def _path(root, folder, i):
    return os.path.join(root, folder, "%s-%d.png" % (folder, i))


def _pivot(scml, name):
    w, h, px, py = re.search(SCML_ENTRY % re.escape(name), scml).groups()
    return float(px) * int(w), (1 - float(py)) * int(h)


def _set_entry(scml, name, img, pivot):
    entry = 'name="%s" width="%d" height="%d" pivot_x="%.6f" pivot_y="%.6f"' % (
        name, img.width, img.height, pivot[0] / img.width, 1 - pivot[1] / img.height)
    return re.sub(SCML_ENTRY % re.escape(name), entry, scml)


def _largest(mask):
    """The largest 4-connected component of a boolean mask."""
    lab = np.zeros(mask.shape, np.int32)
    best, best_n, n = 0, 0, 0
    for y, x in zip(*np.nonzero(mask)):
        if lab[y, x]:
            continue
        n += 1
        stack, count = [(y, x)], 0
        lab[y, x] = n
        while stack:
            cy, cx = stack.pop()
            count += 1
            for ny, nx in ((cy + 1, cx), (cy - 1, cx), (cy, cx + 1), (cy, cx - 1)):
                if 0 <= ny < mask.shape[0] and 0 <= nx < mask.shape[1] and mask[ny, nx] and not lab[ny, nx]:
                    lab[ny, nx] = n
                    stack.append((ny, nx))
        if count > best_n:
            best, best_n = n, count
    return lab == best


def _filled(mask):
    """The mask with its holes filled."""
    m = Image.fromarray(((~mask) * 255).astype(np.uint8)).copy()  # copy: floodfill needs its own pixels
    ImageDraw.floodfill(m, (0, 0), 128)
    return np.asarray(m) != 128


def skull(template_head):
    """Just the skull of the template's shock head (no cat ears or hood)."""
    a = np.asarray(template_head.convert("RGBA"))
    white = (a[..., 3] > 200) & (a[..., :3].min(2) > 200)
    # opening drops the thin white stripes of the cat ears that touch the skull
    opened = Image.fromarray((white * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(11)).filter(ImageFilter.MaxFilter(11))
    bone = _filled(_largest(np.asarray(opened) > 127))
    keep = Image.fromarray((bone * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(9))
    out = a.copy()
    out[..., 3] = np.where(np.asarray(keep) > 127, a[..., 3], 0)
    return Image.fromarray(out, "RGBA")


def xray_hair(head, seed=3):
    """Isla's head silhouette in black, with white x-ray strands falling from the crown."""
    a = np.asarray(head.convert("RGBA"))[..., 3] > 127
    h, w = a.shape
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    out.paste(INK, mask=Image.fromarray((a * 255).astype(np.uint8)))
    inner = np.asarray(Image.fromarray((a * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(9))) > 127
    ys, xs = np.nonzero(a)
    crown = ((xs.min() + xs.max()) / 2, ys.min() + (ys.max() - ys.min()) * 0.25)
    strands = Image.new("L", (w, h))
    draw = ImageDraw.Draw(strands)
    rng = np.random.default_rng(seed)
    for k in range(XRAY_STRANDS):
        ang = np.pi * (k + rng.uniform(0.3, 0.7)) / XRAY_STRANDS
        r0 = rng.uniform(40, 70)
        x, y = crown[0] + r0 * np.cos(ang), crown[1] + r0 * np.sin(ang)
        dx, dy = np.cos(ang), np.sin(ang)
        pts = [(x, y)]
        for _ in range(120):
            dy += 0.06
            n = np.hypot(dx, dy)
            dx, dy = dx / n, dy / n
            x, y = x + dx * 3, y + dy * 3
            if not (0 <= x < w and 0 <= y < h) or not inner[int(y), int(x)]:
                break
            pts.append((x, y))
        if len(pts) > 3:
            draw.line(pts, fill=255, width=int(rng.integers(4, 7)))
    m = np.asarray(strands) > 127
    m &= inner
    arr = np.asarray(out).copy()
    arr[m, :3] = 245
    return Image.fromarray(arr, "RGBA")


def compose(layers):
    """Paste (image, pivot) layers in one head-local space. Returns (image, pivot)."""
    x0 = min(-p[0] for _, p in layers)
    y0 = min(-p[1] for _, p in layers)
    x1 = max(im.width - p[0] for im, p in layers)
    y1 = max(im.height - p[1] for im, p in layers)
    out = Image.new("RGBA", (int(np.ceil(x1 - x0)), int(np.ceil(y1 - y0))))
    for im, p in layers:
        out.alpha_composite(im, (int(round(-p[0] - x0)), int(round(-p[1] - y0))))
    return out, (-x0, -y0)


def swap_icon(template_icon, cutout_path):
    """Isla's head and bow on a paper backing, the size of the template's icon."""
    t = np.asarray(template_icon.convert("RGBA"))
    paper = t[(t[..., 3] > 200) & (t[..., :3].min(2) > 120)][:, :3]
    paper = tuple(int(c) for c in np.median(paper, 0)) if len(paper) else (196, 178, 140)
    cut = Image.open(cutout_path).convert("RGBA")
    head = cut.crop((0, 0, cut.width, int(cut.height * 0.75)))
    head = head.crop(head.getbbox())
    pad = 14
    box = (template_icon.width - 2 * pad, template_icon.height - 2 * pad)
    k = min(box[0] / head.width, box[1] / head.height)
    head = head.resize((max(1, int(head.width * k)), max(1, int(head.height * k))), Image.LANCZOS)
    out = Image.new("RGBA", template_icon.size)
    pos = ((out.width - head.width) // 2, (out.height - head.height) // 2)
    sil = Image.new("L", out.size)
    sil.paste(head.getchannel("A"), pos)
    back = sil.filter(ImageFilter.MaxFilter(13))
    out.paste(INK, mask=back)
    out.paste(paper + (255,), mask=back.filter(ImageFilter.MinFilter(5)))
    out.alpha_composite(head, pos)
    return out


def replace(src, dst, cutout_path):
    """Write Isla's versions of the leftover cat frames into dst (see the module notes)."""
    scml_path = os.path.join(dst, os.path.basename(dst.rstrip("/\\")) + ".scml")
    scml = open(scml_path, encoding="utf-8").read()
    template_scml = open(os.path.join(src, "esctemplate.scml"), encoding="utf-8").read()

    for folder in ("headbase", "headbase_hat"):
        name3 = "%s/%s-3.png" % (folder, folder)
        bone = skull(Image.open(_path(src, folder, 3)))
        her = Image.open(_path(dst, folder, 0)).convert("RGBA")
        img, pivot = compose([(xray_hair(her), _pivot(scml, "%s/%s-0.png" % (folder, folder))),
                              (bone, _pivot(template_scml, name3))])
        img.save(_path(dst, folder, 3))
        scml = _set_entry(scml, name3, img, pivot)

    for folder, i in (("hair", 3), ("hair_hat", 3), ("hairpigtails", 3), ("hairpigtails", 4), ("face_sail", 0)):
        size = Image.open(_path(src, folder, i)).size
        Image.new("RGBA", size).save(_path(dst, folder, i))

    icon = Image.open(_path(src, "SWAP_ICON", 0))
    swap_icon(icon, cutout_path).save(_path(dst, "SWAP_ICON", 0))

    with open(scml_path, "w", encoding="utf-8") as f:
        f.write(scml)
