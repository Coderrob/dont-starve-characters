"""Check a character's own item art: that every name it gives is in its animation files.

An item add-on borrows the game's art until the character has its own. The character's
own art is named in scripts/<id>_item_art.lua (one table per piece, like the bow, its
arrow and its quiver), and its pictures are built into anim/*.zip and images/. A name
spelled wrong there doesn't fail anywhere until the game shows an invisible or frozen
item, so this reads both sides and compares them:

- every piece has the keys the game's stand-in art has (the prefab reads them all);
- banks, builds, held or worn symbols and animations that start with "<id>_" are in the
  character's own anim/*.zip files (other names are the game's own, and aren't checked);
- every asset file whose name starts with "<id>_" exists, and inventory and map pictures
  are in the atlas named beside them.

It also says, for each item, whether it uses the character's own art or the stand-in.
"""

import re
import struct
import zipfile
from collections.abc import Callable, Iterable, Iterator, Mapping
from dataclasses import dataclass, field
from functools import partial
from itertools import chain
from pathlib import Path
from typing import Any

import addons
import character
from bildfmt import decode_build, kleihash
from textfiles import read

ANIM_HEADER = struct.Struct("<5I")  # version, element, frame, event and animation counts
FRAME_BOX = 16  # x, y, w, h
ELEMENT = 40  # symbol hash, frame, layer hash, 2x3 transform, depth
OWN, STAND_IN, READY = "own art", "stand-in art", "own art not used yet"


# --------------------------------------------------------------------------- the anim files


@dataclass
class Anims:
    """What a character's anim/*.zip files hold: builds and their symbols, and animations by bank."""

    builds: dict[str, set[int]] = field(default_factory=dict)  # build name (lowercase) -> symbol hashes
    banks: dict[int, set[str]] = field(default_factory=dict)  # bank hash -> animation names


class Reader:
    """Reads an anim.bin payload from the front."""

    def __init__(self, data: bytes) -> None:
        """Start reading DATA from its first byte."""
        self.data, self.at = data, 0

    def take(self, size: int) -> bytes:
        """Return the next SIZE bytes and move on, raising ValueError if the data ends too soon."""
        chunk = self.data[self.at : self.at + size]
        if len(chunk) != size:
            raise ValueError("anim.bin ends too soon")
        self.at += size
        return chunk

    def u32(self) -> int:
        """Read an unsigned 32-bit little-endian number."""
        value: int = struct.unpack("<I", self.take(4))[0]
        return value

    def text(self) -> str:
        """Read a string stored as a 32-bit length followed by UTF-8 bytes."""
        return self.take(self.u32()).decode("utf-8")


def animations(data: bytes) -> Iterator[tuple[str, int]]:
    """Yield (animation name, bank hash) for each animation in an anim.bin payload."""
    if data[:4] != b"ANIM":
        raise ValueError("not an anim.bin")
    reader = Reader(data)
    reader.at = 4 + ANIM_HEADER.size
    for _ in range(ANIM_HEADER.unpack_from(data, 4)[4]):
        name = reader.text()
        reader.take(1)  # facings
        bank, _rate, frames = struct.unpack("<IfI", reader.take(12))
        skip_frames(reader, frames)
        yield name, bank


def skip_frames(reader: Reader, frames: int) -> None:
    """Move READER past FRAMES animation frames without keeping their contents."""
    for _ in range(frames):
        reader.take(FRAME_BOX)
        reader.take(4 * reader.u32())  # events
        reader.take(ELEMENT * reader.u32())


def read_anims(root: Path) -> Anims:
    """Read every anim/*.zip of the character at ROOT into one Anims record."""
    found = Anims()
    for archive in sorted((root / "anim").glob("*.zip")):
        with zipfile.ZipFile(archive) as opened:
            add_archive(found, opened, set(opened.namelist()))
    return found


def add_archive(found: Anims, opened: zipfile.ZipFile, members: set[str]) -> None:
    """Read the build.bin and anim.bin members of one zip into FOUND."""
    for member in sorted(members & READERS.keys()):
        READERS[member](found, opened.read(member))


