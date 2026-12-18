"""Add-ons: optional features (like a pet) that a character can add or remove.

An add-on lives in common/addons/<kind>/<preset>/:

    addon.json   its description, the shared Lua libraries it needs, the files it writes,
                 and any settings it takes (like a number to tune)
    modmain.lua  a block of statements added to the end of the character's modmain.lua
    other files  templates for the files named in addon.json "files"

Templates use {{id}}, {{ID}} and {{name}} for the character's folder name, the same in
capitals, and their short in-game name, plus the add-on's own settings.

An add-on owns only its block, its files and its libraries, so removing it never touches
the rest of the character. character.json remembers each add-on's settings and a
fingerprint of every file it wrote, so a file you changed by hand is never overwritten
or deleted (unless you ask with --force).

Every change is worked out first and only then written, so a problem stops it before
anything has changed.
"""

import hashlib
import json
import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, TypedDict, cast

import character
import lua_libs
from templates import fill, fill_file, unescape_lua
from textfiles import newline_of, read, subfolders, with_newlines, write

ADDONS = Path(__file__).resolve().parents[1] / "common" / "addons"

BEGIN = (
    "-- [dst add-on: {kind} {preset}] Added by `dst add`. "
    "Don't edit this block: `dst remove {kind} {id} {preset}` takes it out."
)
END = "-- [end add-on: {kind} {preset}]"
INSTALLED = re.compile(r"^-- \[dst add-on: (\w+) (\w+)\]", re.MULTILINE)
NUMBER = re.compile(r"-?\d+(\.\d+)?")
WHOLE = re.compile(r"-?\d+")
INFINITY = float("inf")


class Setting(TypedDict, total=False):
    """One setting an add-on takes, from its addon.json."""

    type: str  # "number" (written into Lua as a number) or "text" (inside a Lua string)
    default: str
    help: str
    minimum: float  # for numbers: the smallest and largest allowed
    maximum: float


class Manifest(TypedDict, total=False):
    """An add-on's addon.json."""

    description: str
    lua: list[str]  # shared libraries it needs (common/lua/<name>)
    files: dict[str, str]  # template file -> where it goes in the character
    settings: dict[str, Setting]
    speech: list[str]  # the speech keys it gives lines to, like ANNOUNCE_X or DESCRIBE.{{ID}}_Y


@dataclass(frozen=True)
class Plan:
    """Everything one add or remove will change, worked out before anything is written."""

    writes: dict[Path, str] = field(default_factory=dict)
    deletes: list[Path] = field(default_factory=list)
    settings: character.Settings = field(default_factory=dict)
    report: list[str] = field(default_factory=list)


# --------------------------------------------------------------------------- presets


def kinds() -> list[str]:
    """Return the names of the add-on kinds under common/addons."""
    return subfolders(ADDONS)


def presets(kind: str) -> list[str]:
    """Return the names of the presets available for the add-on KIND."""
    return subfolders(ADDONS / kind)


def preset_folder(kind: str, preset: str) -> Path:
    """Return the folder of a preset, raising ValueError if the preset doesn't exist."""
    if preset not in presets(kind):
        raise ValueError(f"no {kind} preset {preset!r}; choose from {presets(kind) or 'none'}")
    return ADDONS / kind / preset


def manifest(kind: str, preset: str) -> Manifest:
    """Return a preset's addon.json, read from disk."""
    return cast("Manifest", json.loads(read(preset_folder(kind, preset) / "addon.json")))


def default_preset(kind: str) -> str:
    """Return the only preset of KIND, or raise asking to choose one."""
    found = presets(kind)
    if len(found) != 1:
        raise ValueError(f"choose a {kind} preset: {found or 'none available'}")
    return found[0]


def key(kind: str, preset: str) -> str:
    """Return the add-on's name in character.json's "addons"."""
    return f"{kind} {preset}"


# --------------------------------------------------------------------------- settings


def check_setting(name: str, value: str, setting: Setting) -> None:
    """Check VALUE against the setting's "type": "number", or "integer" for whole numbers."""
    CHECKERS.get(setting.get("type", ""), accept)(name, value, setting)


def accept(_name: str, _value: str, _setting: Setting) -> None:
    """Write settings of other types as given."""


