"""dst: make and manage Don't Starve Together characters in this repository.

    dst new brave_bea --full-name "Brave Bea" [--gender FEMALE] [--title "The Fearless"]
            [--quote ...] [--perk ...] [--with pet] [--with perk:damage]   (takes every set option)
    dst add pet brave_bea                  (add or refresh an add-on; see `dst list`)
    dst add perk brave_bea damage --set multiplier=1.5
    dst remove pet brave_bea
    dst set brave_bea --health 200 --speed 1.25 --name Bea --title "The Fearless"
    dst items brave_bea --add flint --remove torch
    dst art brave_bea --painting bea.png --cutout --head-box auto
    dst sheet [brave_bea]                  (editable sprite sheets and labeled guides)
    dst slice brave_bea                     (find brave_bea-concept.png or .jpg)
    dst rename brave_bea fearless_bea
    dst next brave_bea                     (what's still placeholder, and what to do next)
    dst speech brave_bea [--game-dir PATH] [--missing]   (how much it says in its own words)
    dst list
    dst build brave_bea | --all
    dst verify brave_bea | --all
    dst install brave_bea [--dry-run ...]   (other options go to install.sh)
    dst doctor
    dst check                              (formatting, linting, types and tests)

New here? Start with docs/README.md, then docs/2-start-your-character.md.

Add --dry-run to new, add, remove, set, items, art, slice or rename to see what it would
change without changing anything.

Here `dst` stands for `python -m uv run tools/dst.py` (run `python -m uv sync` once first).
It works on the repository it lives in, from any folder. Add --help after a command for its
options; for install.sh's own options, run `./install.sh --help`.

Exit status: 0 when it worked; 1 when a character failed to build or verify, a check
failed, or doctor found a problem; 2 when the command couldn't run (a bad name or option,
an unknown add-on, a hand-edited line). install passes on install.sh's own status.
"""

import argparse
import contextlib
import hashlib
import importlib.util
import io
import os
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from functools import partial
from pathlib import Path

import addons
import art
import character
import edit
import item_art
import lua_libs
import nextsteps
import rename
import scaffold
import sheets
import slice_concept
import speech
from build import build
from verify import build_problems, verify_all

OK, PROBLEM = "ok", "PROBLEM"
DST = "python -m uv run tools/dst.py"
SETUP = "python -m pip install uv, then python -m uv sync"
MIN_PYTHON = (3, 10)
PACKAGES = (
    ("PIL", "Pillow"),
    ("numpy", "numpy"),
    ("lizard", "lizard"),
    ("ruff", "ruff"),
    ("mypy", "mypy"),
    ("lupa", "lupa"),
)
UNUSABLE = 2  # exit status for a command that couldn't run (bad name, missing add-on, ...)

Check = tuple[bool, str]
Setup = Callable[[argparse.ArgumentParser], None]


def say(lines: Iterable[str]) -> None:
    """Print each line indented by two spaces."""
    for line in lines:
        print(f"  {line}")


def character_root(name: str) -> Path:
    """Return the folder of the character NAME, or raise ValueError if it has no character.json."""
    root = character.resolve(name)
    if not (root / "character.json").is_file():
        raise ValueError(f"no character {name!r} (expected {root / 'character.json'})")
    return root


def chosen_roots(args: argparse.Namespace) -> list[Path]:
    """Return the characters a command should work on: the one named, or --all of them."""
    if args.all == (args.character is not None):
        raise ValueError("name one character, or use --all (not both)")
    return every_root() if args.all else [character_root(args.character)]


def every_root() -> list[Path]:
    """Return the folders of all characters, or raise ValueError if there are none."""
    found = character.all_roots()
    if not found:
        raise ValueError(f"no characters in {character.REPO} (make one with `dst new`)")
    return found


def run(command: Sequence[str]) -> subprocess.CompletedProcess[str]:
    """Run COMMAND in the repository, without a shell."""
    return subprocess.run(command, cwd=character.REPO, check=False, text=True)  # noqa: S603 - fixed commands, no shell


def git_author() -> str:
    """Return git's configured user.name, or an empty string if git or the name is missing."""
    git = shutil.which("git")
    if git is None:
        return ""
    found = subprocess.run([git, "config", "user.name"], capture_output=True, text=True, check=False)  # noqa: S603 - fixed command, no shell
    return found.stdout.strip()


class Preview:
    """Whether a --dry-run is under way: commands then work on a scratch copy and don't build."""

    active = False


def build_one(root: Path) -> int:
    """Rebuild one character's art and return the exit status (0 during a dry run, which only says so)."""
    if Preview.active:
        print(f"(dry run: would rebuild {root.name}'s art)")
        return 0
    return character.run_each(build, [root])


# --------------------------------------------------------------------------- add-ons


def kind_and_preset(text: str) -> tuple[str, str]:
    """Return (kind, preset) for "pet" or "perk:damage"."""
    kind, _, preset = text.partition(":")
    if kind not in addons.kinds():
        raise ValueError(f"no add-on kind {kind!r}; choose from {addons.kinds()}")
    return kind, known_preset(kind, preset or addons.default_preset(kind))


def known_preset(kind: str, preset: str) -> str:
    """Return PRESET if the add-on KIND has it, or raise ValueError listing the choices."""
    if preset not in addons.presets(kind):
        raise ValueError(f"no {kind} preset {preset!r}; choose from {addons.presets(kind)}")
    return preset


