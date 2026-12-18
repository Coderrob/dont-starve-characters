"""Conventions shared by the character build and verification commands."""

import argparse
import json
import re
import sys
from collections.abc import Callable, Iterable, Iterator
from pathlib import Path
from typing import Any

import lua_libs

TOOLS = Path(__file__).resolve().parent
REPO = TOOLS.parent
SHARED = "@shared/"  # names a file under tools/, shared by every character
BANKS = {"player": "@shared/templates/player_anim.bin", "ghost": "@shared/templates/ghost_anim.bin"}
SECTIONS = {"id", "banks", "art", "ui", "cutout", "lua", "addons"}

# A character's id: its folder name, and the name of its prefab in the game.
ID = re.compile(r"[a-z][a-z0-9_]*")
# Ids a character can't have: Lua words (the id is written into Lua code as a name), and
# the game's own characters (a mod character with one of their names replaces them).
RESERVED_IDS = frozenset(
    {
        *[
            "and",
            "break",
            "do",
            "else",
            "elseif",
            "end",
            "false",
            "for",
            "function",
            "goto",
            "if",
            "in",
            "local",
            "nil",
            "not",
            "or",
            "repeat",
        ],
        *["return", "then", "true", "until", "while"],
        *[
            "wilson",
            "willow",
            "wolfgang",
            "wendy",
            "wx78",
            "wickerbottom",
            "woodie",
            "wes",
            "waxwell",
            "wathgrithr",
        ],
        *["webber", "winona", "warly", "wortox", "wormwood", "wurt", "walter", "wanda", "wonkey"],
        # Windows device names: a folder can't have these names there.
        *["con", "prn", "aux", "nul", *(f"com{n}" for n in range(1, 10)), *(f"lpt{n}" for n in range(1, 10))],
    }
)
UI_SETTINGS = {
    "figure",
    "ghost",
    "head_box",
    "ghost_box",
    "portrait_frame",
    "modicon_frame",
    "font",
    "name_lines",
    "grey_paper",
    "gold_paper",
    "reuse_nameplates_if_font_missing",
}

# The parsed character.json. Its shape is user-written JSON, checked by config().
Settings = dict[str, Any]


def local(root: Path, name: object) -> Path:
    """Resolve a relative path without allowing accidental writes outside the mod."""
    if not isinstance(name, str) or not name or Path(name).anchor:
        raise ValueError(f"Expected a relative path, got {name!r}")
    path = (root / name).resolve()
    if not path.is_relative_to(root) or path == root:
        raise ValueError(f"Path outside {root}: {name}")
    return path


def source(root: Path, name: object) -> Path:
    """Return the file or folder NAME refers to.

    A shared name (`@shared/...`) is looked up in tools/, any other one inside the mod.
    """
    if isinstance(name, str) and name.startswith(SHARED):
        return local(TOOLS, name.removeprefix(SHARED))
    return local(root, name)


def _check_sections(path: Path, data: Settings) -> None:
    """Check the sections of character.json other than id, lua and addons.

    Each must be an object, and the banks must be the known ones.
    """
    for section in data.keys() - {"id", "lua", "addons"}:
        if not isinstance(data[section], dict):
            raise ValueError(f"{path}: {section} must be an object")  # noqa: TRY004 - every config error is a ValueError
    if data.get("banks", {}).keys() - BANKS.keys():
        raise ValueError(f"{path}: only player and ghost banks are supported")


def _check_cutout(root: Path, step: Settings) -> None:
    """Check the "cutout" section has just a source and a PNG output, both safe paths."""
    if step.keys() != {"source", "output"}:
        raise ValueError("cutout requires source and output paths")
    source(root, step["source"])
    dst = local(root, step["output"])
    if dst.suffix.lower() != ".png":
        raise ValueError("cutout output must be a PNG")


def _check_art(art: Settings) -> None:
    """Check the "art" section names its generator as a Python module name."""
    generator = art.get("generator")
    if not isinstance(generator, str) or not generator.isidentifier():
        raise ValueError("art.generator must name a local Python module in the mod's tools/")


def _check_ui(path: Path, options: Settings) -> None:
    """Check the "ui" section has a figure and ghost and no unknown settings."""
    if not {"figure", "ghost"} <= options.keys():
        raise ValueError("ui requires figure and ghost images, or omit ui for finished PNGs")
    if options.keys() - UI_SETTINGS:
        raise ValueError(f"{path}: unknown UI settings {sorted(options.keys() - UI_SETTINGS)}")


def check_id(character: str) -> None:
    """Raise unless CHARACTER can be a character's id."""
    if not ID.fullmatch(character):
        raise ValueError(f"{character!r}: use lowercase letters, digits and _, starting with a letter")
    if character in RESERVED_IDS:
        raise ValueError(f"{character!r} is taken by the game or by Lua; pick another name")


def read_settings(root: Path) -> Settings:
    """Return ROOT's character.json, parsed but not checked (config() checks it)."""
    data = json.loads((root / "character.json").read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict):
        raise ValueError(f"{root / 'character.json'}: must be a JSON object")  # noqa: TRY004 - every config error is a ValueError
    return data


def format_settings(data: Settings) -> str:
    """Return DATA as character.json text: two-space indents, lists of plain values on one line."""
    return formatted(data, "") + "\n"