def check_integer(name: str, value: str, setting: Setting) -> None:
    """Check VALUE is a whole number inside the setting's limits, or raise ValueError."""
    if not WHOLE.fullmatch(value):
        raise ValueError(f"setting {name} must be a whole number, like 3 (got {value!r})")
    check_number(name, value, setting)


def check_number(name: str, value: str, setting: Setting) -> None:
    """Check VALUE is a number inside the setting's minimum and maximum, or raise ValueError."""
    if not NUMBER.fullmatch(value):
        raise ValueError(f"setting {name} must be a number, like 1.5 (got {value!r})")
    low, high = setting.get("minimum", -INFINITY), setting.get("maximum", INFINITY)
    if not low <= float(value) <= high:
        raise ValueError(f"setting {name} must be from {low:g} to {high:g} (got {value})")


CHECKERS: dict[str, Callable[[str, str, Setting], None]] = {"number": check_number, "integer": check_integer}


def chosen_settings(details: Manifest, saved: Mapping[str, str], given: Mapping[str, str]) -> dict[str, str]:
    """Return the add-on's settings: given ones, else saved ones, else the defaults."""
    known = details.get("settings", {})
    refuse_unknown(given, known)
    chosen = defaults(known) | only_known(saved, known) | dict(given)
    check_settings(chosen, known)
    return chosen


def refuse_unknown(given: Mapping[str, str], known: Mapping[str, Setting]) -> None:
    """Raise ValueError if GIVEN has a setting name the add-on doesn't take."""
    unknown = sorted(given.keys() - known.keys())
    if unknown:
        raise ValueError(f"unknown settings {unknown}; this add-on takes {sorted(known) or 'none'}")


def only_known(saved: Mapping[str, str], known: Mapping[str, Setting]) -> dict[str, str]:
    """Return the saved settings that the add-on still takes, dropping any it no longer has."""
    return {name: value for name, value in saved.items() if name in known}


def defaults(known: Mapping[str, Setting]) -> dict[str, str]:
    """Return each setting's default value, keyed by setting name."""
    return {name: setting.get("default", "") for name, setting in known.items()}


def check_settings(chosen: Mapping[str, str], known: Mapping[str, Setting]) -> None:
    """Check every chosen setting against its definition, raising ValueError on the first bad one."""
    for name, value in chosen.items():
        check_setting(name, value, known[name])


# --------------------------------------------------------------------------- the character


def in_game_name(root: Path) -> str:
    """Return the character's in-game name, from STRINGS.NAMES.<ID> in modmain.lua."""
    pattern = rf'^STRINGS\.NAMES\.{root.name.upper()}\s*=\s*"((?:[^"\\]|\\.)*)"'
    found = re.search(pattern, read(root / "modmain.lua"), re.MULTILINE)
    return unescape_lua(found.group(1)) if found else root.name.replace("_", " ").title()


def values(root: Path, chosen: Mapping[str, str]) -> dict[str, str]:
    """Return what the placeholders stand for, for the character at ROOT."""
    return {"id": root.name, "ID": root.name.upper(), "name": in_game_name(root), **chosen}


def records(settings: character.Settings) -> dict[str, Any]:
    """Return character.json's add-on records, checking they're shaped as `dst add` writes them."""
    found = settings.get("addons", {})
    if not is_records(found):
        raise ValueError(
            'character.json: "addons" is damaged. `dst add` writes it as {"kind preset": '
            '{"files": {...}, "settings": {...}}}; put back the last good copy (git checkout)'
        )
    return cast("dict[str, Any]", found)


def is_records(found: object) -> bool:
    """Return whether FOUND is a dict of well-formed add-on records."""
    return isinstance(found, dict) and all(is_record(entry) for entry in found.values())


def is_record(entry: object) -> bool:
    """Return whether ENTRY is a dict whose "files" and "settings" parts, if present, are dicts."""
    return isinstance(entry, dict) and all(
        isinstance(entry.get(part, {}), dict) for part in ("files", "settings")
    )


def record(settings: character.Settings, kind: str, preset: str) -> dict[str, Any]:
    """Return the saved record for one add-on in SETTINGS, or an empty dict if it isn't recorded."""
    return cast("dict[str, Any]", records(settings).get(key(kind, preset), {}))


def fingerprint(text: str) -> str:
    """Return a short fingerprint of TEXT, the same whichever line endings it has."""
    return hashlib.sha256(unix(text).encode("utf-8")).hexdigest()[:16]


