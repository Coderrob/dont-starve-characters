"""Isla's art plugin. The shared build command supplies the mod root and art config."""

import math
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFilter

import concept_head
import face_frames
import ghost_art
import hair_split
import leftover_frames
import sprite_details as sd
from concept_face import Feature
from sprites import SpriteSet, recolor

RGB = tuple[int, int, int]

# Original template fill colors for the clothing and exposed skin.
YELLOW = (242, 200, 76)
WHITE = (255, 255, 255)


def blush(img: Image.Image, color: RGB) -> Image.Image:
    """Draw a soft rosy cheek inside the template cheek area."""
    x0, y0, x1, y1 = img.getbbox() or (0, 0, img.width, img.height)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    rx, ry = (x1 - x0) * 0.32, (y1 - y0) * 0.26
    canvas = Image.new("RGBA", (img.width * 4, img.height * 4))
    ImageDraw.Draw(canvas).ellipse(
        ((cx - rx) * 4, (cy - ry) * 4, (cx + rx) * 4, (cy + ry) * 4), fill=(*color, 150)
    )
    return canvas.resize(img.size, Image.Resampling.LANCZOS).filter(ImageFilter.GaussianBlur(3))


def build_faces(parts: SpriteSet, face_scale: float) -> dict[str, Feature]:
    """Place Isla's painted features in the coordinate space of the animated face."""
    fbox = concept_head.load()[-1]
    s, ox, oy = concept_head.placement(fbox)
    head_pivot = parts.pivot("headbase", 0)
    t0 = face_frames.FACE_TO_HEAD[0]

    def place(x: float, y: float) -> tuple[float, float]:
        return x * s + ox - head_pivot[0] - t0[0], y * s + oy - head_pivot[1] - t0[1]

    builder = face_frames.FaceBuilder(place, s, face_scale, parts.image("face", 0), parts.pivot("face", 0))
    parts.transform("face", lambda im, i: builder.build(i, im, parts.pivot("face", i)))
    return builder.f


def move_long_hair(parts: SpriteSet) -> None:
    """Split out moving locks behind the body for the normal head poses."""
    frames = sorted({f for f, _, _, _ in hair_split.PIECES})
    heads = {i: parts.image("headbase", i) for i in frames}
    pivots = {i: parts.pivot("headbase", i) for i in frames}
    heads, pieces, masks = hair_split.split(heads, pivots, parts.image("headbase", 2))
    for i, head in heads.items():
        parts.replace("headbase", i, head)
        hat = parts.image("headbase_hat", i)
        # The unbanded profile has a slightly different outer contour.
        mask = hair_split.hair_below_ears(hat, "all", pivots[i][0]) if i == 1 else masks[i]
        parts.replace("headbase_hat", i, hair_split.cut_from_head(hat, mask))
    for i, (img, pivot) in pieces.items():
        parts.replace("hairpigtails", i, img, pivot)


def outfit(parts: SpriteSet, palette: Mapping[str, RGB], text: str) -> None:
    """Recolor the template's normal poses and preserve its x-ray frames."""
    tee, sleeve, trim = palette["shirt"], palette["sleeves"], palette["stitching"]
    leggings, shoes, skin = palette["leggings"], palette["shoes"], palette["skin"]
    shirt = sd.Tee(tee, sleeve, trim, palette["letters"])
    parts.transform(
        "torso",
        lambda im, i: im if i == 10 else sd.torso(recolor(im, YELLOW, tee, 80), i, shirt, text),
    )
    parts.transform(
        "torso_pelvis",
        lambda im, i: im if i == 10 else sd.torso_pelvis(recolor(im, YELLOW, leggings, 80), i, leggings),
    )
    parts.transform("skirt", lambda im, i: im if i == 4 else Image.new("RGBA", im.size))
    parts.transform(
        "arm_upper",
        lambda im, i: im if i >= 5 else sd.sleeve_upper(recolor(im, YELLOW, sleeve, 80), i, sleeve, trim),
    )
    parts.transform(
        "arm_upper_skin",
        lambda im, i: im if i == 2 else sd.sleeve_upper(recolor(im, WHITE, sleeve, 70), i, sleeve, trim),
    )
    parts.transform(
        "arm_lower",
        lambda im, i: sd.sleeve_lower(
            recolor(im, WHITE, sleeve, 70), i, parts.pivot("arm_lower", i), sleeve, trim
        ),
    )
    parts.transform("hand", lambda im, i: im if i == 15 else sd.hand(recolor(im, WHITE, skin), i, skin))
    parts.transform(
        "leg", lambda im, i: im if i >= 9 else sd.leg(recolor(im, WHITE, leggings, 70), i, leggings)
    )
    parts.transform("foot", lambda im, i: sd.foot(recolor(im, WHITE, shoes, 70), i, shoes))


def generate(root: Path | str, config: Mapping[str, Any]) -> None:
    """Build both rigs and the ghost portrait using the character's art settings."""
    root = Path(root)
    text = config["shirt_text"]
    if not isinstance(text, str) or any(ch not in sd.GLYPHS for ch in text):
        raise ValueError(f"shirt_text must use letters from {sorted(sd.GLYPHS)} or be empty")
    face_scale = config["face_scale"]
    if type(face_scale) not in (float, int) or not math.isfinite(face_scale) or face_scale <= 0:
        raise ValueError("face_scale must be positive")
    if not isinstance(config["palette"], dict):
        raise TypeError("palette must map color names to RGB arrays")
    palette: dict[str, RGB] = {}
    for key in ("skin", "blush", "shirt", "sleeves", "stitching", "letters", "leggings", "shoes"):
        rgb = config["palette"].get(key)
        if (
            not isinstance(rgb, list)
            or len(rgb) != 3
            or not all(type(c) is int and 0 <= c <= 255 for c in rgb)
        ):
            raise ValueError(f"palette.{key} must be an RGB array with values from 0 to 255")
        r, g, b = rgb
        palette[key] = (r, g, b)

    player = root / "exported" / root.name
    parts = SpriteSet(root / config["template"] / "esctemplate.scml")
    for (folder, i), img in concept_head.frames().items():
        parts.replace(folder, i, img)
    for symbol in ("hair", "hair_hat", "hairpigtails", "tail", "face_sail"):
        parts.clear(symbol)
    features = build_faces(parts, face_scale)
    parts.transform("cheeks", lambda im, _i: blush(im, palette["blush"]))
    outfit(parts, palette, text)
    leftover_frames.replace(parts, concept_head.CUTOUT)
    move_long_hair(parts)
    parts.save(player)

    ghost = ghost_art.make(
        root / config["ghost_template"],
        player.with_name(f"ghost_{root.name}_build"),
        concept_head.CUTOUT,
        features,
    )
    portrait = root / "tools" / "concept" / "ghost_portrait.png"
    portrait.parent.mkdir(parents=True, exist_ok=True)
    ghost.save(portrait)