def formatted(value: object, indent: str) -> str:
    """Return VALUE as JSON text at INDENT, using the character.json layout."""
    if isinstance(value, dict) and value:
        return formatted_object(value, indent)
    if isinstance(value, list) and not is_flat(value):
        return formatted_list(value, indent)
    return json.dumps(value, ensure_ascii=False)


def is_flat(items: list[object]) -> bool:
    """Return whether ITEMS holds no lists or objects."""
    return not any(isinstance(item, (dict, list)) for item in items)


def formatted_object(value: dict[str, object], indent: str) -> str:
    """Return the object VALUE as JSON text with one key per line."""
    inner = indent + "  "
    lines = [
        f"{inner}{json.dumps(key, ensure_ascii=False)}: {formatted(item, inner)}"
        for key, item in value.items()
    ]
    return "{\n" + ",\n".join(lines) + f"\n{indent}}}"


def formatted_list(items: list[object], indent: str) -> str:
    """Return the list ITEMS as JSON text with one item per line."""
    inner = indent + "  "
    return "[\n" + ",\n".join(inner + formatted(item, inner) for item in items) + f"\n{indent}]"


def write_settings(root: Path, data: Settings) -> None:
    """Write DATA as ROOT's character.json, keeping the file's line endings."""
    path = root / "character.json"
    old = path.read_bytes() if path.is_file() else b""
    newline = "\r\n" if b"\r\n" in old else "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(format_settings(data).replace("\n", newline).encode("utf-8"))


def config(root: Path) -> Settings:
    """Return ROOT's character.json, after checking it."""
    return check_settings(root, read_settings(root))


def check_settings(root: Path, data: Settings) -> Settings:
    """Check DATA as ROOT's character.json (saved or not), and return it."""
    path = root / "character.json"
    if data.get("id") != root.name or not ID.fullmatch(root.name):
        raise ValueError(f"{path}: id must match the lowercase character folder name")
    unknown = data.keys() - SECTIONS
    if unknown:
        raise ValueError(f"{path}: unknown settings {sorted(unknown)}")
    if "lua" in data:
        lua_libs.check_names(data["lua"])
    _check_sections(path, data)
    if "cutout" in data:
        _check_cutout(root, data["cutout"])
    if "art" in data:
        _check_art(data["art"])
    if "ui" in data:
        _check_ui(path, data["ui"])
    return data


def item_sources(root: Path) -> Iterator[Path]:
    """Find item rigs supplied alongside character-specific Lua art bindings."""
    if (root / "scripts" / f"{root.name}_item_art.lua").is_file():
        for folder in sorted((root / "tools/items").glob(f"{root.name}_*")):
            if folder.is_dir() and ID.fullmatch(folder.name):
                yield folder


def builds(root: Path, settings: Settings) -> Iterator[tuple[Path, Path, Path]]:
    """Yield (art folder, zip to write, animation bank) for each build.

    That is the player, the ghost and each item rig. Each bank is checked.
    """
    for kind, default in BANKS.items():
        name = root.name if kind == "player" else f"ghost_{root.name}_build"
        bank = source(root, settings.get("banks", {}).get(kind, default))
        with bank.open("rb") as stream:
            if stream.read(4) != b"ANIM":
                raise ValueError(f"Invalid {kind} animation bank: {bank}")
        yield root / "exported" / name, root / "anim" / (name + ".zip"), bank
    for folder in item_sources(root):
        bank = folder / "anim.bin"
        with bank.open("rb") as stream:
            if stream.read(4) != b"ANIM":
                raise ValueError(f"Invalid item animation bank: {bank}")
        yield folder, root / "anim" / (folder.name + ".zip"), bank


Action = Callable[[Path, Settings], object]


def run_one(action: Action, root: Path) -> bool:
    """Print the result of ACTION for one character. Returns whether it worked."""
    try:
        print(f"{root.name}: {action(root, config(root))}", flush=True)
    except Exception as exc:  # noqa: BLE001 - report any error per character and go on to the next
        print(f"{root.name}: {type(exc).__name__}: {exc}", file=sys.stderr)
        return False
    return True


def run_each(action: Action, roots: Iterable[Path]) -> int:
    """Run ACTION on each character, and return 1 if any failed, else 0."""
    results = [run_one(action, root) for root in roots]
    return int(not all(results))


def all_roots() -> list[Path]:
    """Return every character folder in the repository (those with a character.json).

    Hidden folders (".something", like the tools' own .dst-new-... scratch folders) are left out.
    """
    found = (path.parent for path in REPO.glob("*/character.json") if path.is_file())
    return sorted(folder for folder in found if not folder.name.startswith("."))


def resolve(name: str) -> Path:
    """Return the folder for NAME: a character id in the repository, or a path to a mod."""
    path = Path(name)
    return (REPO / path if path.name == name else path).resolve()


def cli(action: Action, description: str | None) -> int:
    """Run ACTION from the command line and return the exit code.

    It runs on one character, or on all of them with --all.
    """
    parser = argparse.ArgumentParser(description=description)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("character", nargs="?", help="character ID or path to a mod directory")
    group.add_argument("--all", action="store_true", help="all top-level character.json files")
    args = parser.parse_args()
    roots = all_roots() if args.all else [resolve(args.character)]
    if not roots:
        parser.error(f"No configured characters under {REPO}")
    return run_each(action, roots)