def split_setting(pair: str) -> tuple[str, str]:
    """Split a `name=value` option into (name, value), or raise ValueError if it has no `=`."""
    name, equals, value = pair.partition("=")
    if not equals:
        raise ValueError(f"--set wants name=value, like --set multiplier=1.5 (got {pair!r})")
    return name, value


def parsed_settings(pairs: Sequence[str]) -> dict[str, str]:
    """Return {"name": "value"} for --set name=value options."""
    return dict(split_setting(pair) for pair in pairs)


def cmd_add(args: argparse.Namespace) -> int:
    """Add or refresh an add-on on a character, print what changed, and return 0."""
    root = character_root(args.character)
    preset = args.preset or addons.default_preset(args.kind)
    report = addons.add(root, args.kind, preset, force=args.force, settings=parsed_settings(args.set))
    print(f"{root.name}: added {args.kind} {preset}")
    say(report)
    return 0


def installed_presets(root: Path, kind: str) -> list[str]:
    """Return the presets of add-on KIND installed on the character."""
    return [preset for installed_kind, preset in addons.installed(root) if installed_kind == kind]


def preset_to_remove(root: Path, kind: str) -> str:
    """Return the preset of KIND to remove when none is named: the only one installed."""
    found = installed_presets(root, kind)
    if len(found) != 1:
        raise ValueError(f"name the {kind} to remove: {found or 'none installed'}")
    return found[0]


def cmd_remove(args: argparse.Namespace) -> int:
    """Remove an add-on from a character, print what changed, and return 0."""
    root = character_root(args.character)
    preset = args.preset or preset_to_remove(root, args.kind)
    report = addons.remove(root, args.kind, preset, force=args.force)
    print(f"{root.name}: removed {args.kind} {preset}")
    say(report)
    return 0


# --------------------------------------------------------------------------- new and rename


def fingerprints(folder: Path, *, wanted: bool) -> dict[str, str]:
    """Return a fingerprint of each file already in FOLDER, by path inside it (none if not WANTED)."""
    found = files_in(folder) if wanted else []
    return {path.relative_to(folder).as_posix(): file_hash(path) for path in found}


def file_hash(path: Path) -> str:
    """Return a fingerprint of PATH's bytes."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def override_note(root: Path, before: Mapping[str, str]) -> list[str]:
    """Return lines saying which of the files already there --override replaced, and how many it kept."""
    if not before:
        return []
    replaced = sorted(filter(partial(was_replaced, root, before), before))
    shown = ", ".join(replaced) or "none"
    return [
        f"--override replaced {len(replaced)} of your files ({shown}) and kept {len(before) - len(replaced)}"
    ]


def was_replaced(root: Path, before: Mapping[str, str], name: str) -> bool:
    """Return whether file NAME in ROOT now differs from the fingerprint it had BEFORE."""
    return file_hash(root / name) != before[name]


def author_for(args: argparse.Namespace) -> str:
    """Return the --author given, or git's user.name when none was given."""
    return git_author() if args.author is None else str(args.author)


def add_each(root: Path, chosen: Sequence[tuple[str, str]]) -> None:
    """Add each (kind, preset) add-on to the character and print what each did."""
    for kind, preset in chosen:
        say(addons.add(root, kind, preset))


# Settings `dst new` makes the character with, rather than changing them afterwards.
MADE_WITH = {"full_name", "name", "gender", "author", "voice"}
OLD_NAME_NOTE = (
    "note: in `dst new`, --name is now the short in-game name, as in `dst set`. "
    "Use --full-name for the full name; this time {name!r} is taken as the full name."
)


def new_names(args: argparse.Namespace) -> tuple[str, str | None]:
    """Return (full name, short name or None) from --full-name and --name.

    --name alone is read the old way, as the full name, with a note.
    """
    if args.full_name is not None:
        return args.full_name, args.name
    if args.name is not None:
        print(OLD_NAME_NOTE.format(name=args.name), file=sys.stderr)
        return args.name, None
    raise ValueError('give the full name, like --full-name "Brave Bea"')


def new_changes(args: argparse.Namespace, short_name: str | None) -> dict[str, str]:
    """Return the settings to apply after making the character, each checked already."""
    changes = settings_after_making(args) | repeated_lines(args) | short_name_change(short_name)
    check_values(changes)
    return changes


def settings_after_making(args: argparse.Namespace) -> dict[str, str]:
    """Return the given settings that `dst new` applies afterwards (not those it makes the character with)."""
    return {name: value for name, value in given_settings(args).items() if name not in MADE_WITH}


def short_name_change(short_name: str | None) -> dict[str, str]:
    """Return {"name": SHORT_NAME} to apply, or nothing when no short name was given."""
    return {"name": short_name} if short_name else {}


def check_values(changes: dict[str, str]) -> None:
    """Raise on a bad value, before anything is made."""
    for name, value in changes.items():
        edit.encoded(name, value)


def author_note(root: Path, args: argparse.Namespace) -> str:
    """Return the line telling where the new character's author came from and how to change it."""
    author = edit.current(root, "author")
    if args.author is not None:
        return f"author: {author}"
    found = f"{author} (from git's user.name)" if author else "none (git has no user.name)"
    return f"author: {found}; change it with `dst set {root.name} --author ...`"


def voice_note(root: Path, args: argparse.Namespace, gender: str) -> str:
    """Return the line telling which voice the new character has and how to change it."""
    voice = edit.current(root, "voice")
    if args.voice is not None:
        return f"voice: {voice}"
    return f"voice: {voice} (picked for {gender}); change it with `dst set {root.name} --voice ...`"


