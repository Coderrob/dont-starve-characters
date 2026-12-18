"""Start a new character from common/templates/character.

The new character has working code, the template rig as its art, and a simple
placeholder figure for its portraits, so it builds, installs and plays right away.
Its art and powers are then changed with the guides in docs/.
"""

import hashlib
import shutil
import tempfile
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

import ui
from character import check_id as check_character_id
from character import write_settings as save_settings
from edit import DEFAULT_VOICE, GENDERS, check_author, check_name, check_voice, name_lines
from sprites import SpriteSet
from templates import fill, fill_file
from textfiles import read, write

TOOLS = Path(__file__).resolve().parent
TEMPLATE = TOOLS.parent / "common" / "templates" / "character"
RIG = TOOLS / "templates"

FONTS = ("impact.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf")
FIGURE = "tools/concept/{id}_figure.png"
FIGURE_SIZE = (400, 700)
NAMEPLATE_SIZE = (876, 434)
INK = (40, 30, 30, 255)
SKIN = (241, 218, 188, 255)

Colour = tuple[int, int, int, int]


# --------------------------------------------------------------------------- checks


def check_id(repo: Path, character: str, *, override: bool = False) -> None:
    """Check CHARACTER can be a new id, and REPO has no such folder (or one with only its concept).

    With OVERRIDE, any folder of that name may be written into.
    """
    check_character_id(character)
    if not (override or is_free(repo / character)):
        raise ValueError(
            f"{character}/ already exists: only a folder holding just {character}-concept.png can be used, "
            "or add --override to write the character into it (replacing files of the same name)"
        )


CONCEPT_SUFFIXES = {".png", ".jpg", ".jpeg"}


def is_free(folder: Path) -> bool:
    """Return whether a new character can go in FOLDER: it doesn't exist, or holds only its concept."""
    return not folder.exists() or is_concept_only(folder)


def is_concept_only(folder: Path) -> bool:
    """Return whether FOLDER holds nothing but its concept painting, like dr_wholly/dr_wholly-concept.png."""
    return folder.is_dir() and all(is_concept(path, folder.name) for path in folder.iterdir())


def is_concept(path: Path, character: str) -> bool:
    """Return whether PATH is CHARACTER's concept painting: <id>-concept.png, .jpg or .jpeg."""
    return path.is_file() and path.stem == f"{character}-concept" and path.suffix.lower() in CONCEPT_SUFFIXES


def check_gender(gender: str) -> None:
    """Check GENDER is one of the game's genders, or raise ValueError."""
    if gender not in GENDERS:
        raise ValueError(f"gender must be one of {', '.join(GENDERS)}")


# --------------------------------------------------------------------------- names and fonts


def short_name(full_name: str) -> str:
    """Return the in-game name: the last word of the full name ("Brave Bea" -> "Bea")."""
    return full_name.rsplit(maxsplit=1)[-1]


def loads(font: str) -> bool:
    """Return whether the font FONT can be loaded on this computer."""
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
    """Return every file of the character template, sorted."""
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


def starter_figure(character: str) -> Image.Image:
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
    return image


def draw_figure(path: Path, character: str) -> None:
    """Draw the starter figure and save it at PATH, making its folder if needed."""
    path.parent.mkdir(parents=True, exist_ok=True)
    starter_figure(character).save(path)


def plain_nameplates(root: Path) -> None:
    """Make blank paper nameplates, when no font is available to write the name on them."""
    for path in ui.assets(root, root.name):
        if path.name.startswith("names_"):
            path.parent.mkdir(parents=True, exist_ok=True)
            ui.paper(NAMEPLATE_SIZE, ui.GREY_PAPER, 1).save(path)


def ui_settings(character: str, full_name: str, font: str | None) -> dict[str, object]:
    """Return the "ui" section of character.json for a new character.

    The nameplate font is left out when there is none.
    """
    settings: dict[str, object] = {
        "figure": FIGURE.format(id=character),
        "head_box": "auto",
        "ghost": "@shared/templates/avatar_ghost.png",
        "portrait_frame": "@shared/templates/bigportrait_frame.png",
        "modicon_frame": "@shared/templates/modicon_frame.png",
        "name_lines": name_lines(full_name),
    }
    # Another computer may not have this font: it then keeps the nameplates already drawn.
    font_settings = {"font": font, "reuse_nameplates_if_font_missing": True}
    return {**settings, **font_settings} if font else settings


def write_settings(root: Path, ui_config: Mapping[str, object]) -> None:
    """Write a new character's first character.json, with its id and UI_CONFIG."""
    save_settings(root, {"id": root.name, "ui": dict(ui_config)})


# --------------------------------------------------------------------------- new character


def fills_for(character: str, full_name: str, gender: str, author: str, voice: str) -> dict[str, str]:
    """Return what the template's placeholders stand for."""
    return {
        "voice": voice,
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


@dataclass(frozen=True)
class Choices:
    """What a new character is made with, besides its id and full name.

    voice=None picks one for the gender (DEFAULT_VOICE). override=True writes into a folder
    that already exists, replacing files of the same name and keeping the others.
    """

    gender: str = "NEUTRAL"
    author: str = ""
    voice: str | None = None
    override: bool = False


def create(repo: Path, character: str, full_name: str, choices: Choices = Choices()) -> Path:
    """Make REPO/CHARACTER and return its folder. Build it next (`dst build`).

    The files are made in a scratch folder first and moved into place at the end, so a
    problem part-way leaves nothing behind.
    """
    check_id(repo, character, override=choices.override)
    check_name(full_name)
    check_gender(choices.gender)
    check_author(choices.author)
    voice = check_voice(choices.voice or DEFAULT_VOICE[choices.gender])
    with tempfile.TemporaryDirectory(dir=repo, prefix=".dst-new-") as scratch:
        made = Path(scratch) / character
        make(made, repo, fills_for(character, full_name, choices.gender, choices.author, voice))
        return placed(made, repo / character, Path(scratch) / "concept-only", override=choices.override)


def placed(made: Path, target: Path, aside: Path, *, override: bool) -> Path:
    """Put the new character MADE at TARGET: written over an existing folder with OVERRIDE, else moved."""
    if override and target.exists():
        shutil.copytree(made, target, dirs_exist_ok=True)
        return target
    return moved_into_place(made, target, aside)


def moved_into_place(made: Path, target: Path, aside: Path) -> Path:
    """Move the new character MADE to TARGET, keeping a concept painting already waiting there.

    A folder holding only the concept is moved ASIDE first (into the scratch folder, which is
    deleted afterwards), its painting copied into the new character; if the move fails, the
    folder goes back as it was.
    """
    if target.exists():
        keep_concept(target, made, aside)
    try:
        return made.rename(target)
    except OSError:
        put_back(aside, target)
        raise


def keep_concept(target: Path, made: Path, aside: Path) -> None:
    """Copy TARGET's concept painting into MADE, then move TARGET out of the way, to ASIDE."""
    for painting in target.iterdir():
        shutil.copy2(painting, made / painting.name)
    target.rename(aside)


def put_back(aside: Path, target: Path) -> None:
    """Move a concept-only folder set ASIDE back to TARGET, if it was moved."""
    if aside.exists():
        aside.rename(target)