def unix(text: str) -> str:
    """Return TEXT with Unix line endings, so a Windows checkout of a file still counts as the same."""
    return text.replace("\r\n", "\n")


def in_style_of(path: Path, text: str) -> str:
    """Return TEXT with the line endings PATH already uses (if it exists)."""
    return with_newlines(text, newline_of(read(path))) if path.is_file() else text


# --------------------------------------------------------------------------- the modmain block


def block_pattern(kind: str, preset: str) -> re.Pattern[str]:
    """Match the add-on's block, with the line break before it."""
    begin = re.escape(f"-- [dst add-on: {kind} {preset}]")
    end = re.escape(END.format(kind=kind, preset=preset))
    return re.compile(rf"(\r?\n)?^{begin}.*?^{end}[ \t]*(\r?\n|$)", re.MULTILINE | re.DOTALL)


def render_block(kind: str, preset: str, fills: Mapping[str, str], newline: str) -> str:
    """Return the add-on's block for modmain.lua, between its marker lines."""
    body = fill_file("modmain.lua", read(preset_folder(kind, preset) / "modmain.lua"), fills).rstrip("\n")
    begin = BEGIN.format(kind=kind, preset=preset, id=fills["id"])
    end = END.format(kind=kind, preset=preset)
    return with_newlines(f"{begin}\n{body}\n{end}\n", newline)


def has_begin(text: str, kind: str, preset: str) -> bool:
    """Return whether TEXT contains the add-on's begin marker line."""
    return f"-- [dst add-on: {kind} {preset}]" in text


def has_block(text: str, kind: str, preset: str) -> bool:
    """Whether TEXT has the add-on's block. Raises if only part of it is there."""
    found = block_pattern(kind, preset).search(text) is not None
    if has_begin(text, kind, preset) and not found:
        raise ValueError(
            f"modmain.lua's {kind} {preset} block is damaged (its end line is missing or changed): "
            "put back its last line, or delete the block by hand"
        )
    return found


def ends_with_newline(text: str) -> str:
    """Return TEXT ending with a line break (empty text is returned as is)."""
    return text if text.endswith("\n") or not text else text + newline_of(text)


def with_block(text: str, block: str, kind: str, preset: str) -> str:
    """Return TEXT with the add-on's block replaced, or added at the end after a blank line."""
    if has_block(text, kind, preset):
        return block_pattern(kind, preset).sub(lambda _: newline_of(text) + block, text, count=1)
    return ends_with_newline(text) + newline_of(text) + block


def without_block(text: str, kind: str, preset: str) -> str:
    """Return TEXT with the add-on's block, and the line break before it, removed."""
    return block_pattern(kind, preset).sub("", text, count=1)


def current_block(text: str, kind: str, preset: str) -> str | None:
    """Return the add-on's block as it is in TEXT, or None if there is none."""
    found = block_pattern(kind, preset).search(text)
    return found.group(0).lstrip("\r\n") if found else None


def installed(root: Path) -> list[tuple[str, str]]:
    """Return the add-ons in ROOT's modmain.lua, as (kind, preset) pairs.

    An art-only project, with no modmain.lua yet, has none.
    """
    main = root / "modmain.lua"
    return sorted(set(INSTALLED.findall(read(main)))) if main.is_file() else []


# --------------------------------------------------------------------------- files


def item_art_module(root: Path, preset: str) -> str:
    """Opt in per item when both the character's bindings and this item's build exist."""
    module = f"{root.name}_item_art"
    if root / "tools/items" / f"{root.name}_{preset}" in character.item_sources(root):
        return module
    return ""


def planned_files(root: Path, kind: str, preset: str, fills: Mapping[str, str]) -> dict[Path, str]:
    """Return the add-on's files for ROOT: where each goes, mapped to its text."""
    folder = preset_folder(kind, preset)
    files = manifest(kind, preset).get("files", {}).items()
    if kind == "item":
        fills = {"item_art_module": item_art_module(root, preset), **fills}
    return {root / fill(target, fills): fill_file(target, read(folder / src), fills) for src, target in files}


def relative(root: Path, path: Path) -> str:
    """Return PATH relative to ROOT, with forward slashes, as character.json stores it."""
    return path.relative_to(root).as_posix()


