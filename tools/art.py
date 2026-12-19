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
import sheets

CONCEPT = "tools/concept"
BOX = re.compile(r"\d+,\d+,\d+,\d+")


@dataclass(frozen=True)
class Pictures:
    """The pictures `art` can set: painting, ghost, whether to cut out the painting, and head box."""

    painting: Path | None = None
    ghost: Path | None = None
    cutout: bool = False
    head_box: str | None = None


def head_box(value: str) -> str | list[int]:
    """Return the head_box setting for VALUE: "auto", or four whole numbers."""
    return value if value == "auto" else box_numbers(value)


def box_numbers(value: str) -> list[int]:
    """Return the four numbers of a LEFT,TOP,RIGHT,BOTTOM head box, or raise ValueError."""
    if not BOX.fullmatch(value.replace(" ", "")):
        raise ValueError(
            f"--head-box: use auto, or LEFT,TOP,RIGHT,BOTTOM like 100,20,300,230 (got {value!r})"
        )
    return ordered_box([int(number) for number in value.split(",")], value)


def ordered_box(box: list[int], value: str) -> list[int]:
    """Return the box if LEFT is less than RIGHT and TOP is less than BOTTOM, else raise ValueError."""
    left, top, right, bottom = box
    if left >= right or top >= bottom:
        raise ValueError(
            f"--head-box: LEFT must be less than RIGHT, and TOP less than BOTTOM (got {value!r})"
        )
    return box


def copy_in(root: Path, picture: Path, name: str) -> str:
    """Copy PICTURE into the character as NAME (keeping its extension). Returns its path in the mod."""
    if not picture.is_file():
        raise ValueError(f"no picture at {picture}")
    relative = target(picture, name)
    (root / relative).parent.mkdir(parents=True, exist_ok=True)
    if picture.resolve() != (root / relative).resolve():
        shutil.copyfile(picture, root / relative)
    return relative


def target(picture: Path, name: str) -> str:
    """Return where a picture lives in the mod: the concept folder, NAME and its lower-case extension."""
    return f"{CONCEPT}/{name}{picture.suffix.lower()}"


def targets(root: Path, pictures: Pictures) -> list[Path]:
    """Return the files `art` may write: character.json and the copied pictures."""
    named = ((pictures.painting, "painting"), (pictures.ghost, "ghost"))
    copies = [root / target(picture, f"{root.name}_{kind}") for picture, kind in named if picture is not None]
    return [root / "character.json", *copies]


Snapshot = dict[Path, bytes | None]


def snapshot(paths: list[Path]) -> Snapshot:
    """Return the bytes of each path (None if it does not exist) so they can be put back later."""
    return {path: path.read_bytes() if path.is_file() else None for path in paths}


def restore(saved: Snapshot) -> None:
    """Put back the files in SAVED as they were (deleting ones that didn't exist)."""
    for path, data in saved.items():
        put_back(path, data)


def put_back(path: Path, data: bytes | None) -> None:
    """Write DATA back to PATH, or delete PATH if it did not exist before (DATA is None)."""
    if data is not None:
        path.write_bytes(data)
    elif path.is_file():
        path.unlink()


def with_painting(root: Path, settings: character.Settings, pictures: Pictures) -> character.Settings:
    """Return the settings pointing at the painting: copied in, and cut out first if asked."""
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
    """Return a copy of the settings with the one named entry left out."""
    return {key: value for key, value in settings.items() if key != name}


def with_ghost(root: Path, settings: character.Settings, pictures: Pictures) -> character.Settings:
    """Return the settings with the ghost picture copied in and set as the ghost figure."""
    if pictures.ghost is None:
        return settings
    ghost = copy_in(root, pictures.ghost, f"{root.name}_ghost")
    return {**settings, "ui": {**settings.get("ui", {}), "ghost": ghost}}


def with_head_box(settings: character.Settings, pictures: Pictures) -> character.Settings:
    """Return the settings with the head box set, if one was given."""
    if pictures.head_box is None:
        return settings
    return {**settings, "ui": {**settings.get("ui", {}), "head_box": head_box(pictures.head_box)}}


def check_sheet_portrait(root: Path, role: str, source: Path | None) -> None:
    """Refuse to silently replace a painting that a sheet would hide."""
    portrait = root / sheets.FOLDER / f"portrait-{role}.png"
    if source is not None and portrait.is_file():
        raise ValueError(
            f"Edit {portrait} directly or move it outside the sheets folder before using dst art"
        )


def set_pictures(root: Path, pictures: Pictures) -> list[str]:
    """Copy the pictures in and point character.json at them. Returns the settings changed.

    If the result isn't a working configuration, every file is put back as it was.
    """
    if pictures.head_box is not None:
        head_box(pictures.head_box)  # before anything is copied
    check_pictures(pictures)
    check_sheet_portrait(root, "figure", pictures.painting)
    check_sheet_portrait(root, "ghost", pictures.ghost)
    saved = snapshot(targets(root, pictures))
    try:
        return pointed_at(root, pictures)
    except (ValueError, OSError):
        restore(saved)
        raise


def pointed_at(root: Path, pictures: Pictures) -> list[str]:
    """Copy the pictures in, save the new settings and check them. Returns the settings that changed."""
    before = character.read_settings(root)
    after = with_head_box(with_ghost(root, with_painting(root, before, pictures), pictures), pictures)
    character.write_settings(root, after)
    character.config(root)
    return changed_settings(before, after)


def check_pictures(pictures: Pictures) -> None:
    """Refuse options that would do nothing."""
    if cutout_alone(pictures):
        raise ValueError("--cutout goes with --painting: it cuts the painting's background away")
    if pictures == Pictures():
        raise ValueError("give --painting, --ghost or --head-box")


def cutout_alone(pictures: Pictures) -> bool:
    """Return True if a cutout was asked for but no painting was given to cut out."""
    return pictures.cutout and pictures.painting is None


def changed_settings(before: character.Settings, after: character.Settings) -> list[str]:
    """Return the names of the settings (`ui.NAME`, `cutout`) that differ between BEFORE and AFTER."""
    ui_before, ui_after = before.get("ui", {}), after.get("ui", {})
    changed = [f"ui.{name}" for name in sorted(ui_after) if ui_before.get(name) != ui_after[name]]
    return changed + ["cutout"] * (before.get("cutout") != after.get("cutout"))