def add_build(found: Anims, data: bytes) -> None:
    """Add the build name and its symbol hashes from a build.bin payload to FOUND."""
    build = decode_build(data)
    found.builds.setdefault(build["name"].lower(), set()).update(h for h, _, _ in build["symbols"])


def add_animations(found: Anims, data: bytes) -> None:
    """Add the animation names of each bank from an anim.bin payload to FOUND."""
    for name, bank in animations(data):
        found.banks.setdefault(bank, set()).add(name)


READERS = {"build.bin": add_build, "anim.bin": add_animations}


# --------------------------------------------------------------------------- the art tables


# The game's globals a definition may use while loading (TUNING.X, Vector3(...)): each is a
# stand-in that can be indexed, called and counted with, since only the art is read.
GAME_STUB = """
local stub = {}
local function same() return stub end
setmetatable(stub, { __index = same, __call = same, __add = same, __sub = same, __mul = same,
  __div = same, __unm = same })
setmetatable(_G, { __index = function() return stub end })
"""


def lua_runtime(scripts: Path) -> Any:  # noqa: ANN401 - lupa's runtime is untyped
    """Return a Lua 5.1 runtime that finds modules in SCRIPTS, with the game's globals stubbed."""
    from lupa import lua51  # type: ignore[import-untyped]  # noqa: PLC0415 - only needed here

    runtime = lua51.LuaRuntime(unpack_returned_tuples=True)
    runtime.execute(GAME_STUB)
    runtime.globals().package.path = (scripts / "?.lua").as_posix()
    return runtime


def loaded(runtime: Any, text: str, label: str) -> Any:  # noqa: ANN401 - a Lua table
    """Run Lua TEXT (named LABEL in errors) and return what it returns.

    Raises ValueError on a Lua syntax error, or an error while it runs.
    """
    found = runtime.globals().loadstring(text, "@" + label)
    if isinstance(found, tuple):  # nil and the problem
        raise ValueError(f"{label}: {found[1]}")  # noqa: TRY004 - a Lua syntax error, not a Python type
    return run(found)


def run(chunk: Any) -> Any:  # noqa: ANN401 - a Lua function and what it returns
    """Call the loaded Lua CHUNK, turning a Lua error into a ValueError (its first line names the file)."""
    from lupa.lua51 import LuaError  # type: ignore[import-untyped]  # noqa: PLC0415 - only needed here

    try:
        return chunk()
    except LuaError as error:
        raise ValueError(str(error).splitlines()[0]) from None


def as_python(value: Any) -> Any:  # noqa: ANN401 - Lua values of any shape
    """Return a Lua table as a dict (nested tables too); other values as they are."""
    if not hasattr(value, "items"):
        return value
    return {key: as_python(item) for key, item in value.items()}