def is_ours(root: Path, path: Path, made: str, written: Mapping[str, str]) -> bool:
    """Whether PATH is as the add-on left it: what we'd write now, or what we last wrote."""
    text = read(path)
    return unix(text) == unix(made) or written.get(relative(root, path)) == fingerprint(text)


def is_edited(root: Path, path: Path, made: str, written: Mapping[str, str]) -> bool:
    """Return whether PATH exists and was changed by hand since the add-on wrote it."""
    return path.is_file() and not is_ours(root, path, made, written)


def hand_edited(root: Path, files: Mapping[Path, str], written: Mapping[str, str]) -> list[Path]:
    """Return the files that exist and were changed by hand since the add-on wrote them."""
    return [path for path, made in files.items() if is_edited(root, path, made, written)]


def report(template: str, root: Path, paths: Iterable[Path]) -> list[str]:
    """Return one report line per path, filling the path (relative to ROOT) into TEMPLATE."""
    return [template.format(relative(root, path)) for path in paths]


# --------------------------------------------------------------------------- shared libraries


def library_requires(name: str) -> set[str]:
    """Return the shared libraries that library NAME requires."""
    return lua_libs.requires("".join(read(path) for path in lua_libs.sources(name)))


def with_dependencies(used: set[str], names: Sequence[str]) -> set[str]:
    """Return USED plus every library in NAMES that they need, directly or not."""
    found, pending = set(used), sorted(used)
    while pending:
        new = library_requires(pending.pop()) & set(names) - found
        found |= new
        pending += sorted(new)
    return found


def required_by(texts: Iterable[str], mod: str) -> set[str]:
    """Return the libraries that Lua TEXTS require through MOD's copies, however it's written."""
    pattern = re.compile(rf"""\brequire\s*\(?\s*["']{re.escape(mod)}_([a-z][a-z0-9_]*)/""")
    return {name for text in texts for name in pattern.findall(text)}


def used_libraries(texts: Iterable[str], mod: str, names: Sequence[str]) -> list[str]:
    """Return the libraries of NAMES that TEXTS (or another of them) still require."""
    used = with_dependencies(required_by(texts, mod) & set(names), names)
    return [name for name in names if name in used]


def merged(first: Sequence[str], more: Sequence[str]) -> list[str]:
    """Return FIRST followed by the names in MORE that it doesn't already have."""
    return [*first, *(name for name in more if name not in first)]


def without_key(settings: character.Settings, name: str) -> character.Settings:
    """Return SETTINGS without the key NAME."""
    return {other: value for other, value in settings.items() if other != name}


def inserted(settings: character.Settings, name: str, value: object, after: str) -> character.Settings:
    """Return SETTINGS with NAME added just after AFTER (or at the end)."""
    items = list(settings.items())
    index = list(settings).index(after) + 1 if after in settings else len(items)
    return dict([*items[:index], (name, value), *items[index:]])


def replaced(settings: character.Settings, name: str, value: object) -> character.Settings:
    """Return SETTINGS with NAME's value replaced, keeping the key order."""
    return {other: value if other == name else old for other, old in settings.items()}


def with_key(settings: character.Settings, name: str, value: object, after: str) -> character.Settings:
    """Return SETTINGS with NAME set to VALUE where it is (a new one goes after AFTER)."""
    if name in settings:
        return replaced(settings, name, value)
    return inserted(settings, name, value, after)


def with_setting(settings: character.Settings, name: str, value: object, after: str) -> character.Settings:
    """Return SETTINGS with NAME set to VALUE, or removed when VALUE is empty."""
    return with_key(settings, name, value, after) if value else without_key(settings, name)


def with_libraries(settings: character.Settings, names: Sequence[str]) -> character.Settings:
    """Return SETTINGS listing NAMES as its shared libraries (and no "lua" key for none)."""
    lua_libs.check_names(list(names))
    return with_setting(settings, "lua", list(names), after="id")


def with_record(
    settings: character.Settings, name: str, entry: Mapping[str, Any] | None
) -> character.Settings:
    """Return SETTINGS with add-on NAME's record set to ENTRY (or removed, for None)."""
    found = records(settings)
    entries = with_key(found, name, dict(entry), after="") if entry else without_key(found, name)
    return with_setting(settings, "addons", entries, after="lua")


