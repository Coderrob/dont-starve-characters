"""How much a character says in its own words.

A character's lines are in scripts/speech_<id>.lua. Anything it doesn't list, it says with
the game's generic line, and add-ons fill in their own lines (like the bow's description)
until the character has one. This reports:

- how many lines the character has;
- for each add-on line, whether the character has its own or uses the add-on's;
- with the game's folder, how many of Wilson's lines (the game's full list) it has, by group.
"""

import zipfile
from collections import Counter
from collections.abc import Iterable, Iterator, Mapping
from functools import partial
from pathlib import Path
from typing import Any, cast

import addons
import item_art
from textfiles import read

WILSON = "scripts/speech_wilson.lua"
BUNDLE = "data/databundles/scripts.zip"
FILE = "scripts/speech_{id}.lua"


def speech_file(root: Path) -> Path:
    """Return the path of the character's speech file."""
    return root / FILE.format(id=root.name)


def lines_in(text: str, label: str, scripts: Path) -> set[str]:
    """Return the key of every line in a speech file's text, like "DESCRIBE.CARROT"."""
    runtime = item_art.lua_runtime(scripts)
    return set(keys(item_art.loaded_table(runtime, text, label)))


def keys(table: Mapping[Any, Any], prefix: str = "") -> Iterator[str]:
    """Yield the key of each line in TABLE: nested names joined by dots; a list of lines is one line."""
    for name, value in table.items():
        yield from line_keys(f"{prefix}{name}", value)


def line_keys(key: str, value: object) -> Iterator[str]:
    """Yield the key for VALUE, or the keys of the lines inside it when it is a table."""
    if is_table(value):
        yield from keys(cast("Mapping[Any, Any]", value), key + ".")
    else:
        yield key


def is_table(value: object) -> bool:
    """Tell whether VALUE is a table of lines by name (not a line, nor a list of lines to pick from)."""
    return isinstance(value, dict) and not is_list(value)


def is_list(table: Mapping[Any, Any]) -> bool:
    """Tell whether TABLE is a list of lines (numbered 1, 2, ...): an empty table is not."""
    return bool(table) and all(isinstance(name, int) for name in table)


def own_lines(root: Path) -> set[str]:
    """Return the keys of the character's own speech lines.

    Raises ValueError if its speech file is missing.
    """
    path = speech_file(root)
    if not path.is_file():
        raise ValueError(f"{path.relative_to(root.parent).as_posix()} is missing")
    return lines_in(read(path), FILE.format(id=root.name), root / "scripts")


def addon_lines(root: Path) -> list[tuple[str, str]]:
    """Return (line key, add-on) for every line the character's add-ons give it."""
    upper = root.name.upper()
    return [
        (line.replace("{{ID}}", upper), f"{kind} {preset}")
        for kind, preset in addons.installed(root)
        for line in addons.manifest(kind, preset).get("speech", [])
    ]


def has_line(own: set[str], key: str) -> bool:
    """Tell whether OWN has KEY, a line under it, or a line above it.

    DESCRIBE.X.GENERIC counts for DESCRIBE.X, and one line for DESCRIBE.X covers all its states.
    """
    return bool(own & related(key)) or any(line.startswith(key + ".") for line in own)


def related(key: str) -> set[str]:
    """Return KEY and the keys above it: DESCRIBE.X.GENERIC gives it, DESCRIBE.X and DESCRIBE."""
    parts = key.split(".")
    return {".".join(parts[:end]) for end in range(1, len(parts) + 1)}


# --------------------------------------------------------------------------- Wilson


def wilson_lines(game: Path) -> set[str]:
    """Return the keys of Wilson's lines, from the game folder GAME."""
    bundle = game / BUNDLE
    if not bundle.is_file():
        raise ValueError(f"no {BUNDLE} in {game}: give the game's folder (the one with data/ in it)")
    with zipfile.ZipFile(bundle) as opened:
        text = opened.read(WILSON).decode("utf-8")
    return lines_in(text, WILSON, game)


def group(key: str) -> str:
    """Return the group a line belongs to: its first name, with ANNOUNCE_X lines together."""
    first = key.split(".", maxsplit=1)[0]
    return "ANNOUNCE" if first.startswith("ANNOUNCE_") else first


def covered(own: set[str], wilson: set[str]) -> set[str]:
    """Return the lines of Wilson's that OWN has (or covers with a line above them)."""
    return set(filter(partial(covers, own), wilson))


def covers(own: set[str], key: str) -> bool:
    """Return whether OWN has the key or a line above it."""
    return bool(own & related(key))


def coverage(own: set[str], wilson: set[str]) -> list[tuple[str, int, int]]:
    """Return (group, lines the character has, Wilson's lines) per group, biggest groups first."""
    total, have = Counter(map(group, wilson)), Counter(map(group, covered(own, wilson)))
    return [(name, have[name], count) for name, count in total.most_common()]


# --------------------------------------------------------------------------- report


def report(root: Path, game: Path | None, *, missing: bool) -> list[str]:
    """Return the report lines on how much speech the character has of its own.

    The comparison with Wilson's lines is added when GAME is given.
    """
    own = own_lines(root)
    lines = [f"{root.name} has {len(own)} lines of its own in {FILE.format(id=root.name)}"]
    lines += addon_report(own, addon_lines(root))
    return lines + (wilson_report(own, wilson_lines(game), missing=missing) if game else [WILSON_HINT])


WILSON_HINT = "add --game-dir <the game's folder> to compare with Wilson's lines (every line the game has)"
ADDON_HEADING = "Lines its add-ons give it (write your own in the speech file to replace them):"


def addon_report(own: set[str], lines: Iterable[tuple[str, str]]) -> list[str]:
    """Return the report lines saying, for each add-on line, whether the character has its own."""
    rows = [f"  {key}: {addon_state(own, key)} ({addon})" for key, addon in lines]
    return [ADDON_HEADING, *rows] if rows else []


def addon_state(own: set[str], key: str) -> str:
    """Return "own line" if the character has KEY, else "add-on default"."""
    return "own line" if has_line(own, key) else "add-on default"


def wilson_report(own: set[str], wilson: set[str], *, missing: bool) -> list[str]:
    """Return the report lines on how many of Wilson's lines the character has.

    Lines are counted by group, and the missing ones are listed on request.
    """
    have = covered(own, wilson)
    share = 100 * len(have) // max(len(wilson), 1)
    lines = [f"Wilson's lines: has {len(have):,} of {len(wilson):,} ({share}%); by group:"]
    lines += [f"  {name}: {count:,} of {total:,}" for name, count, total in shown_groups(own, wilson)]
    return lines + (missing_lines(wilson - have) if missing else [])


def shown_groups(own: set[str], wilson: set[str]) -> list[tuple[str, int, int]]:
    """Return the coverage rows of the groups big enough to show."""
    return [row for row in coverage(own, wilson) if row[2] >= GROUP_SHOWN]


def missing_lines(keys: set[str]) -> list[str]:
    """Return the report lines listing the keys the character doesn't have yet."""
    return ["Lines it doesn't have yet:", *(f"  {key}" for key in sorted(keys))]


GROUP_SHOWN = 10  # smaller groups are left out of the summary
