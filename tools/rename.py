"""Rename a character: `dst rename OLD NEW`.

The id is in the folder name, many file names, and the character's Lua and JSON
(`brave_bea` and `BRAVE_BEA`). Renaming changes every whole-word use of it: `bea`
becomes `zed` in `bea_none.lua` and `BEA_HEALTH`, but `beard` stays `beard`. In
character.json only the id and file paths change, not setting names or the nameplate
text. Pictures and other binary files are only moved; `dst build` remakes the ones whose
names are inside them. Worlds saved with the old character don't carry over: the game
knows a character by its id.

An id that is also part of a name the game or the tools use (like `skin`, in the game's
`normal_skin`, or `ghost`, in `ghost_<id>_build`) can't be renamed this way: changing
every whole-word use would break those names too, so `rename` refuses it.

The new folder is made in a scratch folder first and moved into place at the end, and
the old one is deleted only after that, so a problem part-way changes nothing.
"""

import re
import shutil
import tempfile
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

import addons
import anim_rename
import character
from textfiles import read, write

COMMON = Path(__file__).resolve().parent.parent / "common"
PLACEHOLDER = re.compile(r"\{\{\w+\}\}")
SETTINGS = "character.json"
CODE_SUFFIXES = {".lua", ".json"}
LUA_COMMENT = re.compile(r"--[^\n]*")

TEXT_SUFFIXES = {".lua", ".json", ".md", ".scml", ".xml", ".txt", ".py"}
KEEP_AS_IS = {"install.sh"}  # the same file in every character


def id_pattern(old: str) -> re.Pattern[str]:
    """Match OLD as a whole word: not inside a longer name of letters and digits."""
    return re.compile(rf"(?<![a-z0-9]){re.escape(old)}(?![a-z0-9])")


def upper_pattern(old: str) -> re.Pattern[str]:
    """Match the capitalised form of OLD as a whole word, like BEA but not BEARD."""
    return re.compile(rf"(?<![A-Z0-9]){re.escape(old.upper())}(?![A-Z0-9])")


def renamed_text(text: str, old: str, new: str) -> str:
    """Return TEXT with every whole-word use of OLD, in lowercase and in capitals, changed to NEW."""
    return upper_pattern(old).sub(new.upper(), id_pattern(old).sub(new, text))


def renamed_path(relative: str, old: str, new: str) -> str:
    """Return the file path RELATIVE with whole-word uses of OLD changed to NEW."""
    return id_pattern(old).sub(new, relative)


def is_text(path: Path) -> bool:
    """Return whether PATH is a text file whose contents should be renamed.

    Pictures and shared scripts are only copied.
    """
    return path.suffix.lower() in TEXT_SUFFIXES and path.name not in KEEP_AS_IS


def renamed_value(value: object, old: str, new: str) -> object:
    """Return a character.json value with the id renamed in its paths (not in setting names)."""
    rename_one = RENAMERS.get(type(value))
    return value if rename_one is None else rename_one(value, old, new)


def renamed_string(value: str, old: str, new: str) -> str:
    """Rename the id in a path string, leaving `@shared/` paths alone."""
    return value if value.startswith("@shared/") else renamed_path(value, old, new)


def renamed_list(value: list[object], old: str, new: str) -> list[object]:
    """Return VALUE with each item renamed."""
    return [renamed_value(item, old, new) for item in value]


def renamed_settings(settings: dict[str, object], old: str, new: str) -> dict[str, object]:
    """Return SETTINGS with the id renamed: the id, paths, and add-ons' file names (their keys)."""
    return dict(renamed_entry(key, value, old, new) for key, value in settings.items())


def renamed_entry(key: str, value: object, old: str, new: str) -> tuple[str, object]:
    """Rename one setting. Only file names are renamed among keys; nameplate text is kept."""
    new_key = renamed_path(key, old, new) if key.endswith(".lua") else key
    return new_key, value if key == "name_lines" else renamed_value(value, old, new)


RENAMERS: dict[type, Callable[[Any, str, str], object]] = {
    str: renamed_string,
    list: renamed_list,
    dict: renamed_settings,
}


