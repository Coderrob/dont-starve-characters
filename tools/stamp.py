"""The build stamp: a fingerprint of everything a character's art is made from.

`build` writes it to <character>/tools/build-stamp.json (the installer leaves tools/ out).
`verify` compares it with the files as they are now, so a change to the art settings, a
painting, a sprite or the art generator is caught before a stale mod is installed.
"""

import hashlib
import json
from collections.abc import Iterable, Iterator
from pathlib import Path

import character
from textfiles import read, write

STAMP = "tools/build-stamp.json"
TEXT_SUFFIXES = {".json", ".py", ".scml", ".xml", ".txt", ".lua"}
# Settings that don't change the art: shared Lua and add-ons are checked separately.
NOT_ART = {"lua", "addons"}
ART_FOLDERS = ("exported", "tools")


def art_settings(settings: character.Settings) -> str:
    """Return the art-related character.json settings as stable JSON text.

    Shared Lua and add-ons are left out.
    """
    return json.dumps({key: value for key, value in settings.items() if key not in NOT_ART}, sort_keys=True)


def named_files(root: Path, settings: character.Settings) -> Iterator[Path]:
    """Yield the files character.json names (paintings, frames), wherever they are."""
    for section in ("cutout", "ui"):
        yield from existing(root, settings.get(section, {}).values())


def shared_files(root: Path, settings: character.Settings) -> Iterator[Path]:
    """Yield the shared templates and banks the art is made from (`@shared/...`, file or folder)."""
    banks = {**character.BANKS, **settings.get("banks", {})}
    for name in [*settings.get("art", {}).values(), *banks.values()]:
        yield from shared_file_or_folder(root, name)


def shared_file_or_folder(root: Path, name: object) -> list[Path]:
    """Return the files of the shared template NAME, or none if NAME isn't a shared one.

    A shared name may be a single file or a whole folder.
    """
    if not is_shared(name):
        return []
    path = character.source(root, name)
    return files_in(path) if path.is_dir() else as_file(root, name)


def is_shared(name: object) -> bool:
    """Return whether NAME is a string naming something under @shared/."""
    return isinstance(name, str) and name.startswith(character.SHARED)


def existing(root: Path, names: Iterable[object]) -> Iterator[Path]:
    """Yield the files that NAMES refer to and that exist."""
    for name in names:
        yield from as_file(root, name)


def as_file(root: Path, name: object) -> list[Path]:
    """Return [the file NAME refers to], or [] when it isn't the name of a file."""
    try:
        path = character.source(root, name)
    except ValueError:
        return []
    return [path] if path.is_file() else []


def files_in(folder: Path) -> list[Path]:
    """Return every file under FOLDER."""
    return [path for path in folder.rglob("*") if path.is_file()]


def folder_files(root: Path) -> Iterator[Path]:
    """Yield the files in the character's art folders (exported and tools)."""
    for folder in ART_FOLDERS:
        yield from files_in(root / folder)


def inputs(root: Path, settings: character.Settings) -> list[Path]:
    """Return every file the art is made from (except the stamp itself), sorted."""
    stamp = root / STAMP
    found = {*named_files(root, settings), *shared_files(root, settings), *folder_files(root)} - {stamp}
    return sorted(path for path in found if "__pycache__" not in path.parts)


def fingerprint(root: Path, settings: character.Settings) -> str:
    """Return a short fingerprint of the art settings and the contents of every art input file."""
    digest = hashlib.sha256(art_settings(settings).encode())
    for path in inputs(root, settings):
        digest.update(label(root, path).encode() + b"\0" + contents(path))
    return digest.hexdigest()[:16]


def contents(path: Path) -> bytes:
    """Return PATH's bytes, with Windows line endings made Unix ones for text files.

    Git may check text files out either way, and that mustn't make the art look stale.
    """
    data = path.read_bytes()
    return data.replace(b"\r\n", b"\n") if path.suffix.lower() in TEXT_SUFFIXES else data


def label(root: Path, path: Path) -> str:
    """Name PATH by where it is: in the character, else in the repository (shared templates)."""
    base = root if path.is_relative_to(root) else character.REPO
    return path.relative_to(base).as_posix() if path.is_relative_to(base) else path.name


def write_stamp(root: Path, settings: character.Settings) -> None:
    """Write the current fingerprint to the character's build stamp file."""
    write(root / STAMP, json.dumps({"art": fingerprint(root, settings)}, indent=2) + "\n")


def problems(root: Path, settings: character.Settings) -> list[str]:
    """Return a problem if the art's sources changed since the last build (or it never ran)."""
    path = root / STAMP
    saved = json.loads(read(path)).get("art") if path.is_file() else None
    if saved == fingerprint(root, settings):
        return []
    return [f"the art's settings or sources changed since the last build: run `dst build {root.name}`"]