def made_summary(root: Path, args: argparse.Namespace, gender: str) -> list[str]:
    """Say what `dst new` made, and which choices it made for you."""
    return [
        "code: modinfo.lua, modmain.lua and scripts/, from common/templates/character",
        (
            "placeholder art: the template's body in exported/, and a drawn figure for the portraits "
            f"(tools/concept/{root.name}_figure.png)"
        ),
        "settings: character.json",
        author_note(root, args),
        voice_note(root, args, gender),
    ]


def cmd_new(args: argparse.Namespace) -> int:
    """Make a new character with its options and add-ons, and return the build status."""
    full_name, short_name = new_names(args)
    gender = edit.check_gender(args.gender or "NEUTRAL")
    chosen = [kind_and_preset(text) for text in args.with_addon]  # check before making anything
    changes = new_changes(args, short_name)
    choices = scaffold.Choices(
        gender=gender, author=author_for(args), voice=args.voice, override=args.override
    )
    before = fingerprints(character.REPO / args.character, wanted=args.override)
    root = scaffold.create(character.REPO, args.character, full_name, choices)
    print(f"Made {root.name} in {root}")
    say(override_note(root, before))
    say(made_summary(root, args, gender))
    say_set(root, changes)
    add_each(root, chosen)
    return finish(root, build_it=not args.no_build)


def say_set(root: Path, changes: dict[str, str]) -> None:
    """Apply CHANGES to a character just made, and say what they are."""
    if changes:
        edit.apply_set(root, changes)
        say(setting_lines(root, changes))


def finish(root: Path, *, build_it: bool) -> int:
    """Build ROOT (unless not asked to), and say what to do next."""
    failed = build_one(root) if build_it else 0
    print(f"Next steps for {root.name} (see them again with `dst next {root.name}`):")
    say(nextsteps.next_steps(root, built=build_it and not failed))
    return failed


def refresh_addons(root: Path) -> None:
    """Re-render every add-on, so they pick up a new name or id."""
    for kind, preset in addons.installed(root):
        say(addons.add(root, kind, preset))


def cmd_rename(args: argparse.Namespace) -> int:
    """Rename a character, refresh its add-ons and shared Lua, and return the build status."""
    root = rename.rename(character.REPO, args.old, args.new)
    print(f"Renamed {args.old} to {root.name}. Worlds saved with {args.old} won't carry over to {root.name}.")
    refresh_addons(root)
    lua_libs.write(root, character.config(root).get("lua", []))
    return finish(root, build_it=not args.no_build)


# --------------------------------------------------------------------------- set, items, art


def given_settings(args: argparse.Namespace) -> dict[str, str]:
    """Return the settings given as options on the command line, by name."""
    return {name: getattr(args, name) for name in edit.SETTINGS if getattr(args, name) is not None}


def refuse_both(both: bool, message: str) -> None:  # noqa: FBT001 - a condition, not an option
    """Raise ValueError with MESSAGE when BOTH is true."""
    if both:
        raise ValueError(message)


# Settings written one line at a time by a repeated option: setting -> (option, each line's prefix).
REPEATED = {"perks": ("perk", "*"), "bios": ("bio", "")}


def repeated_lines(args: argparse.Namespace) -> dict[str, str]:
    """Return the perk and bio lines from --perk and --bio options (or nothing)."""
    return {name: lines for name in REPEATED if (lines := repeated(args, name))}


def repeated(args: argparse.Namespace, name: str) -> str:
    """Return the lines of a repeated option (like --perk) as one text, each with its prefix.

    Raise ValueError if the long form (like --perks) is given as well.
    """
    option, prefix = REPEATED[name]
    given = getattr(args, option)
    refuse_both(
        bool(given) and getattr(args, name) is not None,
        f"use --{option} (once per line), not --{name} as well",
    )
    return "\n".join(f"{prefix}{line}" for line in given)


def bumped_version(args: argparse.Namespace) -> dict[str, str]:
    """Return {"version": new version} for --bump, or nothing without it.

    Raise ValueError if --version was given too.
    """
    if not args.bump:
        return {}
    if args.version is not None:
        raise ValueError("use --version or --bump, not both")
    return {"version": edit.bumped(edit.current(character_root(args.character), "version"), args.bump)}


def chosen_changes(args: argparse.Namespace) -> dict[str, str]:
    """Return the settings given on the command line (with --perk and --bump worked out)."""
    return given_settings(args) | repeated_lines(args) | bumped_version(args)


def shown(root: Path, name: str) -> str:
    """Return a setting's current text, or a note that its line can't be found."""
    try:
        return edit.value_of(root, name)
    except ValueError:
        return "(can't find its line: changed by hand?)"


def display(name: str, value: str) -> list[tuple[str, str]]:
    """Return (label, text) lines for a setting, labelled like its option (perks as --perk lines)."""
    return line_display(name, value) if name in REPEATED else labelled(name, value)


def line_display(name: str, value: str) -> list[tuple[str, str]]:
    """Return (label, text) lines for a setting written one line at a time, like perks."""
    option, prefix = REPEATED[name]
    return [(f"{option}:", line.removeprefix(prefix)) for line in value.split("\n")]


def labelled(name: str, value: str) -> list[tuple[str, str]]:
    """Return (label, text) lines for an ordinary setting, indenting any lines after the first."""
    first, *rest = value.split("\n")
    return [(f"{name.replace('_', '-')}:", first), *(("  ", line) for line in rest)]


def setting_lines(root: Path, names: Iterable[str]) -> list[str]:
    """Return the labelled display lines for the named settings of a character."""
    return [f"{label} {text}" for name in names for label, text in display(name, shown(root, name))]