def copy_settings(source: Path, target: Path, old: str, new: str) -> None:
    """Write TARGET's character.json as SOURCE's, with the id renamed."""
    target.mkdir(parents=True, exist_ok=True)
    character.write_settings(target, renamed_settings(character.read_settings(source), old, new))


def copy_file(source: Path, target: Path, old: str, new: str) -> None:
    """Copy one file to TARGET, renaming inside it if it's text and rewriting character.json specially."""
    if source.name == SETTINGS:
        copy_settings(source.parent, target.parent, old, new)
        return
    if is_text(source):
        write(target, renamed_text(read(source), old, new))
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(BINARY.get(source.name, kept)(source.read_bytes(), old, new))


def kept(data: bytes, _old: str, _new: str) -> bytes:
    """Return DATA as it is: pictures and other files without names in them."""
    return data


def renamed_rig(data: bytes, old: str, new: str) -> bytes:
    """Return an item rig's anim.bin with its bank, symbol and layer names renamed."""
    return anim_rename.renamed_anim(data, lambda name: renamed_path(name, old, new))


# Binary files whose names must be renamed inside, by file name.
BINARY = {"anim.bin": renamed_rig}


def files(root: Path) -> list[Path]:
    """Return every file under ROOT worth copying, sorted."""
    return sorted(path for path in root.rglob("*") if is_kept_file(path))


def is_kept_file(path: Path) -> bool:
    """Return whether PATH is a file that isn't Python's cache."""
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


def shared_texts() -> list[str]:
    """Return the code of every template, add-on and shared library, and their paths.

    Placeholders, Lua comments and READMEs are left out: they hold examples, not names.
    """
    return [
        PLACEHOLDER.sub(" ", path.as_posix() + "\n" + LUA_COMMENT.sub("", read(path)))
        for path in code_files()
    ]


def code_files() -> list[Path]:
    """Return the template, add-on and library files whose code could clash with an id."""
    return [path for path in COMMON.rglob("*") if is_code(path)]


def is_code(path: Path) -> bool:
    """Return whether PATH is a Lua or JSON file."""
    return path.suffix in CODE_SUFFIXES and path.is_file()


def clash(old: str) -> str | None:
    """Return a name the game or the tools use that contains OLD (or OLD in capitals) as a whole word."""
    patterns = clash_patterns(old)
    return next((found for text in shared_texts() for found in names_in(text, patterns)), None)


def names_in(text: str, patterns: list[re.Pattern[str]]) -> list[str]:
    """Return every whole name in TEXT that one of PATTERNS matches."""
    return [match.group(0) for pattern in patterns for match in pattern.finditer(text)]


def clash_patterns(old: str) -> list[re.Pattern[str]]:
    """Match whole names holding OLD the ways renaming finds it: lowercase and in capitals."""
    return [
        re.compile(rf"[A-Za-z0-9_]*{pattern.pattern}[A-Za-z0-9_]*")
        for pattern in (id_pattern(old), upper_pattern(old))
    ]


def check_old(repo: Path, old: str) -> Path:
    """Return OLD's folder, after checking it's a character folder in REPO that can be renamed."""
    source = repo / old
    if not is_character(source, old):
        raise ValueError(f"no character {old!r} in {repo} (give its folder name, like brave_bea)")
    refuse_clash(old)
    return source


def is_character(source: Path, old: str) -> bool:
    """Return whether SOURCE is a folder with a character.json and OLD is a valid character id."""
    return character.ID.fullmatch(old) is not None and (source / SETTINGS).is_file()


def refuse_clash(old: str) -> None:
    """Raise ValueError if OLD is part of a name the game or the tools use."""
    used = clash(old)
    if used is not None:
        raise ValueError(
            f"can't rename {old}: {old!r} is also part of {used!r}, a name the game or the tools use, "
            "and renaming would change it too. Make a new character with `dst new` and copy your work over"
        )


def check(repo: Path, old: str, new: str) -> Path:
    """Return OLD's folder, after checking OLD can be renamed and NEW is a free, allowed id."""
    source = check_old(repo, old)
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
        character.config(made)  # check the copy before the original goes
        target = made.rename(repo / new)
    shutil.rmtree(source)
    return target
