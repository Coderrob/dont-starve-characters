"""Dress the template's floating ghost with Isla's bow and round ink-ringed eyes."""

from collections.abc import Mapping
from pathlib import Path

from PIL import Image, ImageDraw

import face_frames
from concept_face import Feature
from sprites import SpriteSet


def bow(cutout: Path) -> Image.Image:
    """Keep the loops and central knot above the headband on the 719px cutout."""
    with Image.open(cutout) as source:
        ribbon: Image.Image = source.convert("RGBA").crop((0, 0, 719, 370))
    # The loops meet the band at the sides of the knot.
    mask = Image.new("L", ribbon.size)
    draw = ImageDraw.Draw(mask)
    draw.rectangle((0, 0, 718, 294), fill=255)
    draw.ellipse((317, 241, 443, 367), fill=255)
    ribbon.paste((0, 0, 0, 0), mask=mask.point(lambda v: 255 - v))
    return ribbon.crop(ribbon.getbbox())


def eyes(template: Image.Image, index: int, features: Mapping[str, Feature]) -> Image.Image:
    """Register the eyes to the whites in each expression. Keep the closed lids."""
    if index == 3:
        return template
    result = Image.new("RGBA", template.size)
    for name, eye in zip(("eye_left", "eye_right"), face_frames.template_eyes(template), strict=True):
        if index == 0:
            piece = features[name][0]
            # Match the painted rings' width and height, excluding the lashes.
            (white,) = face_frames.template_eyes(piece)
            face_frames.paste(result, piece, eye["c"], (42 / white["w"], 42 / white["h"]), white["c"])
        else:
            # Preserve the angry and shy lids on the two expressive frames.
            mid = template.width // 2
            left = 0 if name == "eye_left" else mid
            piece = template.crop((left, 0, left + mid, template.height))
            x, y = eye["c"]
            face_frames.paste(result, piece, (x, y), (35 / eye["w"], 37 / eye["h"]), (x - left, y))
    return result


def attach(parts: SpriteSet, symbol: str, index: int, ribbon: Image.Image) -> None:
    """Extend the canvas above the crown without changing the rig's body pivot."""
    body = parts.image(symbol, index)
    bbox = body.getbbox()
    if bbox is None:
        raise ValueError(f"{symbol}-{index} has no crown to attach the bow to")
    left, top, right, _ = bbox
    width = round((right - left) * 0.62)
    knot = ribbon.resize((width, round(width * ribbon.height / ribbon.width)), Image.Resampling.LANCZOS)
    y = top - round(knot.height * 0.78)
    extra = max(0, -y)
    out = Image.new("RGBA", (body.width, body.height + extra))
    out.alpha_composite(body, (0, extra))
    out.alpha_composite(knot, ((left + right - width) // 2, y + extra))
    px, py = parts.pivot(symbol, index)
    parts.replace(symbol, index, out, (px, py + extra))


def make(src: Path, dst: Path, cutout: Path, features: Mapping[str, Feature]) -> Image.Image:
    """Build the ghost rig into dst, and return its idle pose as the ghost portrait."""
    parts = SpriteSet(src / "ghost_template.scml")
    parts.clear("ghost_hairpigtails")
    parts.transform("ghost_eyes", lambda img, i: eyes(img, i, features))
    ribbon = bow(cutout)
    # Only the first two transition frames have an intact crown.
    for symbol in ("ghost_tail", "ghost_body", "ghost_FX"):
        for i in (8, 9) if symbol == "ghost_FX" else parts.indices(symbol):
            attach(parts, symbol, i, ribbon)
    parts.save(dst)

    # Use the same floating pose for the avatar. The idle bank places the
    # eye pivot 6.75px right and 421.7px above the tail pivot.
    portrait = parts.image("ghost_tail", 0).copy()
    x, y = parts.pivot("ghost_tail", 0)
    ex, ey = parts.pivot("ghost_eyes", 0)
    portrait.alpha_composite(parts.image("ghost_eyes", 0), (round(x + 6.75 - ex), round(y - 421.7 - ey)))
    return portrait
