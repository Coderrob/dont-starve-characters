"""Extract front-view source pieces from one standing, large-headed survivor drawing."""

import json
import re
import tempfile
from itertools import count
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw

from cutout_concept import cutout

Point = tuple[int, int]
Layout = dict[str, list[Point]]
OPAQUE = 255
MIN_SIZE = 32
MIN_POINTS = 3
DIMENSIONS = 2


def matches(name: str, path: Path) -> bool:
    return path.stem.lower() == f"{name}-concept".lower() and path.suffix.lower() in {".png", ".jpg", ".jpeg"}


def discover(root: Path) -> Path:
    found = list(filter(lambda path: matches(root.name, path), root.iterdir()))
    if len(found) != 1:
        raise ValueError(f"expected one {root.name}-concept.png or .jpg, found {len(found)}. Use --painting")
    return found[0]


def figure(path: Path) -> Image.Image:
    with Image.open(path) as source:
        rgba: Image.Image = source.convert("RGBA")
    if rgba.getchannel("A").getextrema()[0] == OPAQUE:
        rgba = cutout(path, preserve_colour=True)
    return trim(rgba, path)


def trim(rgba: Image.Image, path: Path) -> Image.Image:
    bounds = rgba.getbbox()
    if not bounds or min(rgba.crop(bounds).size) < MIN_SIZE:
        raise ValueError(f"no usable figure in {path}. Use a transparent PNG or a uniform background")
    return rgba.crop(bounds)