def print_if(text: str) -> None:
    """Print TEXT unless it is empty."""
    if text:
        print(text)


def show_settings(root: Path) -> int:
    """Print every setting of a character and any placeholder note, and return 0."""
    print(f"{root.name} (change one with `dst set {root.name} --<setting> <value>`):")
    say(setting_lines(root, edit.SETTINGS))
    print_if(nextsteps.note(root))
    return 0


def one_line(name: str, value: str) -> str:
    """Return VALUE on one line, as `display` shows it (perk lines without their *)."""
    return " / ".join(text for _, text in display(name, value))


def change_lines(root: Path, before: dict[str, str]) -> list[str]:
    """Return "setting: old -> new" for each setting changed (or "(unchanged)")."""
    return [change_line(name, old, shown(root, name)) for name, old in before.items()]


def change_line(name: str, old: str, new: str) -> str:
    """Return "label: old -> new" for one setting, or "label: value (unchanged)"."""
    label = display(name, new)[0][0]
    if old == new:
        return f"{label} {one_line(name, new)} (unchanged)"
    return f"{label} {one_line(name, old)} -> {one_line(name, new)}"


def changed_lines(paths: Sequence[str]) -> list[str]:
    """Return a "(changed path)" line for each path, or "(nothing to change)"."""
    return [f"(changed {path})" for path in paths] or ["(nothing to change)"]


def follow_up(root: Path, result: edit.Result) -> int:
    """Refresh add-ons and rebuild, if the change needs it."""
    say(changed_lines(result.changed))
    if result.refresh_addons:
        refresh_addons(root)
    return build_one(root) if result.rebuild else 0


def cmd_set(args: argparse.Namespace) -> int:
    """Apply the setting options to a character and return the build status.

    With no options, show the settings instead.
    """
    root = character_root(args.character)
    changes = chosen_changes(args)
    if not changes:
        return show_settings(root)
    before = {name: shown(root, name) for name in changes}
    result = edit.apply_set(root, changes)
    say(change_lines(root, before))
    return follow_up(root, result)


def items_after(root: Path, args: argparse.Namespace) -> list[str]:
    """Apply any --add and --remove items and return the character's starting items."""
    if args.add or args.remove:
        return edit.change_items(root, args.add, args.remove)
    return edit.starting_items(root)


def cmd_items(args: argparse.Namespace) -> int:
    """Print a character's starting items (after any changes) and return 0."""
    root = character_root(args.character)
    items = items_after(root, args)
    print(f"{root.name} starts with: {', '.join(items) or 'nothing'} (plus any add-ons' items)")
    return 0


def cmd_sheet(args: argparse.Namespace) -> int:
    """Set up editable pages for the standard rig or an existing character."""
    if args.character:
        root = character_root(args.character)
        destination = character.local(root, sheets.FOLDER)
        sheets.template(root, character.config(root), destination)
        print(f"Edit PNGs in {destination}, then run dst build {root.name}.")
    else:
        destination = Path.cwd() / "sheets"
        sheets.starter(destination)
        print(
            f"Edit PNGs in {destination}, then copy the sheets folder into your new character's tools folder."
        )
    print("Use guides/ for reference. Keep the canvas sizes and transparent backgrounds.")
    return 0


def cmd_slice(args: argparse.Namespace) -> int:
    """Cut a concept picture into editable pieces, print where to review them, and return 0."""
    root = character_root(args.character)
    out = slice_concept.export(root, args.painting, args.layout)
    print(f"Review {root.name}/{out.name}/preview.png and adjust layout.json to refine the cuts.")
    return 0


def cmd_art(args: argparse.Namespace) -> int:
    """Use new pictures for a character, print what was set, rebuild its art and return the build status."""
    root = character_root(args.character)
    pictures = art.Pictures(args.painting, args.ghost, cutout=args.cutout, head_box=args.head_box)
    say(f"set {name}" for name in art.set_pictures(root, pictures))
    return build_one(root)


# --------------------------------------------------------------------------- list, build, verify, install


def describe_character(root: Path) -> str:
    """Return a character's line in `dst list`: version, add-ons, and anything still placeholder."""
    parts = [f"v{shown(root, 'version')}", addon_text(root), *placeholder_text(root)]
    return f"{root.name} ({'; '.join(parts)})"


def addon_text(root: Path) -> str:
    """Return the installed add-ons of a character as text, or "no add-ons"."""
    return (
        ", ".join(addon_label(root, kind, preset) for kind, preset in addons.installed(root)) or "no add-ons"
    )


def addon_label(root: Path, kind: str, preset: str) -> str:
    """Return "kind preset", with which art an item uses, like "item bow (own art)"."""
    return f"{kind} {preset}" + (f" ({item_art.art_state(root, preset)})" if kind == "item" else "")


def placeholder_text(root: Path) -> list[str]:
    """Return a "placeholder: ..." entry listing what is still placeholder, or nothing."""
    found = nextsteps.placeholders(root)
    return [f"placeholder: {', '.join(found)}"] if found else []


def describe_settings(kind: str, preset: str) -> str:
    """Return the indented `--set` lines for an add-on preset's settings."""
    known = addons.manifest(kind, preset).get("settings", {})
    return "".join(
        f"\n      --set {name}={item.get('default')}: {item.get('help', '')}" for name, item in known.items()
    )


def describe_addon(kind: str, preset: str) -> str:
    """Return an add-on preset's line in `dst list`: its description and settings."""
    description = addons.manifest(kind, preset).get("description", "")
    return f"{kind} {preset}: {description}{describe_settings(kind, preset)}"


