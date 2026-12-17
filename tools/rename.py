"""Rename a character: `dst rename OLD NEW`.

The id is in the folder name, many file names, and the character's Lua and JSON
(`brave_bea` and `BRAVE_BEA`). Renaming changes every whole-word use of it: `bea`
becomes `zed` in `bea_none.lua` and `BEA_HEALTH`, but `beard` stays `beard`. Pictures
and other binary files are only moved; `dst build` remakes the ones whose names are
inside them. Worlds saved with the old character don't carry over: the game knows a
character by its id.

The new folder is made in a scratch folder first and moved into place at the end, and
the old one is deleted only after that, so a problem part-way changes nothing.
"""

import re
import shutil
import tempfile
from collections.abc import Mapping
from pathlib import Path

import addons
import character
from textfiles import read, write

TEXT_SUFFIXES = {".lua", ".json", ".md", ".scml", ".xml", ".txt", ".py"}
KEEP_AS_IS = {"install.sh"}  # the same file in every character


def id_pattern(old: str) -> re.Pattern[str]:
    """Match OLD as a whole word: not inside a longer name of letters and digits."""
    return re.compile(rf"(?<![a-z0-9]){re.escape(old)}(?![a-z0-9])")


def upper_pattern(old: str) -> re.Pattern[str]:
    return re.compile(rf"(?<![A-Z0-9]){re.escape(old.upper())}(?![A-Z0-9])")


def renamed_text(text: str, old: str, new: str) -> str:
    return upper_pattern(old).sub(new.upper(), id_pattern(old).sub(new, text))


def renamed_path(relative: str, old: str, new: str) -> str:
    return id_pattern(old).sub(new, relative)


def is_text(path: Path) -> bool:
    return path.suffix.lower() in TEXT_SUFFIXES and path.name not in KEEP_AS_IS


def copy_file(source: Path, target: Path, old: str, new: str) -> None:
    if is_text(source):
        write(target, renamed_text(read(source), old, new))
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)


def files(root: Path) -> list[Path]:
    return sorted(path for path in root.rglob("*") if is_kept_file(path))


def is_kept_file(path: Path) -> bool:
    return path.is_file() and "__pycache__" not in path.parts


def copy_renamed(source: Path, target: Path, old: str, new: str) -> dict[str, str]:
    """Copy SOURCE to TARGET renaming OLD to NEW. Returns new relative path -> old one."""
    moved: dict[str, str] = {}
    for path in files(source):
        relative = path.relative_to(source).as_posix()
        moved[renamed_path(relative, old, new)] = relative
        copy_file(path, target / renamed_path(relative, old, new), old, new)
    return moved


def refreshed(
    entry: Mapping[str, str], source: Path, target: Path, moved: Mapping[str, str]
) -> dict[str, str]:
    """Return an add-on's file fingerprints for the renamed files it still owns."""
    return {path: new_fingerprint(path, saved, source, target, moved) for path, saved in entry.items()}


def new_fingerprint(path: str, saved: str, source: Path, target: Path, moved: Mapping[str, str]) -> str:
    """Return the renamed file's fingerprint if the add-on owned the old one, else SAVED."""
    old = source / moved.get(path, path)
    owned = old.is_file() and addons.fingerprint(read(old)) == saved
    return addons.fingerprint(read(target / path)) if owned else saved


def refresh_records(source: Path, target: Path, moved: Mapping[str, str]) -> None:
    """Keep add-ons owning the files they wrote, now that renaming changed their text."""
    settings = character.read_settings(target)
    entries = {
        name: {**entry, "files": refreshed(entry.get("files", {}), source, target, moved)}
        for name, entry in addons.records(settings).items()
    }
    if entries:
        character.write_settings(target, {**settings, "addons": entries})


def check(repo: Path, old: str, new: str) -> Path:
    """Return OLD's folder, after checking NEW is a free, allowed id."""
    source = repo / old
    if not (source / "character.json").is_file():
        raise ValueError(f"no character {old!r} in {repo}")
    character.check_id(new)
    if (repo / new).exists():
        raise ValueError(f"{repo / new} already exists")
    return source


def rename(repo: Path, old: str, new: str) -> Path:
    """Rename character OLD to NEW in REPO, and return the new folder. Build it next."""
    source = check(repo, old, new)
    with tempfile.TemporaryDirectory(dir=repo, prefix=".dst-new-") as scratch:
        made = Path(scratch) / new
        moved = copy_renamed(source, made, old, new)
        refresh_records(source, made, moved)
        target = made.rename(repo / new)
    shutil.rmtree(source)
    return target