# --------------------------------------------------------------------------- planning


def plan_add(root: Path, kind: str, preset: str, *, force: bool, given: Mapping[str, str]) -> Plan:
    """Work out adding (or refreshing) an add-on, without changing anything."""
    details, settings = manifest(kind, preset), character.read_settings(root)
    saved = record(settings, kind, preset)
    chosen = chosen_settings(details, saved.get("settings", {}), given)
    fills = values(root, chosen)
    main_text = read(root / "modmain.lua")
    block = render_block(kind, preset, fills, newline_of(main_text))
    files = planned_files(root, kind, preset, fills)
    kept = kept_files(root, files, saved, force=force)
    writes = without_paths(files, kept)
    names = merged(settings.get("lua", []), details.get("lua", []))
    entry = new_record(root, saved, writes, chosen)
    new_settings = with_record(with_libraries(settings, names), key(kind, preset), entry)
    return Plan(
        writes={root / "modmain.lua": with_block(main_text, block, kind, preset), **writes},
        settings=new_settings,
        report=[
            *report("wrote {}", root, changed(writes)),
            *report("kept your {} (use --force to replace it)", root, kept),
            f"modmain.lua: {kind} {preset} block",
            f"shared Lua: {', '.join(names) or 'none'}",
        ],
    )


def kept_files(root: Path, files: Mapping[Path, str], saved: Mapping[str, Any], *, force: bool) -> list[Path]:
    """Return the files to leave alone: ones changed by hand, unless FORCE."""
    return [] if force else hand_edited(root, files, saved.get("files", {}))


def without_paths(files: Mapping[Path, str], skip: Sequence[Path]) -> dict[Path, str]:
    """Return FILES without the paths listed in SKIP."""
    return {path: text for path, text in files.items() if path not in skip}


def new_record(
    root: Path, saved: Mapping[str, Any], writes: Mapping[Path, str], chosen: Mapping[str, str]
) -> dict[str, Any]:
    """Return the add-on's record: fingerprints of the files as written, and its settings."""
    written = {relative(root, path): fingerprint(text) for path, text in writes.items()}
    entry: dict[str, Any] = {"files": {**saved.get("files", {}), **written}}
    return entry | ({"settings": dict(chosen)} if chosen else {})


def same(path: Path, text: str) -> bool:
    """Return whether PATH exists and already holds TEXT (ignoring line endings)."""
    return path.is_file() and unix(read(path)) == unix(text)


def changed(writes: Mapping[Path, str]) -> list[Path]:
    """Return the files in WRITES whose text is different from what's there now."""
    return [path for path, text in writes.items() if not same(path, text)]


def require_block(root: Path, text: str, kind: str, preset: str) -> None:
    """Raise ValueError if ROOT's modmain.lua doesn't have the add-on's block."""
    if not has_block(text, kind, preset):
        raise ValueError(f"{root.name} has no {kind} {preset}")


def deletable(files: Iterable[Path], kept: Sequence[Path]) -> list[Path]:
    """Return the files that exist and aren't being kept."""
    return [path for path in existing(files) if path not in kept]


def existing(paths: Iterable[Path]) -> list[Path]:
    """Return the paths that are existing files."""
    return [path for path in paths if path.is_file()]


def plan_remove(root: Path, kind: str, preset: str, *, force: bool) -> Plan:
    """Work out removing an add-on, without changing anything."""
    settings = character.read_settings(root)
    main_text = read(root / "modmain.lua")
    require_block(root, main_text, kind, preset)
    saved = record(settings, kind, preset)
    chosen = chosen_settings(manifest(kind, preset), saved.get("settings", {}), {})
    files = planned_files(root, kind, preset, values(root, chosen))
    kept = kept_files(root, files, saved, force=force)
    deletes = deletable(files, kept)
    new_main = without_block(main_text, kind, preset)
    texts = [new_main, *own_lua_except(root, [*deletes, root / "modmain.lua"])]
    names = used_libraries(texts, root.name, settings.get("lua", []))
    new_settings = with_record(with_libraries(settings, names), key(kind, preset), None)
    return Plan(
        writes={root / "modmain.lua": new_main},
        deletes=deletes,
        settings=new_settings,
        report=[
            *report("removed {}", root, deletes),
            *report("left your changed {} in place (use --force to delete it)", root, kept),
            f"modmain.lua: removed the {kind} {preset} block",
            f"shared Lua: {', '.join(names) or 'none'}",
        ],
    )


