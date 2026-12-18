"""Generate DST portraits, icons and nameplates, or compile hand-drawn UI PNGs."""

import random
import warnings
from collections.abc import Sequence
from pathlib import Path
from typing import Literal, TypedDict
from xml.etree import ElementTree as ET

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from character import item_sources
from ktex import write_tex

GOLD_PAPER = (226, 190, 120)
GREY_PAPER = (110, 110, 110)
BOX_EDGES = 4  # left, top, right, bottom
MAX_NAME_LINES = 2


class UiOptions(TypedDict, total=False):
    """The "ui" settings of character.json. Paths are relative to the mod root unless absolute."""

    figure: str | Path
    ghost: str | Path
    head_box: list[int] | str  # a crop box, or "auto" to find the head in the figure
    ghost_box: list[int]
    portrait_frame: str | Path
    modicon_frame: str | Path
    font: str
    name_lines: list[str]
    grey_paper: Sequence[int]
    gold_paper: Sequence[int]
    reuse_nameplates_if_font_missing: bool


def _paths(root: Path, character: str) -> dict[str, Path]:
    images = root / "images"
    return {
        "portrait": root / "bigportraits" / f"{character}.png",
        "oval": root / "bigportraits" / f"{character}_none.png",
        "select": images / "selectscreen_portraits" / f"{character}.png",
        "silhouette": images / "selectscreen_portraits" / f"{character}_silho.png",
        "save": images / "saveslot_portraits" / f"{character}.png",
        "avatar": images / "avatars" / f"avatar_{character}.png",
        "ghost": images / "avatars" / f"avatar_ghost_{character}.png",
        "inspect": images / "avatars" / f"self_inspect_{character}.png",
        "map": images / "map_icons" / f"{character}.png",
        "name": images / f"names_{character}.png",
        "gold": images / f"names_gold_{character}.png",
        "icon": root / "modicon.png",
    }


def assets(root: Path | str, character: str) -> dict[Path, str]:
    """Map source PNG paths to the element names DST requests in their XML."""
    # The wardrobe and nameplates use different element and texture names.
    aliases = {"oval": f"{character}_none_oval.tex", "name": f"{character}.tex", "gold": f"{character}.tex"}
    images = {
        path: aliases.get(role, path.with_suffix(".tex").name)
        for role, path in _paths(Path(root), character).items()
    }
    for folder in item_sources(Path(root)):
        images[Path(root) / "images/inventoryimages" / f"{folder.name}.png"] = f"{folder.name}.tex"
    return images


def _load(path: Path) -> Image.Image:
    with Image.open(path) as source:
        image: Image.Image = source.convert("RGBA")
    if image.getbbox() is None:
        raise ValueError(f"No visible artwork in {path}")
    return image


HEAD_SHARE = 0.3  # "auto" head box: the top part of the visible figure
HEAD_MARGIN = 0.04


def auto_head_box(image: Image.Image) -> list[int]:
    """Return a crop box around the head: the top part of the figure's visible pixels."""
    visible = image.getbbox(alpha_only=True)
    if visible is None:
        raise ValueError("the figure is empty, so there's no head to find")
    if visible == (0, 0, image.width, image.height):
        raise ValueError(
            'head_box "auto" needs a figure with a see-through background: use `dst art --cutout`, '
            "or give the box as four numbers"
        )
    top, bottom = visible[1], visible[1] + max(1, round((visible[3] - visible[1]) * HEAD_SHARE))
    band = image.crop((0, top, image.width, bottom)).getbbox() or visible
    margin = round(max(band[2] - band[0], bottom - top) * HEAD_MARGIN)
    return [
        max(0, band[0] - margin),
        max(0, top - margin),
        min(image.width, band[2] + margin),
        min(image.height, bottom + margin),
    ]


def _crop(image: Image.Image, box: object, key: str) -> Image.Image:
    if box is None:
        return image
    if box == "auto":
        box = auto_head_box(image)
    if not (
        isinstance(box, (list, tuple))
        and len(box) == BOX_EDGES
        and all(isinstance(v, int) for v in box)
        and 0 <= box[0] < box[2] <= image.width
        and 0 <= box[1] < box[3] <= image.height
    ):
        raise ValueError(f"Invalid {key} {box} for source size {image.size}")
    left, top, right, bottom = box
    crop = image.crop((left, top, right, bottom))
    if crop.getbbox() is None:
        raise ValueError(f"No visible artwork inside {key} {box}")
    return crop


def fit(
    img: Image.Image,
    size: tuple[int, int],
    scale: float = 1.0,
    anchor: tuple[float, float] = (0.5, 0.5),
) -> Image.Image:
    """Crop the picture to what is drawn, scale it to fit SIZE (times SCALE) and place it by ANCHOR."""
    bb = img.getbbox()
    img = img.crop(bb)
    s = min(size[0] / img.width, size[1] / img.height) * scale
    img = img.resize((max(1, int(img.width * s)), max(1, int(img.height * s))), Image.Resampling.LANCZOS)
    out = Image.new("RGBA", size)
    out.alpha_composite(
        img, (int((size[0] - img.width) * anchor[0]), int((size[1] - img.height) * anchor[1]))
    )
    return out