def pieces(art: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """Return the art's pieces by name: one ("" ) for most items, several (bow, arrow, ...) for some."""
    if "assets" in art:
        return {"": dict(art)}
    return dict(filter(is_piece, art.items()))


def is_piece(entry: tuple[str, Any]) -> bool:
    """Return whether a (name, value) entry of an art table is a piece: a table of names."""
    return isinstance(entry[1], dict)


def definition(root: Path, preset: str) -> tuple[str, str]:
    """Return (where the item's definition goes, its text) as `dst add` would write it."""
    details = addons.manifest("item", preset)
    saved = addons.record(character.read_settings(root), "item", preset).get("settings", {})
    fills = addons.values(root, addons.chosen_settings(details, saved, {})) | {"item_art_module": ""}
    files = addons.planned_files(root, "item", preset, fills)
    path = next(path for path in files if path.name.endswith("_def.lua"))
    return path.relative_to(root).as_posix(), files[path]


def item_art(root: Path, preset: str) -> tuple[dict[str, Any], dict[str, Any]]:
    """Return (the stand-in art, the art the character's item uses now)."""
    runtime = lua_runtime(root / "scripts")
    label, stand_in_text = definition(root, preset)
    stand_in = loaded_table(runtime, stand_in_text, label)
    current = loaded_table(runtime, read(root / label), label)
    return art_of(stand_in, label), art_of(current, label)


def loaded_table(runtime: Any, text: str, label: str) -> dict[Any, Any]:  # noqa: ANN401 - lupa's runtime
    """Run Lua TEXT and return the table it returns, as a dict; raise ValueError if it returns no table."""
    found = as_python(loaded(runtime, text, label))
    if not isinstance(found, dict):
        raise ValueError(f"{label} must end by returning a table (like `return {{ ... }}`)")  # noqa: TRY004
    return found


def art_of(definition: Mapping[str, Any], label: str) -> dict[str, Any]:
    """Return the `art` table of an item's definition, or raise ValueError naming LABEL."""
    art = definition.get("art")
    if not isinstance(art, dict):
        raise ValueError(f"{label} has no `art` table")  # noqa: TRY004 - a Lua file's shape, not a Python type
    return art


# --------------------------------------------------------------------------- checking


@dataclass(frozen=True)
class Context:
    """What the checks need: the character's folder and what its anim files hold."""

    root: Path
    anims: Anims

    @property
    def own(self) -> str:
        """Return the prefix, "<id>_", that marks a name as the character's own."""
        return f"{self.root.name}_"


def problem_if(found: object, problem: str) -> list[str]:
    """Return [PROBLEM] when FOUND is true, else nothing."""
    return [problem] if found else []


def piece_problems(context: Context, stand_in: Mapping[str, Any], piece: Mapping[str, Any]) -> list[str]:
    """Return the problems of one art piece.

    These are keys the stand-in art has but it lacks, bad files and bad names.
    """
    missing = sorted(set(stand_in) - set(piece) - {"atlas"})
    found = problem_if(missing, f"has no {', '.join(missing)} (the stand-in art has)")
    return found + asset_problems(context, piece) + name_problems(context, piece)


def asset_problems(context: Context, piece: Mapping[str, Any]) -> list[str]:
    """Return a problem for each of the piece's own asset files that doesn't exist."""
    paths = map(asset_path, piece.get("assets", {}).values())
    return [f"no file {path}" for path in filter(partial(is_missing_own, context), paths)]


def asset_path(asset: Mapping[int, str]) -> str:
    """Return the file of an asset, written { "ANIM", "anim/x.zip" }."""
    return asset[2]


def is_missing_own(context: Context, path: str) -> bool:
    """Tell whether PATH is one of the character's own files (named "<id>_...") and isn't there."""
    return is_own(context, path) and not (context.root / path).is_file()


def is_own(context: Context, name: str) -> bool:
    """Return whether NAME (or its file name) starts with the character's own prefix."""
    return Path(str(name)).name.lower().startswith(context.own)


def name_problems(context: Context, piece: Mapping[str, Any]) -> list[str]:
    """Return the problems found by checking each key and value of PIECE."""
    return list(chain.from_iterable(check_name(context, piece, key, value) for key, value in piece.items()))


def check_name(context: Context, piece: Mapping[str, Any], key: str, value: object) -> list[str]:
    """Check one name by what its key ends with: build, bank, symbol, anim, image or minimap."""
    check = CHECKS.get(key.rsplit("_", 1)[-1]) if isinstance(value, str) else None
    return check(context, piece, key, str(value)) if check else []


def check_build(context: Context, _piece: Mapping[str, Any], key: str, value: str) -> list[str]:
    """Check that a build name of the character's own is in its anim files."""
    own = is_own(context, value) and value.lower() not in context.anims.builds
    return problem_if(own, f"{key} {value!r} isn't a build in anim/*.zip")


def check_bank(context: Context, _piece: Mapping[str, Any], key: str, value: str) -> list[str]:
    """Check that a bank name of the character's own has animations in its anim files."""
    own = is_own(context, value) and kleihash(value) not in context.anims.banks
    return problem_if(own, f"{key} {value!r} has no animations in anim/*.zip")


def check_symbol(context: Context, piece: Mapping[str, Any], key: str, value: str) -> list[str]:
    """Check that a symbol is in the build the piece names.

    Builds that aren't the character's own are skipped.
    """
    build = str(piece.get(key.removesuffix("symbol") + "build", ""))
    symbols = context.anims.builds.get(build.lower(), ALL)
    return problem_if(kleihash(value) not in symbols, f"{key} {value!r} isn't in build {build!r}")


def check_anim(context: Context, piece: Mapping[str, Any], key: str, value: str) -> list[str]:
    """Check that an animation is in the piece's bank (banks that aren't the character's own are skipped)."""
    bank = str(piece.get(key.removesuffix("anim") + "bank", piece.get("bank", "")))
    names = context.anims.banks.get(kleihash(bank), ALL)
    has = ", ".join(sorted(names))
    return problem_if(
        value not in names, f"{key} {value!r} isn't an animation in bank {bank!r} (it has {has})"
    )


def check_image(context: Context, piece: Mapping[str, Any], key: str, value: str) -> list[str]:
    """Check that an inventory or map picture's atlas exists and lists the picture."""
    atlas = atlas_of(piece, key)
    if not (context.root / atlas).is_file():
        return problem_if(is_own(context, atlas), f"no file {atlas}")
    picture = tex_name(value)
    return problem_if(
        f'name="{picture}"' not in read(context.root / atlas), f"{key} {picture!r} isn't in {atlas}"
    )


def atlas_of(piece: Mapping[str, Any], key: str) -> str:
    """Return the atlas beside picture KEY: "atlas" for "image", "minimap_atlas" for "minimap"."""
    return str(piece.get("atlas" if key == "image" else key + "_atlas") or "")


def tex_name(value: str) -> str:
    """Return the picture name with its .tex ending."""
    return value if value.endswith(".tex") else value + ".tex"


class Everything(frozenset[Any]):
    """Contains everything: the names in the game's own builds and banks, which aren't checked."""

    def __contains__(self, _item: object) -> bool:
        """Return True for any item."""
        return True


ALL: frozenset[Any] = Everything()
CHECKS: dict[str, Callable[[Context, Mapping[str, Any], str, str], list[str]]] = {
    "build": check_build,
    "bank": check_bank,
    "symbol": check_symbol,
    "anim": check_anim,
    "image": check_image,
    "minimap": check_image,
}


# --------------------------------------------------------------------------- per character


def items(root: Path) -> list[str]:
    """Return the items added to ROOT (none for an art-only project, with no modmain.lua yet)."""
    return [preset for kind, preset in addons.installed(root) if kind == "item"]


def uses_own_art(root: Path, preset: str) -> bool:
    """Return whether the item's definition requires the character's own item art module.

    A missing definition counts as stand-in art: `dst verify` reports the missing file itself.
    """
    path = root / "scripts" / f"{root.name}_{preset}_def.lua"
    return path.is_file() and requires_art(read(path), root.name)


def requires_art(text: str, character_id: str) -> bool:
    """Return whether Lua TEXT requires CHARACTER_ID's item art module, however it's quoted or spaced."""
    return re.search(rf"""require\s*\(?\s*["']{re.escape(character_id)}_item_art["']""", text) is not None


def art_state(root: Path, preset: str) -> str:
    """Return which art the item uses: OWN, the game's STAND_IN, or own art READY that it doesn't use yet."""
    if uses_own_art(root, preset):
        return OWN
    return READY if addons.item_art_module(root, preset) else STAND_IN


def problems(root: Path) -> list[str]:
    """Return what's wrong with the own art of ROOT's items (none when they use the stand-ins)."""
    own = list(filter(partial(uses_own_art, root), items(root)))
    return item_problems(Context(root, read_anims(root)), own) if own else []


def item_problems(context: Context, presets: Iterable[str]) -> list[str]:
    """Return the problems of each preset in PRESETS."""
    return [problem for preset in presets for problem in preset_problems(context, preset)]


def preset_problems(context: Context, preset: str) -> list[str]:
    """Return the problems of one item, comparing each stand-in piece with the character's own."""
    stand_in, current = map(pieces, item_art(context.root, preset))
    found = (compared(context, preset, name, wanted, current) for name, wanted in stand_in.items())
    return list(chain.from_iterable(found))


def compared(
    context: Context, preset: str, name: str, wanted: Mapping[str, Any], current: Mapping[str, Any]
) -> list[str]:
    """Return the problems with piece NAME of item PRESET's own art, labelled like "item bow arrow: ..."."""
    label = " ".join(filter(None, ("item", preset, name)))
    piece = current.get(name)
    found = [] if piece is None else piece_problems(context, wanted, piece)
    return problem_if(piece is None, f"{label}: no art for it") + [f"{label}: {problem}" for problem in found]
