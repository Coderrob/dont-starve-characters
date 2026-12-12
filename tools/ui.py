"""Generate DST portraits, icons and nameplates, or compile hand-drawn UI PNGs."""
import random
import warnings
from pathlib import Path
from xml.etree import ElementTree as ET

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from ktex import write_tex

GOLD_PAPER = (226, 190, 120)
GREY_PAPER = (110, 110, 110)


def _paths(root, character):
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


def assets(root, character):
    """Map source PNG paths to the element names DST requests in their XML."""
    # The wardrobe and nameplates use different element and texture names.
    aliases = {"oval": f"{character}_none_oval.tex",
               "name": f"{character}.tex", "gold": f"{character}.tex"}
    return {path: aliases.get(role, path.with_suffix(".tex").name)
            for role, path in _paths(Path(root), character).items()}


def _load(path):
    with Image.open(path) as source:
        image = source.convert("RGBA")
    if image.getbbox() is None:
        raise ValueError(f"No visible artwork in {path}")
    return image


def _crop(image, box, key):
    if box is None:
        return image
    if not (isinstance(box, (list, tuple)) and len(box) == 4
            and all(isinstance(v, int) for v in box)
            and 0 <= box[0] < box[2] <= image.width
            and 0 <= box[1] < box[3] <= image.height):
        raise ValueError(f"Invalid {key} {box} for source size {image.size}")
    crop = image.crop(box)
    if crop.getbbox() is None:
        raise ValueError(f"No visible artwork inside {key} {box}")
    return crop


def fit(img, size, scale=1.0, anchor=(0.5, 0.5)):
    bb = img.getbbox()
    img = img.crop(bb)
    s = min(size[0] / img.width, size[1] / img.height) * scale
    img = img.resize((max(1, int(img.width * s)), max(1, int(img.height * s))), Image.LANCZOS)
    out = Image.new("RGBA", size)
    out.alpha_composite(img, (int((size[0] - img.width) * anchor[0]), int((size[1] - img.height) * anchor[1])))
    return out


def outline(img, color, px):
    a = img.getchannel("A").filter(ImageFilter.MaxFilter(px * 2 + 1))
    base = Image.new("RGBA", img.size, color + (0,))
    base.putalpha(a)
    base.alpha_composite(img)
    return base


def silhouette(img):
    out = Image.new("RGBA", img.size, (0, 0, 0, 0))
    out.putalpha(img.getchannel("A"))
    return Image.composite(Image.new("RGBA", img.size, (0, 0, 0, 255)), out, img.getchannel("A"))