def all_addons() -> list[str]:
    """Return the description of every add-on preset of every kind."""
    return [describe_addon(kind, preset) for kind in addons.kinds() for preset in addons.presets(kind)]


def listed_character(root: Path) -> str:
    """Return a character's line in `dst list`, or what's wrong with it (one bad folder can't stop it)."""
    try:
        return describe_character(root)
    except (ValueError, OSError) as error:
        return f"{root.name} (can't read it: {error})"


def cmd_list(_args: argparse.Namespace) -> int:
    """Print the characters, add-ons and shared Lua libraries, and return 0."""
    print("Characters:")
    say(listed_character(root) for root in character.all_roots())
    print(f"Add-ons ({DST} add <kind> <character> [preset]):")
    say(all_addons())
    print(f"Shared Lua libraries: {', '.join(lua_libs.available())}")
    return 0


def cmd_build(args: argparse.Namespace) -> int:
    """Build the chosen characters and return 1 if any failed, else 0."""
    return character.run_each(build, chosen_roots(args))


def verified(root: Path, settings: character.Settings) -> str:
    """verify_all, plus a note (never a failure) on what's still placeholder."""
    found = verify_all(root, settings)
    placeholder = nextsteps.note(root)
    return f"{found}; {placeholder}" if placeholder else found


def cmd_verify(args: argparse.Namespace) -> int:
    """Verify the chosen characters and return 1 if any failed, else 0."""
    return character.run_each(verified, chosen_roots(args))


def cmd_next(args: argparse.Namespace) -> int:
    """Print what is still placeholder in a character and what to do next, and return 0."""
    root = character_root(args.character)
    print(f"Next steps for {root.name}:")
    say(nextsteps.next_steps(root, built=is_built(root)))
    return 0


def is_built(root: Path) -> bool:
    """Return whether the character's art is built and up to date (without checking every frame)."""
    try:
        return not build_problems(root, character.config(root))
    except (ValueError, OSError):
        return False


def bash() -> str:
    """Return the path to bash, or raise ValueError if it isn't installed."""
    found = shutil.which("bash")
    if found is None:
        raise ValueError("bash not found: on Windows, install Git for Windows and use Git Bash")
    return found


def cmd_install(args: argparse.Namespace) -> int:
    """Run install.sh (for one character if named) with any extra options, and return its exit status."""
    selected = ["--character", args.character] if args.character else []
    return run([bash(), str(character.REPO / "install.sh"), *selected, *args.options]).returncode


# --------------------------------------------------------------------------- doctor


def has_module(name: str) -> bool:
    """Return whether the Python module NAME can be imported."""
    return importlib.util.find_spec(name) is not None


def has_uv() -> bool:
    """Whether uv is available: running this (uv run sets UV), on PATH, or installed for Python."""
    return "UV" in os.environ or shutil.which("uv") is not None or has_module("uv")


def toolchain_checks() -> Iterator[Check]:
    """Yield a (passed, text) check for Python, uv, each package, bash and the nameplate font."""
    yield sys.version_info >= MIN_PYTHON, f"Python {sys.version.split()[0]} (3.10 or newer)"
    yield has_uv(), f"uv, to install the packages below ({SETUP})"
    for module, package in PACKAGES:
        yield has_module(module), f"{package} (python -m uv sync)"
    yield shutil.which("bash") is not None, "bash, for install.sh (Git Bash on Windows)"
    yield True, font_note(scaffold.find_font())


def font_note(font: str | None) -> str:
    """Describe the nameplate font. Not having one is fine, so it's never a problem."""
    if font is None:
        return "no bold font found: new nameplates are drawn plainly (optional)"
    return f"a bold font for nameplates: {font}"


def character_check(root: Path) -> Check:
    """Return whether everything about the character checks out, and what was found."""
    try:
        return True, f"{root.name}: {verified(root, character.config(root))}"
    except (ValueError, OSError) as exc:
        return False, f"{root.name}: {exc}"


def status(passed: bool) -> str:  # noqa: FBT001 - a check's result, not an option
    """Return "ok" for a passed check and "PROBLEM" for a failed one."""
    return OK if passed else PROBLEM


def show(checks: Sequence[Check]) -> int:
    """Print each check, and return 0 if they all passed, else 1."""
    for passed, text in checks:
        print(f"  [{status(passed)}] {text}")
    return int(not all(passed for passed, _ in checks))


def cmd_doctor(_args: argparse.Namespace) -> int:
    """Check the setup and every character, print the results, and return 1 if any is a problem."""
    return show([*toolchain_checks(), *(character_check(root) for root in character.all_roots())])


# --------------------------------------------------------------------------- dry run

SHOWN_PER_KIND = 8


def dry_run_names(args: argparse.Namespace) -> list[str]:
    """Return the character folders a command works on: copied for a dry run."""
    return [check_plain_name(name) for name in given_names(args)]


def given_names(args: argparse.Namespace) -> list[str]:
    """Return the character names given on the command line (character, old or new)."""
    return list(filter(None, (getattr(args, key, None) for key in ("character", "old", "new"))))


def check_plain_name(name: str) -> str:
    """Return NAME, or raise ValueError if it is a path rather than a folder name."""
    if Path(name).name != name:
        raise ValueError(f"--dry-run needs a character's folder name, not a path ({name!r})")
    return name