def own_lua_except(root: Path, skip: Sequence[Path]) -> list[str]:
    """Return the text of the character's own Lua files (not library copies), except SKIP."""
    excluded = lua_libs.copies(root) | set(skip)
    return [read(path) for path in sorted(root.rglob("*.lua")) if path not in excluded]


def library_problems(root: Path, names: Sequence[str]) -> list[str]:
    """Return a problem for each shared library the character's code needs but doesn't list.

    A library another one needs (petkit needs lines) counts too. Folders of the character's
    own that aren't shared libraries are left alone.
    """
    shared = lua_libs.available()
    used = required_by(own_lua_except(root, []), root.name) & set(shared)
    missing = sorted(with_dependencies(used, shared) - set(names))
    return [
        f"the code requires the shared library {name}, but character.json's \"lua\" doesn't list it: add it"
        for name in missing
    ]


def apply(root: Path, plan: Plan) -> list[str]:
    """Make the changes PLAN describes, and return its report."""
    for path, text in plan.writes.items():
        write(path, in_style_of(path, text))
    for path in plan.deletes:
        path.unlink()
    character.write_settings(root, plan.settings)
    names = plan.settings.get("lua", [])
    lua_libs.write(root, names)
    lua_libs.remove_stale(root, names)
    return plan.report


# --------------------------------------------------------------------------- add, remove, check


def add(
    root: Path, kind: str, preset: str, *, force: bool = False, settings: Mapping[str, str] | None = None
) -> list[str]:
    """Add (or refresh) an add-on. Returns a list of what happened, for the user."""
    return apply(root, plan_add(root, kind, preset, force=force, given=settings or {}))


def remove(root: Path, kind: str, preset: str, *, force: bool = False) -> list[str]:
    """Remove an add-on: its block, its files, and libraries nothing else uses."""
    return apply(root, plan_remove(root, kind, preset, force=force))


def stale_block(root: Path, kind: str, preset: str, main_text: str) -> list[str]:
    """Return a problem if the add-on's block differs from what `add` would write now."""
    saved = record(character.read_settings(root), kind, preset)
    chosen = chosen_settings(manifest(kind, preset), saved.get("settings", {}), {})
    block = render_block(kind, preset, values(root, chosen), newline_of(main_text))
    if current_block(main_text, kind, preset) == block:
        return []
    return [
        f"the {kind} {preset} block in modmain.lua is out of date: run `{fix_command(kind, preset, root)}`"
    ]


def fix_command(kind: str, preset: str, root: Path) -> str:
    """Return the `dst add` command that refreshes an add-on (naming the preset when it must)."""
    named = "" if len(presets(kind)) == 1 else f" {preset}"
    return f"dst add {kind} {root.name}{named}"


def missing_files(root: Path, kind: str, preset: str) -> list[str]:
    """Return a problem for each file the add-on wrote that's gone."""
    written = record(character.read_settings(root), kind, preset).get("files", {})
    return [
        f"{path} is missing (the {kind} {preset} add-on needs it): run `{fix_command(kind, preset, root)}`"
        for path in written
        if not (root / path).is_file()
    ]


def known(kind: str, preset: str) -> bool:
    """Return whether PRESET is an add-on preset of KIND."""
    return preset in presets(kind)


def addon_problems(root: Path, kind: str, preset: str, main_text: str) -> list[str]:
    """Return what's wrong with one installed add-on.

    That is an unknown preset, an out-of-date block or missing files.
    """
    if not known(kind, preset):
        return [f"unknown add-on {kind} {preset} in modmain.lua"]
    return stale_block(root, kind, preset, main_text) + missing_files(root, kind, preset)


def problems(root: Path) -> list[str]:
    """Return what's wrong with ROOT's add-on blocks (empty when they match common/addons)."""
    main = root / "modmain.lua"
    return block_problems(root, read(main)) if main.is_file() else []


def block_problems(root: Path, main_text: str) -> list[str]:
    """Return the problems of every add-on block found in MAIN_TEXT."""
    return [
        problem
        for kind, preset in installed(root)
        for problem in addon_problems(root, kind, preset, main_text)
    ]
