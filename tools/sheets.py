"""Editable PNG pages for Spriter rigs. Only the rig supplies output paths and pivots."""

import json
import math
import shutil
import tempfile
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw

import character
import scaffold
from build_anim import load_parts

FOLDER = "tools/sheets"
PAGES = {
    "heads": ("headbase", "headbase_hat", "SWAP_ICON"),
    "hair": ("hair", "hair_hat", "hairfront", "hairpigtails"),
    "expressions": ("face", "face_sail", "cheeks"),
    "body": ("torso", "torso_pelvis", "skirt", "tail"),
    "limbs": ("arm_upper", "arm_upper_skin", "arm_lower", "hand", "leg", "foot"),
    "ghost": ("ghost_body", "ghost_eyes", "ghost_hairpigtails", "ghost_tail"),
    "effects": ("ghost_FX",),
}
# Cell width, height and columns. Fixed across characters so artists can reuse pages.
GRID = {
    "heads": (448, 448, 4),
    "hair": (448, 448, 4),
    "expressions": (256, 256, 6),
    "body": (320, 192, 6),
    "limbs": (224, 256, 8),
    "ghost": (544, 544, 5),
    "effects": (640, 896, 7),
}
ITEM_GRID = (576, 576, 3)
MARGIN = 8
BOX_SIZE = 4
Box = tuple[int, int, int, int]


@dataclass
class Frame:
    """One destination on the character's existing rig."""

    path: Path
    image: Image.Image
    symbol: str
    number: int

    @property
    def label(self) -> str:
        """Identify a drawing independently of document order."""
        return f"{self.symbol} {self.number}"


def group(symbol: str) -> str:
    """Find the common page for a player or ghost symbol."""
    for name, symbols in PAGES.items():
        if symbol in symbols:
            return name
    raise ValueError(f"No sheet layout for symbol {symbol!r}")


def frames(folder: Path) -> Iterator[Frame]:
    """Read validated file names and dimensions directly from Spriter."""
    for part in load_parts(folder, folder / f"{folder.name}.scml"):
        yield Frame(folder / part["path"], part["img"], part["symbol"], part["num"])


def add_frames(result: dict[str, list[Frame]], folder: Path) -> None:
    """Distribute a rig across the drawing pages."""
    for frame in frames(folder):
        result.setdefault(group(frame.symbol), []).append(frame)


def pages(root: Path, settings: character.Settings) -> dict[str, list[Frame]]:
    """Collect the player, ghost and each custom item's rig and inventory icon."""
    result: dict[str, list[Frame]] = {}
    rigs = character.builds(root, settings)
    for _ in character.BANKS:
        add_frames(result, next(rigs)[0])
    for folder, _, _ in rigs:
        name = "item-" + folder.name.removeprefix(root.name + "_")
        icon = root / "images/inventoryimages" / f"{folder.name}.png"
        with Image.open(icon) as source:
            result[name] = [Frame(icon, source.convert("RGBA"), "inventory", 0), *frames(folder)]
    return result