def tree(repo: Path, names: Sequence[str]) -> dict[str, bytes]:
    """Return every file in REPO's NAMES folders, by path (like brave_bea/modmain.lua)."""
    return {
        path.relative_to(repo).as_posix(): path.read_bytes()
        for name in names
        for path in files_in(repo / name)
    }


def files_in(folder: Path) -> list[Path]:
    """Return every file under FOLDER, however deep."""
    return [path for path in folder.rglob("*") if path.is_file()]


@contextlib.contextmanager
def scratch_repository(names: Sequence[str]) -> Iterator[Path]:
    """Point dst at a scratch copy of NAMES (and install.sh), and don't build, until the end."""
    real = character.REPO
    with tempfile.TemporaryDirectory(prefix="dst-dry-run-") as scratch:
        repo = Path(scratch)
        shutil.copyfile(real / "install.sh", repo / "install.sh")
        for name in names:
            copy_folder(real / name, repo / name)
        character.REPO, Preview.active = repo, True
        try:
            yield repo
        finally:
            character.REPO, Preview.active = real, False


def copy_folder(source: Path, target: Path) -> None:
    """Copy the SOURCE folder to TARGET if it exists, and do nothing if it doesn't."""
    if source.is_dir():
        shutil.copytree(source, target)


def listed(kind: str, paths: Sequence[str]) -> list[str]:
    """Return a "would KIND n: paths" line (long lists cut short), or nothing for no paths."""
    shown_paths = ", ".join(paths[:SHOWN_PER_KIND])
    more = f" and {len(paths) - SHOWN_PER_KIND} more" if len(paths) > SHOWN_PER_KIND else ""
    return [f"would {kind} {len(paths)}: {shown_paths}{more}"] if paths else []


def differences(before: dict[str, bytes], after: dict[str, bytes]) -> list[str]:
    """Return lines describing the files added, changed and removed between two trees.

    Return "would change nothing" when they match.
    """
    found = [
        *listed("add", sorted(after.keys() - before.keys())),
        *listed("change", changed_paths(before, after)),
        *listed("remove", sorted(before.keys() - after.keys())),
    ]
    return found or ["would change nothing"]


def changed_paths(before: dict[str, bytes], after: dict[str, bytes]) -> list[str]:
    """Return the sorted paths present in both trees whose contents differ."""
    return [path for path in sorted(before.keys() & after.keys()) if before[path] != after[path]]


def preview(args: argparse.Namespace) -> int:
    """Run the command on a scratch copy, then say what it would change. Nothing real changes."""
    names = dry_run_names(args)
    print("Dry run: nothing will be changed. The command would say:")
    before = tree(character.REPO, names)
    with scratch_repository(names) as repo:
        code = int(args.run(args))
        after = tree(repo, names)
    print("In the repository, it:")
    say(renaming_note(args) + differences(as_renamed(before, args), after))
    return code


def renaming(args: argparse.Namespace) -> tuple[str, str] | None:
    """Return (old, new) names when the command is a rename, else None."""
    return (args.old, args.new) if args.command == "rename" else None


def renaming_note(args: argparse.Namespace) -> list[str]:
    """Return a line saying a rename would happen, or nothing for other commands."""
    names = renaming(args)
    return (
        [f"would rename {names[0]}/ to {names[1]}/ (its files are listed under the new name)"]
        if names
        else []
    )


def as_renamed(files: dict[str, bytes], args: argparse.Namespace) -> dict[str, bytes]:
    """Return FILES as a rename would name them, so only real changes show (not every file)."""
    names = renaming(args)
    if names is None:
        return files
    return {rename.renamed_path(path, *names): data for path, data in files.items()}


# --------------------------------------------------------------------------- check

QUALITY_GATES = (
    ("formatting", ["-m", "ruff", "format", "--check", "."]),
    ("linting", ["-m", "ruff", "check", "."]),
    ("types", ["-m", "mypy"]),
    ("tests", ["-m", "unittest", "discover", "--start-directory", "tests"]),
)


def gate(name: str, arguments: Sequence[str]) -> Check:
    """Run one quality gate with this Python, print its name first, and return (passed, name)."""
    print(f"--- {name}", flush=True)
    return run([sys.executable, *arguments]).returncode == 0, name


def cmd_check(_args: argparse.Namespace) -> int:
    """Run every quality gate, even after one fails, then summarize."""
    results = [gate(name, arguments) for name, arguments in QUALITY_GATES]
    print("--- summary")
    return show(results)


# --------------------------------------------------------------------------- arguments


def add_setting_options(parser: argparse.ArgumentParser) -> None:
    """Add an option for every setting `dst set` changes (and --perk, once per perk line)."""
    for name, setting in edit.SETTINGS.items():
        shown_help = argparse.SUPPRESS if name in REPEATED else setting.help  # --perk and --bio write them
        parser.add_argument(f"--{name.replace('_', '-')}", dest=name, help=shown_help)
    parser.add_argument(
        "--perk", action="append", default=[], help="a perk line for the select screen (repeat for more)"
    )
    parser.add_argument(
        "--bio",
        action="append",
        default=[],
        help=f'a lobby bio entry, like "Favorite Color: Green" (repeat for more, up to {edit.MAX_BIOS})',
    )


def add_dry_run(parser: argparse.ArgumentParser) -> None:
    """Add the `--dry-run` option to PARSER."""
    parser.add_argument("--dry-run", action="store_true", help="show what would change, and change nothing")