def outline(img: Image.Image, color: tuple[int, int, int], px: int) -> Image.Image:
    """Return the picture with a solid COLOR outline PX pixels wide drawn around its opaque part."""
    a = img.getchannel("A").filter(ImageFilter.MaxFilter(px * 2 + 1))
    base = Image.new("RGBA", img.size, (*color, 0))
    base.putalpha(a)
    base.alpha_composite(img)
    return base


def silhouette(img: Image.Image) -> Image.Image:
    """Return a solid black copy of the picture that keeps its transparency."""
    out = Image.new("RGBA", img.size, (0, 0, 0, 0))
    out.putalpha(img.getchannel("A"))
    return Image.composite(Image.new("RGBA", img.size, (0, 0, 0, 255)), out, img.getchannel("A"))


# --------------------------------------------------------------------------- #
# name plates: cut-paper letters with a drop shadow, DST style
# --------------------------------------------------------------------------- #
def paper(size: tuple[int, int], base: Sequence[int], seed: int) -> Image.Image:
    """Return a SIZE sheet of mottled BASE-coloured paper; the same SEED gives the same sheet."""
    r = np.random.default_rng(seed)
    noise = r.normal(0, 1, (size[1] // 4 + 1, size[0] // 4 + 1))
    smooth = Image.fromarray(((noise - np.min(noise)) / np.ptp(noise) * 255).astype(np.uint8)).resize(
        size, Image.Resampling.BICUBIC
    )
    n = np.asarray(smooth.filter(ImageFilter.GaussianBlur(2))).astype(np.float32) / 255 - 0.5
    fine = r.normal(0, 6, (size[1], size[0]))
    arr = np.clip(
        np.array(base, np.float32)[None, None, :] * (1 + 0.22 * n[:, :, None]) + fine[:, :, None], 0, 255
    )
    img = Image.fromarray(arr.astype(np.uint8), "RGB").convert("RGBA")
    d = ImageDraw.Draw(img)
    rr = random.Random(seed)  # noqa: S311 - seeded jitter for reproducible art, not security
    for _ in range(40):  # little specks like the game's letters
        x, y = rr.randrange(size[0]), rr.randrange(size[1])
        d.ellipse((x, y, x + rr.randint(1, 3), y + rr.randint(1, 3)), fill=(60, 40, 30, 200))
    return img


def name_plate(text_lines: object, base: Sequence[int], seed: int, font_path: str) -> Image.Image:
    """Return the character's name as inked, slightly rotated letters on paper (one or two lines).

    Raise ValueError if TEXT_LINES is not one or two nonempty strings.
    """
    plate_w, plate_h = 876, 434
    mask = Image.new("L", (plate_w, plate_h))
    rr = random.Random(3)  # noqa: S311 - seeded jitter for reproducible art, not security
    if (
        not isinstance(text_lines, list)
        or len(text_lines) not in (1, 2)
        or not all(isinstance(line, str) and line.strip() for line in text_lines)
    ):
        raise ValueError("name_lines must contain one or two nonempty strings")
    sizes = [150, 190] if len(text_lines) == MAX_NAME_LINES else [190]
    top = 18 if len(text_lines) == MAX_NAME_LINES else (plate_h - sizes[0]) // 2
    for line, height in zip(text_lines, sizes, strict=True):
        # Keep the font size and spacing for short names. Shrink long names
        # before rotation to leave room for the ink and shadow at the edges.
        fs = height
        while True:
            font = ImageFont.truetype(font_path, fs)
            # FreeType measures in whole pixels; the stubs allow any font's floats.
            widths = [int(font.getbbox(ch)[2]) for ch in line]
            total = sum(widths) + 6 * (len(line) - 1)
            if total <= plate_w - 48:
                break
            fs = int(fs * (plate_w - 48) / total)
            if fs < 1:
                raise ValueError(f"Nameplate line too long: {line}")
        y = top + (height - fs) // 2
        x = (plate_w - total) // 2
        for ch, w in zip(line, widths, strict=True):
            g = Image.new("L", (w + 60, fs + 80))
            ImageDraw.Draw(g).text((30, 10), ch, font=font, fill=255)
            g = g.rotate(rr.uniform(-7, 7), resample=Image.Resampling.BICUBIC)
            mask.paste(Image.new("L", g.size, 255), (x - 30, y + rr.randint(-8, 8)), g)
            x += w + 6
        top += height + 20
    letters = paper((plate_w, plate_h), base, seed)
    letters.putalpha(mask)
    shadow = Image.new("RGBA", (plate_w, plate_h), (0, 0, 0, 0))
    shadow.putalpha(mask.filter(ImageFilter.GaussianBlur(6)).point(lambda v: int(v * 0.55)))
    out = Image.new("RGBA", (plate_w, plate_h))
    out.alpha_composite(shadow, (10, 12))
    out.alpha_composite(letters)
    return out


# --------------------------------------------------------------------------- #
# compile to .tex + .xml
# --------------------------------------------------------------------------- #
def compile_png(png_path: Path | str, element_name: str | None = None) -> None:
    """Write a padded, mipmapped KTEX texture and its single-element atlas."""
    path = Path(png_path)
    img = _load(path)
    w, h = img.size
    tex_w, tex_h = 1 << (w - 1).bit_length(), 1 << (h - 1).bit_length()
    padded = Image.new("RGBA", (tex_w, tex_h))
    padded.paste(img, (0, 0))
    tex = path.with_suffix(".tex")
    write_tex(padded, tex)
    atlas = ET.Element("Atlas")
    ET.SubElement(atlas, "Texture", filename=tex.name)
    ET.SubElement(
        ET.SubElement(atlas, "Elements"),
        "Element",
        name=element_name or tex.name,
        u1=str(0.5 / tex_w),
        u2=str((w - 0.5) / tex_w),
        v1=str(1 - (h - 0.5) / tex_h),
        v2=str(1 - 0.5 / tex_h),
    )
    ET.ElementTree(atlas).write(path.with_suffix(".xml"), encoding="utf-8")


def compile_all(root: Path, character: str) -> None:
    """Compile the twelve UI images without regenerating their source PNGs."""
    jobs = assets(root, character)
    for path in jobs:
        if not path.is_file():
            raise FileNotFoundError(path)
    for path, element in jobs.items():
        compile_png(path, element)


def _nameplates(
    root: Path, character: str, config: UiOptions, paths: dict[str, Path]
) -> dict[str, Image.Image]:
    font = config.get("font")
    if font:
        # Pillow searches system fonts by filename when no local file exists.
        local = root / font
        font = str(local) if local.is_file() or Path(font).parent != Path() else font
        try:
            ImageFont.truetype(font, 16)
        except OSError:
            if not config.get("reuse_nameplates_if_font_missing", False):
                raise
            warnings.warn(f"Font {font} unavailable, reusing existing nameplate PNGs", stacklevel=2)
        else:
            lines = config.get("name_lines", [character.replace("_", " ").upper()])
            return {
                "name": name_plate(lines, config.get("grey_paper", GREY_PAPER), 1, font),
                "gold": name_plate(lines, config.get("gold_paper", GOLD_PAPER), 2, font),
            }
    for role in ("name", "gold"):
        if not paths[role].is_file():
            raise FileNotFoundError(f"Supply {paths[role]} or configure a font to generate it")
    return {}


def generate(root: Path | str, character: str, config: UiOptions) -> None:
    """Generate and compile the standard character UI from artwork and settings.

    Artwork paths are relative to the mod root unless absolute. Crop boxes
    use source pixels (left, top, right, bottom). Omit the font to keep
    existing hand-painted nameplates.
    """
    root = Path(root)
    paths = _paths(root, character)
    figure = _load(root / config["figure"])
    head = _crop(figure, config.get("head_box"), "head_box")
    ghost = _crop(_load(root / config["ghost"]), config.get("ghost_box"), "ghost_box")

    def frame(key: Literal["portrait_frame", "modicon_frame"], size: tuple[int, int]) -> Image.Image:
        if not config.get(key):
            return Image.new("RGBA", size)
        with Image.open(root / config[key]) as source:
            resized: Image.Image = source.convert("RGBA").resize(size, Image.Resampling.LANCZOS)
            return resized

    portrait = frame("portrait_frame", (491, 654))
    portrait.alpha_composite(fit(figure, (300, 500)), (96, 118))
    icon = frame("modicon_frame", (128, 128))
    icon.alpha_composite(fit(head, (104, 104)), (12, 12))
    select = fit(figure, (188, 284), 0.96, (0.5, 1.0))
    avatar = fit(head, (64, 64), 0.98)
    marker = outline(fit(head, (64, 64), 0.86), (170, 30, 40), 2)
    images = {
        "portrait": portrait,
        "oval": portrait,
        "select": select,
        "silhouette": silhouette(select),
        "save": fit(head, (120, 104), 1.0, (0.5, 0.0)),
        "avatar": avatar,
        "ghost": fit(ghost, (64, 64)),
        "inspect": silhouette(avatar),
        "map": fit(marker, (64, 64)),
        "icon": icon,
        **_nameplates(root, character, config, paths),
    }
    for role, image in images.items():
        paths[role].parent.mkdir(parents=True, exist_ok=True)
        image.save(paths[role])
    compile_all(root, character)