def landmarks(image: Image.Image) -> tuple[int, int, int]:
    """Find the narrow neck above the shoulders and the centre between the feet."""
    w, h = image.size
    mask = np.asarray(image.getchannel("A")) > OPAQUE // 2
    feet = np.where(mask[round(h * 0.94) :])[1]
    centre = round(float((np.min(feet) + np.max(feet)) / 2)) if feet.size else w // 2
    # A loose braid outside the shoulders should not count towards the neck width.
    start, stop = round(h * 0.46), round(h * 0.75)
    widths = mask[:, max(0, centre - w // 5) : centre + w // 5].sum(axis=1)
    smooth = np.convolve(widths, np.ones(max(1, h // 90)), mode="same")
    neck = start + int(smooth[start:stop].argmin(axis=0))
    # Find the sudden drop in silhouette width where the coat ends.
    lo, hi = round(h * 0.83), round(h * 0.92)
    hem = lo + int(np.diff(smooth[lo:hi]).argmin(axis=0))
    return centre, neck, hem


def automatic(image: Image.Image) -> Layout:
    w = image.width
    x, neck, hem = landmarks(image)
    shoulder = x, neck
    chin = x, neck + round((hem - neck) * 0.16)
    layout = {"head": [(0, 0), (w, 0), (w, neck), (x + w // 9, neck), chin, (x - w // 9, neck), (0, neck)]}
    layout["torso"] = [(x - w // 9, neck), chin, (x + w // 9, neck), (x + w // 7, hem), (x - w // 7, hem)]
    for side, sign in (("left", -1), ("right", 1)):
        layout.update(limbs(side, sign, image.size, shoulder, hem))
    return layout


def limbs(side: str, sign: int, size: Point, shoulder: Point, hem: int) -> Layout:
    w, h = size
    x, neck = shoulder
    wrist = round(neck + (hem - neck) * 0.64)
    ankle = round(hem + (h - hem) * 0.28)
    outside = x + sign * round(w * 0.275)
    inner = x + sign * (w // 7)
    start = x + sign * (w // 9)
    cuff = round(start + (inner - start) * (wrist - neck) / (hem - neck))
    edge = x + sign * round(w * 0.21)
    return {
        f"arm_{side}": [(start, neck), (outside, neck), (outside, wrist), (cuff, wrist)],
        f"hand_{side}": [(cuff, wrist), (outside, wrist), (outside, ankle), (inner, ankle), (inner, hem)],
        f"leg_{side}": [(x, hem), (inner, hem), (inner, ankle), (x, ankle)],
        f"foot_{side}": [(x, ankle), (edge, ankle), (edge, h), (x, h)],
    }


def point(pair: object, size: Point) -> Point:
    if not isinstance(pair, list) or len(pair) != DIMENSIONS:
        raise ValueError("each polygon point must be [x, y]")
    check_coordinate(pair[0], size[0])
    check_coordinate(pair[1], size[1])
    return pair[0], pair[1]


def check_coordinate(value: object, maximum: int) -> None:
    if type(value) is not int or not 0 <= value <= maximum:
        raise ValueError(f"expected an integer coordinate between 0 and {maximum}")


def polygon(points: object, size: Point) -> list[Point]:
    if not isinstance(points, list) or len(points) < MIN_POINTS:
        raise ValueError("each polygon needs at least three points")
    return vertices(points, size)


def vertices(points: list[object], size: Point) -> list[Point]:
    return [point(pair, size) for pair in points]


def layout_for(path: Path, size: Point) -> Layout:
    data = layout_data(path)
    return {safe_name(key): polygon(points, size) for key, points in data.items()}


def layout_data(path: Path) -> dict[str, object]:
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict) or not data:
        raise ValueError("layout must be an object mapping part names to polygons")
    return data


def safe_name(name: str) -> str:
    if not re.fullmatch("[a-z][a-z0-9_]*", name) or name in {"figure", "preview", "remainder"}:
        raise ValueError(f"invalid part name {name!r}")
    return check_reserved(name)


def check_reserved(name: str) -> str:
    if re.fullmatch(r"con|prn|aux|nul|com[1-9]|lpt[1-9]", name):
        raise ValueError(f"reserved part name {name!r}")
    return name


def piece(image: Image.Image, points: list[Point]) -> Image.Image:
    mask = Image.new("L", image.size)
    ImageDraw.Draw(mask).polygon(points, fill=255)
    part = image.copy()
    part.putalpha(ImageChops.multiply(mask, image.getchannel("A")))
    return part


def visible_box(part: Image.Image, name: str) -> tuple[int, int, int, int]:
    box = part.getbbox()
    if not box:
        raise ValueError(f"{name} contains no visible pixels. Adjust the layout for this pose")
    return box


def render(folder: Path, image: Image.Image, layout: Layout) -> None:
    image.save(folder / "figure.png")
    remaining = image.getchannel("A")
    preview = Image.new("RGB", image.size, "#847b72")
    preview.paste(image, mask=image.getchannel("A"))
    draw = ImageDraw.Draw(preview)
    boxes = {}
    for name, points in layout.items():
        part = piece(image, points)
        remaining = ImageChops.subtract(remaining, part.getchannel("A"))
        box = visible_box(part, name)
        boxes[name] = box
        part.crop(box).save(folder / f"{name}.png")
        draw.line([*points, points[0]], fill="#02ffff", width=max(1, image.height // 450))
    leftover = remaining.getbbox()
    if leftover:
        boxes["remainder"] = leftover
        extra = image.crop(leftover)
        extra.putalpha(remaining.crop(leftover))
        extra.save(folder / "remainder.png")
    preview.save(folder / "preview.png")
    write_json(folder, layout, boxes)


def write_json(folder: Path, layout: Layout, boxes: dict[str, tuple[int, int, int, int]]) -> None:
    for stem, data in (("layout", layout), ("boxes", boxes)):
        (folder / f"{stem}.json").write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def destination(root: Path) -> Path:
    folder = root / "concept-slices"
    for n in count(2):
        if not folder.exists():
            return folder
        folder = root / f"concept-slices-{n}"
    raise RuntimeError("no free slice folder")


def export(root: Path, painting: Path | None, layout: Path | None) -> Path:
    image = figure(painting or discover(root))
    regions = layout_for(layout, image.size) if layout else automatic(image)
    out = destination(root)
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        folder = Path(tmp) / "slices"
        folder.mkdir()
        render(folder, image, regions)
        folder.rename(out)
    return out