def setup_new(new: argparse.ArgumentParser) -> None:
    """Add the arguments of `dst new` and make it run `cmd_new`."""
    new.add_argument("character", help="folder name, like brave_bea: lowercase letters, digits and _")
    add_setting_options(new)
    new.add_argument(
        "--with",
        dest="with_addon",
        action="append",
        default=[],
        metavar="KIND[:PRESET]",
        help="add an add-on too, like --with pet or --with perk:damage (repeat for more)",
    )
    new.add_argument("--no-build", action="store_true", help="don't build the art yet")
    new.add_argument(
        "--override",
        action="store_true",
        help="write the character into a folder that already exists: files of the same name are "
        "replaced, your other files are kept",
    )
    add_dry_run(new)
    new.set_defaults(run=cmd_new)


def add_addon_arguments(parser: argparse.ArgumentParser) -> None:
    """Add the arguments `add` and `remove` share: kind, character, preset and --force."""
    parser.add_argument("kind", choices=addons.kinds(), help="kind of add-on")
    parser.add_argument("character", help="character folder name")
    parser.add_argument("preset", nargs="?", help="which one, if the kind has more than one (see: list)")
    parser.add_argument("--force", action="store_true", help="also replace or delete files you changed")


def setup_add(add: argparse.ArgumentParser) -> None:
    """Add the arguments of `dst add` and make it run `cmd_add`."""
    add_addon_arguments(add)
    add.add_argument(
        "--set", action="append", default=[], metavar="NAME=VALUE", help="an add-on setting (see: list)"
    )
    add_dry_run(add)
    add.set_defaults(run=cmd_add)


def setup_remove(remove: argparse.ArgumentParser) -> None:
    """Add the arguments of `dst remove` and make it run `cmd_remove`."""
    add_addon_arguments(remove)
    add_dry_run(remove)
    remove.set_defaults(run=cmd_remove)


def setup_set(parser: argparse.ArgumentParser) -> None:
    """Add the arguments of `dst set` and make it run `cmd_set`."""
    parser.add_argument("character", help="character folder name (with no options: show the settings)")
    add_setting_options(parser)
    parser.add_argument("--bump", choices=edit.PARTS, help="count the version up")
    add_dry_run(parser)
    parser.set_defaults(run=cmd_set)


def setup_items(parser: argparse.ArgumentParser) -> None:
    """Add the arguments of `dst items` and make it run `cmd_items`."""
    parser.add_argument("character", help="character folder name (with no options: list the items)")
    parser.add_argument(
        "--add", action="append", default=[], metavar="ITEM", help="like flint (repeat for more)"
    )
    parser.add_argument("--remove", action="append", default=[], metavar="ITEM", help="take one away")
    add_dry_run(parser)
    parser.set_defaults(run=cmd_items)


def setup_sheet(parser: argparse.ArgumentParser) -> None:
    """Allow a standalone starter pack or an existing mod."""
    parser.add_argument(
        "character", nargs="?", help="character to export, or omit to make a standalone sheets folder"
    )
    parser.set_defaults(run=cmd_sheet)


def setup_slice(parser: argparse.ArgumentParser) -> None:
    """Add the arguments of `dst slice` and make it run `cmd_slice`."""
    parser.add_argument("character", help="character folder name")
    parser.add_argument("--painting", type=Path, help="use this picture instead of <id>-concept.png or .jpg")
    parser.add_argument("--layout", type=Path, help="reuse or edit polygons from a previous layout.json")
    add_dry_run(parser)
    parser.set_defaults(run=cmd_slice)


def setup_art(parser: argparse.ArgumentParser) -> None:
    """Add the arguments of `dst art` and make it run `cmd_art`."""
    parser.add_argument("character", help="character folder name")
    parser.add_argument("--painting", type=Path, help="the full-body picture the portraits are made from")
    parser.add_argument(
        "--cutout", action="store_true", help="the painting has a background: cut the figure out"
    )
    parser.add_argument("--ghost", type=Path, help="the ghost picture")
    parser.add_argument("--head-box", help="the face for the icons: auto, or LEFT,TOP,RIGHT,BOTTOM")
    add_dry_run(parser)
    parser.set_defaults(run=cmd_art)


def setup_rename(parser: argparse.ArgumentParser) -> None:
    """Add the arguments of `dst rename` and make it run `cmd_rename`."""
    parser.add_argument("old", help="the character's folder name now")
    parser.add_argument("new", help="the new folder name")
    parser.add_argument("--no-build", action="store_true", help="don't rebuild the art yet")
    add_dry_run(parser)
    parser.set_defaults(run=cmd_rename)


def setup_install(install: argparse.ArgumentParser) -> None:
    """Add the arguments of `dst install` and make it run `cmd_install`."""
    install.add_argument("character", nargs="?", help="just this character")
    install.set_defaults(run=cmd_install)


def setup_target(run_command: Callable[[argparse.Namespace], int]) -> Setup:
    """Return a setup function for a command that takes a character or --all and runs RUN_COMMAND."""

    def setup(parser: argparse.ArgumentParser) -> None:
        parser.add_argument("character", nargs="?", help="character folder name, or a path to a mod")
        parser.add_argument("--all", action="store_true", help="every character")
        parser.set_defaults(run=run_command)

    return setup


def setup_next(parser: argparse.ArgumentParser) -> None:
    """Add the arguments of `dst next` and make it run `cmd_next`."""
    parser.add_argument("character", help="character folder name")
    parser.set_defaults(run=cmd_next)


