"""Assemble Isla's electric-shock poses and inventory icon."""

from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

from sprites import SpriteSet

INK = (16, 12, 9, 255)


def shock_heads(parts: SpriteSet, sheet: Image.Image) -> None:
    """Fit both painted skulls to the same eye line and jaw as the front head."""
    if sheet.size != (1536, 1024):
        raise ValueError("Check the shock sheet registration after changing its size")
    # The two skulls share a baseline but the bow makes their bounds asymmetric.
    # Register by the centre of the nose so the hat swap cannot shift the skull.
    for symbol, centre in (("headbase", 414), ("headbase_hat", 1143)):
        tile = sheet.crop((centre - 360, 0, centre + 360, sheet.height))
        tile = tile.resize((230, 328), Image.Resampling.LANCZOS)
        tile.putalpha(tile.getchannel("A").point(lambda a: 0 if a < 16 else 255 if a > 245 else a))
        frame = Image.new("RGBA", parts.image(symbol, 0).size)
        pivot = parts.pivot(symbol, 0)
        frame.alpha_composite(tile, (round(pivot[0] - tile.width / 2), 4))
        parts.replace(symbol, 3, frame, pivot)


def swap_icon(template_icon: Image.Image, cutout_path: Path) -> Image.Image:
    """Draw Isla's head and bow on a paper backing, the size of the template's icon."""
    t = np.asarray(template_icon.convert("RGBA"))
    paper_px = t[(t[..., 3] > 200) & (t[..., :3].min(2) > 120)][:, :3]
    paper = tuple(int(c) for c in np.median(paper_px, 0)) if len(paper_px) else (196, 178, 140)
    cut = Image.open(cutout_path).convert("RGBA")
    head = cut.crop((0, 0, cut.width, int(cut.height * 0.75)))
    head = head.crop(head.getbbox())
    pad = 14
    box = (template_icon.width - 2 * pad, template_icon.height - 2 * pad)
    k = min(box[0] / head.width, box[1] / head.height)
    head = head.resize((max(1, int(head.width * k)), max(1, int(head.height * k))), Image.Resampling.LANCZOS)
    out = Image.new("RGBA", template_icon.size)
    pos = ((out.width - head.width) // 2, (out.height - head.height) // 2)
    sil = Image.new("L", out.size)
    sil.paste(head.getchannel("A"), pos)
    back = sil.filter(ImageFilter.MaxFilter(13))
    out.paste(INK, mask=back)
    out.paste((*paper, 255), mask=back.filter(ImageFilter.MinFilter(5)))
    out.alpha_composite(head, pos)
    return out


def replace(parts: SpriteSet, cutout_path: Path) -> None:
    """Replace the shock heads and the inventory icon with Isla's."""
    with Image.open(Path(cutout_path).with_name("shock.png")) as source:
        shock_heads(parts, source.convert("RGBA"))
    parts.replace("SWAP_ICON", 0, swap_icon(parts.image("SWAP_ICON", 0), cutout_path))