@dataclass
class Page:
    """A stable grid shared by the artist's transparent page and its separate guide."""

    name: str
    drawings: list[Frame]

    def __post_init__(self) -> None:
        """Order common symbols and numeric frames consistently across rigs."""
        self.width, self.height, self.columns = GRID.get(self.name, ITEM_GRID)
        order = {symbol: i for i, symbol in enumerate(PAGES.get(self.name, ("inventory",)))}
        self.drawings.sort(key=lambda f: (order.get(f.symbol, len(order)), f.symbol, f.number))

    @property
    def size(self) -> tuple[int, int]:
        """Return the expected canvas dimensions."""
        return self.columns * self.width, math.ceil(len(self.drawings) / self.columns) * self.height

    def cell(self, index: int) -> Box:
        """Return one grid rectangle, counting across then down."""
        x, y = index % self.columns * self.width, index // self.columns * self.height
        return x, y, x + self.width, y + self.height

    def export(self, folder: Path) -> dict[str, Box]:
        """Make an editable sheet plus a labeled guide and remember the rig's ink bounds."""
        sheet = Image.new("RGBA", self.size)
        guide = Image.new("RGB", self.size, "#26232b")
        pen = ImageDraw.Draw(guide)
        boxes = {}
        for i, frame in enumerate(self.drawings):
            cell = self.cell(i)
            box = frame.image.getbbox()
            boxes[frame.label] = box or (0, 0, *frame.image.size)
            ink = frame.image.crop(box)
            self.check_size(ink, frame)
            sheet.paste(
                ink, (cell[0] + (self.width - ink.width) // 2, cell[1] + (self.height - ink.height) // 2)
            )
            pen.rectangle(cell, fill="#dfd6bf", outline="#26232b", width=2)
            pen.text((cell[0] + 8, cell[1] + 5), frame.label, fill="#29242a")
        guide.paste(sheet, mask=sheet.getchannel("A"))
        guide.save(folder / "guides" / f"{self.name}.png")
        sheet.save(folder / f"{self.name}.png")
        return boxes

    def check_size(self, ink: Image.Image, frame: Frame) -> None:
        """Refuse to export anything that would reach the next drawing."""
        if ink.width > self.width - 2 * MARGIN or ink.height > self.height - 2 * MARGIN:
            raise ValueError(f"{frame.label} exceeds the {self.name} sheet cell size")

    def labels(self) -> list[str]:
        """Return the expected cell order."""
        return [frame.label for frame in self.drawings]

    def extract(self, folder: Path, boxes: dict[str, Box]) -> Iterator[tuple[Frame, Image.Image]]:
        """Reject stale layouts and accidental edits in empty cells."""
        path = folder / f"{self.name}.png"
        if list(boxes) != self.labels():
            raise ValueError(f"{path}: sheet frames no longer match this rig")
        sheet = self.read(path)
        for i, frame in enumerate(self.drawings):
            cell = sheet.crop(self.cell(i))
            yield frame, fitted(cell, frame, boxes[frame.label])

    def read(self, path: Path) -> Image.Image:
        """Check the canvas before decoding the PNG."""
        with Image.open(path) as source:
            if source.size != self.size:
                raise ValueError(f"{path}: keep the original canvas size {self.size}")
            sheet: Image.Image = source.convert("RGBA")
        if sheet.getchannel("A").getextrema()[0]:
            raise ValueError(f"{path}: keep transparent pixels between drawings and hide the guide layer")
        self.check_unused(path, sheet)
        return sheet

    def check_unused(self, path: Path, sheet: Image.Image) -> None:
        """Keep trailing grid spaces empty."""
        for i in range(len(self.drawings), self.size[1] // self.height * self.columns):
            if sheet.crop(self.cell(i)).getbbox():
                raise ValueError(f"{path}: unexpected drawing in unused cell {i + 1}")


def blank(frame: Frame, out: Image.Image) -> Image.Image:
    """Allow hidden symbols but never invisible inventory items."""
    if frame.symbol == "inventory":
        raise ValueError(f"{frame.path}: missing inventory icon")
    return out


def fitted(cell: Image.Image, frame: Frame, target: Box) -> Image.Image:
    """Fit all visible islands together inside the original bounds, keeping the rig pivot."""
    left, top, right, bottom = target
    out = Image.new("RGBA", frame.image.size)
    check_target(target, out.size)
    ink = cell.getbbox()
    if not ink:
        return blank(frame, out)
    x, y, r, b = ink
    if min(x, y, cell.width - r, cell.height - b) < MARGIN:
        raise ValueError(f"{frame.label}: keep {MARGIN} transparent pixels around the cell edge")
    scale = min((right - left) / (r - x), (bottom - top) / (b - y))
    size = max(1, round((r - x) * scale)), max(1, round((b - y) * scale))
    image = cell.crop(ink).resize(size, Image.Resampling.LANCZOS)
    out.paste(image, ((left + right - image.width) // 2, (top + bottom - image.height) // 2))
    return out


def check_target(box: Box, size: tuple[int, int]) -> None:
    """Reject out-of-bounds rectangles before resizing."""
    left, top, right, bottom = box
    if not (0 <= left < right <= size[0] and 0 <= top < bottom <= size[1]):
        raise ValueError(f"Sheet layout does not fit the rig's {size} frame")


def template(root: Path, settings: character.Settings, destination: Path) -> None:
    """Publish a complete new drawing pack without replacing an artist's edits."""
    if destination.exists():
        raise ValueError(f"{destination} already exists. Keep editing your existing sheets.")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp) / "sheets"
        (folder / "guides").mkdir(parents=True)
        layout = {
            name: Page(name, drawings).export(folder) for name, drawings in pages(root, settings).items()
        }
        (folder / "layout.json").write_text(json.dumps(layout, indent=2) + "\n", encoding="utf-8")
        portraits(root, settings, folder)
        # Have the files inherit the destination's permissions on Windows.
        shutil.copytree(folder, destination)


def portraits(root: Path, settings: character.Settings, folder: Path) -> None:
    """Supply the two source paintings for the standard UI generator."""
    for role in ("figure", "ghost"):
        if role in settings.get("ui", {}):
            with Image.open(character.source(root, settings["ui"][role])) as source:
                source.save(folder / f"portrait-{role}.png")


def starter(destination: Path) -> None:
    """Make the same pages as a new character without needing a mod or any game code."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve() / "example"
        scaffold.copy_art(root)
        scaffold.draw_figure(root / scaffold.FIGURE.format(id=root.name), root.name)
        template(root, {"ui": scaffold.ui_settings(root.name, "Example", None)}, destination)


def apply_pages(root: Path, settings: character.Settings) -> set[Path]:
    """Write changed frames in the isolated build and report the files to publish."""
    edited = set()
    if (root / FOLDER).is_dir():
        for path, sprite in changes(root, settings):
            sprite.save(path)
            edited.add(path)
    return edited


def changes(root: Path, settings: character.Settings) -> Iterator[tuple[Path, Image.Image]]:
    """Yield only changed sprites. The layout cannot supply any destination paths."""
    folder = character.local(root, FOLDER)
    layout = read_layout(folder / "layout.json")
    rigs = pages(root, settings)
    validate(layout, rigs)
    for name, boxes in layout.items():
        yield from changed_page(Page(name, rigs[name]), folder, boxes)


def read_layout(path: Path) -> dict[str, dict[str, Box]]:
    """Accept only generated page dictionaries with integer rectangles."""
    layout: dict[str, dict[str, Box]] = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(layout, dict) or not all(map(valid_page, layout.values())):
        raise ValueError(f"{path}: invalid sheet layout")
    return layout


def valid_page(boxes: object) -> bool:
    """Check each frame entry before extracting any sprites."""
    return isinstance(boxes, dict) and all(map(valid_box, boxes.values()))


def valid_box(box: object) -> bool:
    """Require four integer coordinates."""
    if not isinstance(box, list) or len(box) != BOX_SIZE:
        return False
    return all(map(is_integer, box))


def is_integer(value: object) -> bool:
    """Check a layout coordinate."""
    return isinstance(value, int)


def validate(layout: dict[str, dict[str, Box]], rigs: dict[str, list[Frame]]) -> None:
    """Require all standard pages, allowing new equipment outside the pack."""
    if set(layout) - rigs.keys() or (rigs.keys() & PAGES.keys()) - layout.keys():
        raise ValueError("Sheet pages do not match this character's rig")


def changed_page(page: Page, folder: Path, boxes: dict[str, Box]) -> Iterator[tuple[Path, Image.Image]]:
    """Compare visible pixels only, ignoring RGB under completely transparent pixels."""
    for frame, image in page.extract(folder, boxes):
        diff = ImageChops.difference(frame.image, image)
        if visible_difference(frame.image, diff):
            yield frame.path, image


def visible_difference(original: Image.Image, diff: Image.Image) -> bool:
    """Check alpha differences and RGB differences anywhere alpha is nonzero."""
    mask = original.getchannel("A").point(lambda a: 255 if a else 0)
    return bool(diff.getbbox() or ImageChops.multiply(diff.convert("RGB"), mask.convert("RGB")).getbbox())
