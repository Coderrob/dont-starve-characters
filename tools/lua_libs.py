"""Shared Lua libraries: written once in common/lua/, copied into each mod that uses them.

A character mod has to work on its own, and DST puts every enabled mod's scripts on one
`require` path. So a mod can't load another mod's code, and two mods shipping the same
file name would collide. Instead each mod gets its own copy under its own name:

    common/lua/petkit/pet.lua    ->  <mod>/scripts/<mod>_petkit/pet.lua

and `require "petkit/..."` inside the library becomes `require "<mod>_petkit/..."`.
A character lists the libraries it uses in character.json: "lua": ["petkit"].
"""

import re
from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import TypeGuard

from textfiles import newline_of, read, subfolders, with_newlines
from textfiles import write as write_text

COMMON = Path(__file__).resolve().parents[1] / "common" / "lua"

# The library name at the start of a require path: require "petkit/pet" or require("petkit/pet").
REQUIRE = re.compile(r"""(\brequire\s*\(?\s*["'])([a-z][a-z0-9_]*)/""")

HEADER = "-- Copied from common/lua/{source} by `dst build` and `dst add`. Edit that file, not this copy.\n"


def available() -> list[str]:
    """Return the names of the shared libraries (folders under common/lua/)."""
    return subfolders(COMMON)


def is_distinct_list(value: object) -> TypeGuard[list[str]]:
    """Return whether VALUE is a list with no repeated items."""
    return isinstance(value, list) and len(set(value)) == len(value)


def check_names(libraries: object) -> None:
    """Raise unless LIBRARIES is a list of distinct, existing library names."""
    if not is_distinct_list(libraries):
        raise ValueError("lua must be a list of distinct shared library names")
    unknown = sorted(set(libraries) - set(available()))
    if unknown:
        raise ValueError(f"unknown shared Lua libraries {unknown}; see {COMMON}")


def namespace(mod: str, library: str) -> str:
    """Return the folder name of LIBRARY's copy in mod MOD, like "mod_petkit"."""
    return f"{mod}_{library}"


def folder(root: Path, library: str) -> Path:
    """Return where ROOT's copy of LIBRARY lives."""
    return root / "scripts" / namespace(root.name, library)


def requires(text: str) -> set[str]:
    """Return the shared libraries TEXT requires."""
    return {name for _, name in REQUIRE.findall(text)} & set(available())


def rewrite_requires(text: str, mod: str, libraries: Sequence[str]) -> str:
    """Point requires of shared libraries at MOD's own copies."""
    shared = set(available())

    def rename(match: re.Match[str]) -> str:
        prefix, name = match.groups()
        if name not in shared:
            return match.group(0)  # The game's own scripts, like "brains/braincommon".
        if name not in libraries:
            raise ValueError(f"shared library {name!r} is required but not listed in lua")
        return f"{prefix}{namespace(mod, name)}/"

    return REQUIRE.sub(rename, text)


def render(source: Path, mod: str, libraries: Sequence[str]) -> str:
    """Return the text of MOD's copy of the library file SOURCE."""
    text = read(source)
    header = with_newlines(HEADER.format(source=source.relative_to(COMMON).as_posix()), newline_of(text))
    return header + rewrite_requires(text, mod, libraries)


def sources(library: str) -> list[Path]:
    """Return the Lua files of the shared library, sorted."""
    return sorted((COMMON / library).rglob("*.lua"))


def library_copies(root: Path, library: str, libraries: Sequence[str]) -> dict[Path, str]:
    """Return ROOT's copy of LIBRARY: each file's path mapped to its text."""
    target = folder(root, library)
    return {
        target / source.relative_to(COMMON / library): render(source, root.name, libraries)
        for source in sources(library)
    }


def expected(root: Path, libraries: Sequence[str]) -> dict[Path, str]:
    """Return every file ROOT's copies should contain, mapped to its text."""
    files: dict[Path, str] = {}
    for library in libraries:
        files.update(library_copies(root, library, libraries))
    return files


def copies(root: Path) -> set[Path]:
    """Return the Lua files currently in any of ROOT's library folders, listed or not."""
    found: set[Path] = set()
    for library in available():
        found.update(folder(root, library).rglob("*.lua"))
    return found


def write(root: Path, libraries: Sequence[str]) -> list[Path]:
    """Write ROOT's copies of LIBRARIES. Returns the files written."""
    files = expected(root, libraries)
    for path, text in files.items():
        write_text(path, text)
    return sorted(files)


def stale(root: Path, libraries: Sequence[str]) -> list[Path]:
    """Return copies that shouldn't be there: removed from the library, or library not listed."""
    return sorted(copies(root) - set(expected(root, libraries)))


def remove_if_empty(directory: Path) -> None:
    """Remove DIRECTORY if it exists and has nothing in it."""
    if directory.is_dir() and not any(directory.iterdir()):
        directory.rmdir()


def deepest_first(directory: Path) -> list[Path]:
    """Return DIRECTORY's subfolders, deepest first, and then DIRECTORY itself."""
    return [*sorted((sub for sub in directory.rglob("*") if sub.is_dir()), reverse=True), directory]


def prune_empty(directory: Path) -> None:
    """Remove DIRECTORY and its subfolders if they hold no files."""
    for sub in deepest_first(directory):
        remove_if_empty(sub)


def remove_stale(root: Path, libraries: Sequence[str]) -> int:
    """Delete stale copies, and library folders left empty. Returns how many files went."""
    gone = stale(root, libraries)
    for path in gone:
        path.unlink()
    for library in available():
        prune_empty(folder(root, library))
    return len(gone)


def listed(word: str, root: Path, paths: Iterable[Path]) -> list[str]:
    """Return a line for each path, as "WORD path", with paths relative to ROOT."""
    return [f"{word} {path.relative_to(root).as_posix()}" for path in paths]


def missing(files: dict[Path, str]) -> list[Path]:
    """Return the paths in FILES that don't exist."""
    return [path for path in files if not path.is_file()]


def is_edited(path: Path, text: str) -> bool:
    """Return whether PATH exists and its text differs from TEXT."""
    return path.is_file() and read(path) != text


def edited(files: dict[Path, str]) -> list[Path]:
    """Return the paths in FILES whose text was changed from what's expected."""
    return [path for path, text in files.items() if is_edited(path, text)]


def problems(root: Path, libraries: Sequence[str]) -> list[str]:
    """Return what's wrong with ROOT's copies, one line each (empty when they match common/lua)."""
    files = expected(root, libraries)
    return (
        listed("missing", root, missing(files))
        + listed("edited", root, edited(files))
        + listed("stale", root, stale(root, libraries))
    )


def check(root: Path, libraries: Sequence[str]) -> int:
    """Raise if ROOT's copies differ from common/lua. Returns how many files were checked."""
    found = problems(root, libraries)
    if found:
        raise ValueError(
            "shared Lua copies are out of date (run `dst build <character>`): " + "; ".join(found)
        )
    return len(expected(root, libraries))