# --------------------------------------------------------------------------- #
# name plates: cut-paper letters with a drop shadow, DST style
# --------------------------------------------------------------------------- #
def paper(size, base, seed):
    r = np.random.default_rng(seed)
    noise = r.normal(0, 1, (size[1] // 4 + 1, size[0] // 4 + 1))
    n = Image.fromarray(((noise - noise.min()) / np.ptp(noise) * 255).astype(np.uint8)).resize(size, Image.BICUBIC)
    n = np.asarray(n.filter(ImageFilter.GaussianBlur(2))).astype(np.float32) / 255 - 0.5
    fine = r.normal(0, 6, (size[1], size[0]))
    arr = np.clip(np.array(base, np.float32)[None, None, :] * (1 + 0.22 * n[:, :, None]) + fine[:, :, None], 0, 255)
    img = Image.fromarray(arr.astype(np.uint8), "RGB").convert("RGBA")
    d = ImageDraw.Draw(img)
    rr = random.Random(seed)
    for _ in range(40):  # little specks like the game's letters
        x, y = rr.randrange(size[0]), rr.randrange(size[1])
        d.ellipse((x, y, x + rr.randint(1, 3), y + rr.randint(1, 3)), fill=(60, 40, 30, 200))
    return img


def name_plate(text_lines, base, seed, font_path):
    W, H = 876, 434
    mask = Image.new("L", (W, H))
    rr = random.Random(3)
    if not isinstance(text_lines, list) or len(text_lines) not in (1, 2) or not all(
            isinstance(line, str) and line.strip() for line in text_lines):
        raise ValueError("name_lines must contain one or two nonempty strings")
    sizes = [150, 190] if len(text_lines) == 2 else [190]
    top = 18 if len(text_lines) == 2 else (H - sizes[0]) // 2
    for line, height in zip(text_lines, sizes):
        # Keep the font size and spacing for short names. Shrink long names
        # before rotation to leave room for the ink and shadow at the edges.
        fs = height
        while True:
            font = ImageFont.truetype(font_path, fs)
            widths = [font.getbbox(ch)[2] for ch in line]
            total = sum(widths) + 6 * (len(line) - 1)
            if total <= W - 48:
                break
            fs = int(fs * (W - 48) / total)
            if fs < 1:
                raise ValueError(f"Nameplate line too long: {line}")
        y = top + (height - fs) // 2
        x = (W - total) // 2
        for ch, w in zip(line, widths):
            g = Image.new("L", (w + 60, fs + 80))
            ImageDraw.Draw(g).text((30, 10), ch, font=font, fill=255)
            g = g.rotate(rr.uniform(-7, 7), resample=Image.BICUBIC)
            mask.paste(Image.new("L", g.size, 255), (x - 30, y + rr.randint(-8, 8)), g)
            x += w + 6
        top += height + 20
    letters = paper((W, H), base, seed)
    letters.putalpha(mask)
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    shadow.putalpha(mask.filter(ImageFilter.GaussianBlur(6)).point(lambda v: int(v * 0.55)))
    out = Image.new("RGBA", (W, H))
    out.alpha_composite(shadow, (10, 12))
    out.alpha_composite(letters)
    return out


# --------------------------------------------------------------------------- #
# compile to .tex + .xml
# --------------------------------------------------------------------------- #
def compile_png(png_path, element_name=None):
    """Write a padded, mipmapped KTEX texture and its single-element atlas."""
    path = Path(png_path)
    img = _load(path)
    w, h = img.size
    W, H = 1 << (w - 1).bit_length(), 1 << (h - 1).bit_length()
    padded = Image.new("RGBA", (W, H))
    padded.paste(img, (0, 0))
    tex = path.with_suffix(".tex")
    write_tex(padded, tex)
    atlas = ET.Element("Atlas")
    ET.SubElement(atlas, "Texture", filename=tex.name)
    ET.SubElement(ET.SubElement(atlas, "Elements"), "Element",
                  name=element_name or tex.name,
                  u1=str(0.5 / W), u2=str((w - 0.5) / W),
                  v1=str(1 - (h - 0.5) / H), v2=str(1 - 0.5 / H))
    ET.ElementTree(atlas).write(path.with_suffix(".xml"), encoding="utf-8")


def compile_all(root, character):
    """Compile the twelve UI images without regenerating their source PNGs."""
    jobs = assets(root, character)
    for path in jobs:
        if not path.is_file():
            raise FileNotFoundError(path)
    for path, element in jobs.items():
        compile_png(path, element)


def _nameplates(root, character, config, paths):
    font = config.get("font")
    if font:
        # Pillow searches system fonts by filename when no local file exists.
        local = root / font
        font = str(local) if local.is_file() or Path(font).parent != Path(".") else font
        try:
            ImageFont.truetype(font, 16)
        except OSError:
            if not config.get("reuse_nameplates_if_font_missing", False):
                raise
            warnings.warn(f"Font {font} unavailable, reusing existing nameplate PNGs")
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


def generate(root, character, config):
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

    def frame(key, size):
        if not config.get(key):
            return Image.new("RGBA", size)
        with Image.open(root / config[key]) as source:
            return source.convert("RGBA").resize(size, Image.LANCZOS)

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