def cmd_speech(args: argparse.Namespace) -> int:
    """Print how much a character says in its own words (compared with the game, if given), and return 0."""
    root = character_root(args.character)
    game = Path(args.game_dir) if args.game_dir else None
    refuse_both(
        args.missing and game is None, "--missing needs --game-dir: it lists Wilson's lines from the game"
    )
    print("\n".join(speech.report(root, game, missing=args.missing)))
    return 0


def setup_speech(parser: argparse.ArgumentParser) -> None:
    """Add the arguments of `dst speech` and make it run `cmd_speech`."""
    parser.add_argument("character", help="character folder name")
    parser.add_argument(
        "--game-dir",
        help="the game's folder (the one with data/ in it), to compare with Wilson's lines; "
        'like "C:/Program Files (x86)/Steam/steamapps/common/Don\'t Starve Together"',
    )
    parser.add_argument(
        "--missing",
        action="store_true",
        help="list every line of Wilson's it doesn't have (needs --game-dir)",
    )
    parser.set_defaults(run=cmd_speech)


def setup_plain(run_command: Callable[[argparse.Namespace], int]) -> Setup:
    """Return a setup function for a command with no arguments that runs RUN_COMMAND."""

    def setup(parser: argparse.ArgumentParser) -> None:
        parser.set_defaults(run=run_command)

    return setup


INSTALL_HELP = "install into the game (runs install.sh; other options go to it: see ./install.sh --help)"
COMMANDS: tuple[tuple[str, str, Setup], ...] = (
    ("new", "start a new character", setup_new),
    ("add", "add an add-on: a pet, a perk or an item (run again to refresh it)", setup_add),
    ("remove", "remove an add-on", setup_remove),
    ("set", "change names, story, stats, speed, voice, gender, author or version", setup_set),
    ("items", "list, add or remove starting items", setup_items),
    ("art", "use new pictures for the portraits and icons", setup_art),
    ("sheet", "make editable PNG sheets and labeled guides for the character build", setup_sheet),
    ("slice", "extract editable front-view pieces from a single character concept", setup_slice),
    ("rename", "rename a character (folder, files and code)", setup_rename),
    ("next", "what's still placeholder in a character, and what to do next", setup_next),
    (
        "speech",
        "how much a character says in its own words, and which add-on lines are defaults",
        setup_speech,
    ),
    ("list", "characters, add-ons and shared libraries", setup_plain(cmd_list)),
    ("build", "build art and copy shared Lua", setup_target(cmd_build)),
    ("verify", "check a character is complete and nothing is out of date", setup_target(cmd_verify)),
    (
        "install",
        INSTALL_HELP,
        setup_install,
    ),
    ("doctor", "check your setup and every character", setup_plain(cmd_doctor)),
    ("check", "check formatting, linting and types, and run the tests", setup_plain(cmd_check)),
)


def parser() -> argparse.ArgumentParser:
    """Build the argument parser with every `dst` command."""
    main_parser = argparse.ArgumentParser(
        prog="dst", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = main_parser.add_subparsers(dest="command", required=True)
    for name, text, setup in COMMANDS:
        setup(commands.add_parser(name, help=text, description=text, epilog=guide_line(name)))
    return main_parser


# The guide that explains each command.
COMMAND_GUIDES = {
    "new": "start",
    "set": "start",
    "rename": "start",
    "next": "start",
    "doctor": "start",
    "add": "code",
    "remove": "code",
    "items": "code",
    "speech": "code",
    "list": "code",
    "art": "art",
    "sheet": "art",
    "slice": "art",
    "build": "art",
    "verify": "test",
    "install": "test",
}


def guide_line(command: str) -> str | None:
    """Return the "Guide: ..." line for a command, or None if it has no guide."""
    guide = COMMAND_GUIDES.get(command)
    return f"Guide: {nextsteps.GUIDES[guide]}" if guide else None


def parse(argv: Sequence[str] | None) -> argparse.Namespace:
    """Parse ARGV. Options after `install` (and its character) go to install.sh; the rest refuse them."""
    words = list(sys.argv[1:] if argv is None else argv)
    if words[:1] == ["install"]:
        return parse_install(words[1:])
    args = parser().parse_args(words)
    args.options = []
    return args


def leading_name(words: list[str]) -> list[str]:
    """Return [the first word] when it's a name, not an option."""
    return words[:1] if words and not words[0].startswith("-") else []


def parse_install(words: list[str]) -> argparse.Namespace:
    """Take the character only from right after `install`, so `--game-dir PATH` keeps its PATH."""
    named = leading_name(words)
    options = words[len(named) :]
    wants_help = ["--help"] if {"-h", "--help"} & set(options) else []
    args = parser().parse_args(["install", *named, *wants_help])
    args.options = options
    return args


def tolerate_unprintable() -> None:
    """Print characters the console can't show (like ★ in a name) as escapes, not crash."""
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(errors="backslashreplace")


def main(argv: Sequence[str] | None = None) -> int:
    """Run `dst` with ARGV (or the command line) and return its exit status.

    A bad name or option prints a message and returns 2.
    """
    tolerate_unprintable()
    args = parse(argv)
    try:
        return preview(args) if getattr(args, "dry_run", False) else int(args.run(args))
    except (ValueError, OSError) as exc:
        print(f"dst {args.command}: {exc}", file=sys.stderr)
        print(f"  (help: dst {args.command} --help{guide_suffix(args.command)})", file=sys.stderr)
        return UNUSABLE


def guide_suffix(command: str) -> str:
    """Return "; guide: ..." to add to a help hint, or an empty string if the command has no guide."""
    line = guide_line(command)
    return f"; {line.lower()}" if line else ""


if __name__ == "__main__":
    raise SystemExit(main())
