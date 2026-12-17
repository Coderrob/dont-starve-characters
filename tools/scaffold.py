"""Start a new character from common/templates/character.

The new character has working code, the template rig as its art, and a simple
placeholder figure for its portraits, so it builds, installs and plays right away.
Its art and powers are then changed with the guides in docs/.
"""

import hashlib
import re
import shutil
import tempfile
from collections.abc import Mapping
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

import ui
from character import check_id as check_character_id
from character import write_settings as save_settings
from edit import GENDERS, name_lines
from sprites import SpriteSet
from templates import fill, fill_file
from textfiles import read, write

TOOLS = Path(__file__).resolve().parent
TEMPLATE = TOOLS.parent / "common" / "templates" / "character"
RIG = TOOLS / "templates"

NAME = re.compile(r"[A-Za-z][A-Za-z0-9 '\-]{0,29}")
FONTS = ("impact.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf")
FIGURE = "tools/concept/{id}_figure.png"
FIGURE_SIZE = (400, 700)
NAMEPLATE_SIZE = (876, 434)
MAX_AUTHOR = 60
INK = (40, 30, 30, 255)
SKIN = (241, 218, 188, 255)

Colour = tuple[int, int, int, int]


# --------------------------------------------------------------------------- checks


def check_id(repo: Path, character: str) -> None:
    check_character_id(character)
    if (repo / character).exists():
        raise ValueError(f"{repo / character} already exists")


def check_name(name: str) -> None:
    if not NAME.fullmatch(name):
        raise ValueError(f"{name!r}: use up to 30 letters, digits, spaces, ' and -")


def check_author(author: str) -> None:
    if len(author) > MAX_AUTHOR or not author.isprintable():
        raise ValueError(f"author: use up to {MAX_AUTHOR} printable characters")


def check_gender(gender: str) -> None:
    if gender not in GENDERS:
        raise ValueError(f"gender must be one of {', '.join(GENDERS)}")


# --------------------------------------------------------------------------- names and fonts


def short_name(full_name: str) -> str:
    """Return the in-game name: the last word of the full name ("Brave Bea" -> "Bea")."""
    return full_name.rsplit(maxsplit=1)[-1]


def loads(font: str) -> bool:
    try:
        ImageFont.truetype(font, 16)
    except OSError:
        return False
    return True


def find_font() -> str | None:
    """Return a bold font this computer has, for the nameplates, or None."""
    return next((font for font in FONTS if loads(font)), None)


# --------------------------------------------------------------------------- files


def template_files() -> list[Path]:
    return sorted(path for path in TEMPLATE.rglob("*") if path.is_file())


def render_template(root: Path, fills: Mapping[str, str]) -> None:
    """Copy the character template into ROOT, filling in its placeholders."""
    for source in template_files():
        target = root / fill(source.relative_to(TEMPLATE).as_posix(), fills)
        write(target, fill_file(target, read(source), fills))


def copy_art(root: Path) -> None:
    """Copy the template rigs as the character's art (only the sprites their Spriter files use)."""
    SpriteSet(RIG / "esctemplate_parts" / "esctemplate.scml").save(root / "exported" / root.name)
    SpriteSet(RIG / "ghost_parts" / "ghost_template.scml").save(
        root / "exported" / f"ghost_{root.name}_build"
    )


def colour_for(character: str) -> Colour:
    """Return a colour picked from the character's name, so each new character looks different."""
    red, green, blue = (60 + byte % 160 for byte in hashlib.sha256(character.encode()).digest()[:3])
    return (red, green, blue, 255)


def draw_figure(path: Path, character: str) -> None:
    """Draw a simple standing figure to make the portraits from until the real art is ready."""
    image = Image.new("RGBA", FIGURE_SIZE)
    draw = ImageDraw.Draw(image)
    colour = colour_for(character)
    draw.rounded_rectangle((120, 230, 280, 520), 40, fill=colour)
    draw.rectangle((140, 500, 185, 680), fill=colour)
    draw.rectangle((215, 500, 260, 680), fill=colour)
    draw.ellipse((110, 30, 290, 220), fill=SKIN, outline=colour, width=10)
    draw.ellipse((160, 105, 180, 125), fill=INK)
    draw.ellipse((220, 105, 240, 125), fill=INK)
    draw.arc((165, 130, 235, 180), 20, 160, fill=INK, width=6)
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path)


def plain_nameplates(root: Path) -> None:
    """Make blank paper nameplates, when no font is available to write the name on them."""
    for path in ui.assets(root, root.name):
        if path.name.startswith("names_"):
            path.parent.mkdir(parents=True, exist_ok=True)
            ui.paper(NAMEPLATE_SIZE, ui.GREY_PAPER, 1).save(path)


def ui_settings(character: str, full_name: str, font: str | None) -> dict[str, object]:
    settings: dict[str, object] = {
        "figure": FIGURE.format(id=character),
        "head_box": "auto",
        "ghost": "@shared/templates/avatar_ghost.png",
        "portrait_frame": "@shared/templates/bigportrait_frame.png",
        "modicon_frame": "@shared/templates/modicon_frame.png",
        "name_lines": name_lines(full_name),
    }
    return {**settings, "font": font} if font else settings


def write_settings(root: Path, ui_config: Mapping[str, object]) -> None:
    save_settings(root, {"id": root.name, "ui": dict(ui_config)})


# --------------------------------------------------------------------------- new character


def fills_for(character: str, full_name: str, gender: str, author: str) -> dict[str, str]:
    """Return what the template's placeholders stand for."""
    return {
        "id": character,
        "ID": character.upper(),
        "full_name": full_name,
        "name": short_name(full_name),
        "gender": gender,
        "author": author,
    }


def make(root: Path, repo: Path, fills: Mapping[str, str]) -> None:
    """Make the character's files in ROOT."""
    render_template(root, fills)
    shutil.copyfile(repo / "install.sh", root / "install.sh")
    copy_art(root)
    draw_figure(root / FIGURE.format(id=root.name), root.name)
    font = find_font()
    if font is None:
        plain_nameplates(root)
    write_settings(root, ui_settings(root.name, fills["full_name"], font))


def create(repo: Path, character: str, full_name: str, *, gender: str = "NEUTRAL", author: str = "") -> Path:
    """Make REPO/CHARACTER and return its folder. Build it next (tools/build.py).

    The files are made in a scratch folder first and moved into place at the end, so a
    problem part-way leaves nothing behind.
    """
    check_id(repo, character)
    check_name(full_name)
    check_gender(gender)
    check_author(author)
    with tempfile.TemporaryDirectory(dir=repo, prefix=".dst-new-") as scratch:
        made = Path(scratch) / character
        make(made, repo, fills_for(character, full_name, gender, author))
        return made.rename(repo / character)
