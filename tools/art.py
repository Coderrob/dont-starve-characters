"""Point a character's menu art at new pictures: `dst art`.

    dst art brave_bea --painting ~/Pictures/bea.png [--cutout] [--ghost ghost.png] [--head-box auto]

The pictures are copied into the character's tools/concept/ folder (which the installer
leaves out), and character.json's "cutout" and "ui" settings are pointed at them. Other
settings are kept. Then `dst build` makes the portraits, icons and nameplates.

--cutout is for a painting with a background: the build cuts the figure out first.
--head-box picks the face for the small icons: "auto" finds the top of the figure, or
give the box as LEFT,TOP,RIGHT,BOTTOM pixels.
"""

import re
import shutil
from dataclasses import dataclass
from pathlib import Path

import character

CONCEPT = "tools/concept"
BOX = re.compile(r"\d+,\d+,\d+,\d+")


@dataclass(frozen=True)
class Pictures:
    painting: Path | None = None
    ghost: Path | None = None
    cutout: bool = False
    head_box: str | None = None


def head_box(value: str) -> str | list[int]:
    """Return the head_box setting for VALUE: "auto", or four whole numbers."""
    return value if value == "auto" else box_numbers(value)


def box_numbers(value: str) -> list[int]:
    if not BOX.fullmatch(value.replace(" ", "")):
        raise ValueError(
            f"--head-box: use auto, or LEFT,TOP,RIGHT,BOTTOM like 100,20,300,230 (got {value!r})"
        )
    return [int(number) for number in value.split(",")]


def copy_in(root: Path, picture: Path, name: str) -> str:
    """Copy PICTURE into the character as NAME (keeping its extension). Returns its path in the mod."""
    if not picture.is_file():
        raise ValueError(f"no picture at {picture}")
    relative = f"{CONCEPT}/{name}{picture.suffix.lower()}"
    (root / relative).parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(picture, root / relative)
    return relative


def with_painting(root: Path, settings: character.Settings, pictures: Pictures) -> character.Settings:
    if pictures.painting is None:
        return settings
    painting = copy_in(root, pictures.painting, f"{root.name}_painting")
    if not pictures.cutout:
        return {**without(settings, "cutout"), "ui": {**settings.get("ui", {}), "figure": painting}}
    output = f"{CONCEPT}/{root.name}_cutout.png"
    return {
        **settings,
        "cutout": {"source": painting, "output": output},
        "ui": {**settings.get("ui", {}), "figure": output},
    }


def without(settings: character.Settings, name: str) -> character.Settings:
    return {key: value for key, value in settings.items() if key != name}


def with_ghost(root: Path, settings: character.Settings, pictures: Pictures) -> character.Settings:
    if pictures.ghost is None:
        return settings
    ghost = copy_in(root, pictures.ghost, f"{root.name}_ghost")
    return {**settings, "ui": {**settings.get("ui", {}), "ghost": ghost}}


def with_head_box(settings: character.Settings, pictures: Pictures) -> character.Settings:
    if pictures.head_box is None:
        return settings
    return {**settings, "ui": {**settings.get("ui", {}), "head_box": head_box(pictures.head_box)}}


def set_pictures(root: Path, pictures: Pictures) -> list[str]:
    """Copy the pictures in and point character.json at them. Returns the settings changed."""
    check_pictures(pictures)
    before = character.read_settings(root)
    if pictures.head_box is not None:
        head_box(pictures.head_box)  # check it before copying anything
    after = with_head_box(with_ghost(root, with_painting(root, before, pictures), pictures), pictures)
    character.write_settings(root, after)
    character.config(root)
    return changed_settings(before, after)


def check_pictures(pictures: Pictures) -> None:
    """Refuse options that would do nothing."""
    if pictures == Pictures(cutout=pictures.cutout):
        raise ValueError("give --painting, --ghost or --head-box")
    if cutout_alone(pictures):
        raise ValueError("--cutout goes with --painting: it cuts the painting's background away")


def cutout_alone(pictures: Pictures) -> bool:
    return pictures.cutout and pictures.painting is None


def changed_settings(before: character.Settings, after: character.Settings) -> list[str]:
    ui_before, ui_after = before.get("ui", {}), after.get("ui", {})
    changed = [f"ui.{name}" for name in sorted(ui_after) if ui_before.get(name) != ui_after[name]]
    return changed + ["cutout"] * (before.get("cutout") != after.get("cutout"))
