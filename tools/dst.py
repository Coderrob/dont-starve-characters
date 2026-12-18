"""dst: make and manage Don't Starve Together characters in this repository.

    dst new brave_bea --name "Brave Bea" [--gender FEMALE] [--with pet] [--with perk:damage]
    dst add pet brave_bea                  (add or refresh an add-on; see `dst list`)
    dst add perk brave_bea damage --set multiplier=1.5
    dst remove pet brave_bea
    dst set brave_bea --health 200 --speed 1.25 --name Bea --title "The Fearless"
    dst items brave_bea --add flint --remove torch
    dst art brave_bea --painting bea.png --cutout --head-box auto
    dst rename brave_bea fearless_bea
    dst list
    dst build brave_bea | --all
    dst verify brave_bea | --all
    dst install brave_bea [--dry-run ...]   (other options go to install.sh)
    dst doctor
    dst check                              (formatting, linting, types and tests)

Here `dst` stands for `python -m uv run tools/dst.py` (run `python -m uv sync` once first).
It works on the repository it lives in, from any folder. Add --help after a command for its
options; for install.sh's own options, run `./install.sh --help`.

Exit status: 0 when it worked; 1 when a character failed to build or verify, a check
failed, or doctor found a problem; 2 when the command couldn't run (a bad name or option,
an unknown add-on, a hand-edited line). install passes on install.sh's own status.
"""

import argparse
import importlib.util
import io
import os
import shutil
import subprocess
import sys
from collections.abc import Callable, Iterable, Iterator, Sequence
from pathlib import Path

import addons
import art
import character
import edit
import lua_libs
import rename
import scaffold
from build import build
from verify import verify_all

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
    for line in lines:
        print(f"  {line}")


def character_root(name: str) -> Path:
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
    found = character.all_roots()
    if not found:
        raise ValueError(f"no characters in {character.REPO} (make one with `dst new`)")
    return found


def run(command: Sequence[str]) -> subprocess.CompletedProcess[str]:
    """Run COMMAND in the repository, without a shell."""
    return subprocess.run(command, cwd=character.REPO, check=False, text=True)  # noqa: S603 - fixed commands, no shell


def git_author() -> str:
    git = shutil.which("git")
    if git is None:
        return ""
    found = subprocess.run([git, "config", "user.name"], capture_output=True, text=True, check=False)  # noqa: S603 - fixed command, no shell
    return found.stdout.strip()


def build_one(root: Path) -> int:
    return character.run_each(build, [root])


# --------------------------------------------------------------------------- add-ons


def kind_and_preset(text: str) -> tuple[str, str]:
    """Return (kind, preset) for "pet" or "perk:damage"."""
    kind, _, preset = text.partition(":")
    if kind not in addons.kinds():
        raise ValueError(f"no add-on kind {kind!r}; choose from {addons.kinds()}")
    return kind, known_preset(kind, preset or addons.default_preset(kind))


def known_preset(kind: str, preset: str) -> str:
    if preset not in addons.presets(kind):
        raise ValueError(f"no {kind} preset {preset!r}; choose from {addons.presets(kind)}")
    return preset


def split_setting(pair: str) -> tuple[str, str]:
    name, equals, value = pair.partition("=")
    if not equals:
        raise ValueError(f"--set wants name=value, like --set multiplier=1.5 (got {pair!r})")
    return name, value


def parsed_settings(pairs: Sequence[str]) -> dict[str, str]:
    """Return {"name": "value"} for --set name=value options."""
    return dict(split_setting(pair) for pair in pairs)


def cmd_add(args: argparse.Namespace) -> int:
    root = character_root(args.character)
    preset = args.preset or addons.default_preset(args.kind)
    report = addons.add(root, args.kind, preset, force=args.force, settings=parsed_settings(args.set))
    print(f"{root.name}: added {args.kind} {preset}")
    say(report)
    return 0


def installed_presets(root: Path, kind: str) -> list[str]:
    return [preset for installed_kind, preset in addons.installed(root) if installed_kind == kind]


def preset_to_remove(root: Path, kind: str) -> str:
    """Return the preset of KIND to remove when none is named: the only one installed."""
    found = installed_presets(root, kind)
    if len(found) != 1:
        raise ValueError(f"name the {kind} to remove: {found or 'none installed'}")
    return found[0]


def cmd_remove(args: argparse.Namespace) -> int:
    root = character_root(args.character)
    preset = args.preset or preset_to_remove(root, args.kind)
    report = addons.remove(root, args.kind, preset, force=args.force)
    print(f"{root.name}: removed {args.kind} {preset}")
    say(report)
    return 0


# --------------------------------------------------------------------------- new and rename


def author_for(args: argparse.Namespace) -> str:
    return git_author() if args.author is None else str(args.author)


def add_each(root: Path, chosen: Sequence[tuple[str, str]]) -> None:
    for kind, preset in chosen:
        say(addons.add(root, kind, preset))


def cmd_new(args: argparse.Namespace) -> int:
    chosen = [kind_and_preset(text) for text in args.with_addon]  # check before making anything
    root = scaffold.create(
        character.REPO, args.character, args.name, gender=args.gender, author=author_for(args)
    )
    print(f"Made {root.name} in {root}")
    add_each(root, chosen)
    return finish(root, build_it=not args.no_build)


def finish(root: Path, *, build_it: bool) -> int:
    """Build ROOT (unless not asked to), and say what to do next."""
    if not build_it:
        print(f"Next: {DST} build {root.name}")
        return 0
    failed = build_one(root)
    print(f"Next: {DST} install {root.name}, then see docs/3-write-the-code.md")
    return failed


def refresh_addons(root: Path) -> None:
    """Re-render every add-on, so they pick up a new name or id."""
    for kind, preset in addons.installed(root):
        say(addons.add(root, kind, preset))


def cmd_rename(args: argparse.Namespace) -> int:
    root = rename.rename(character.REPO, args.old, args.new)
    print(f"Renamed {args.old} to {root.name}. Worlds saved with {args.old} won't carry over to {root.name}.")
    refresh_addons(root)
    lua_libs.write(root, character.config(root).get("lua", []))
    return finish(root, build_it=not args.no_build)


# --------------------------------------------------------------------------- set, items, art


def given_settings(args: argparse.Namespace) -> dict[str, str]:
    return {name: getattr(args, name) for name in edit.SETTINGS if getattr(args, name) is not None}


def refuse_both(both: bool, message: str) -> None:  # noqa: FBT001 - a condition, not an option
    if both:
        raise ValueError(message)


def perk_lines(args: argparse.Namespace) -> dict[str, str]:
    """Return the select screen's perk lines from --perk options (or nothing)."""
    if not args.perk:
        return {}
    refuse_both(args.perks is not None, "use --perk (once per line), not --perks as well")
    return {"perks": "\n".join(f"*{perk}" for perk in args.perk)}


def bumped_version(args: argparse.Namespace) -> dict[str, str]:
    if not args.bump:
        return {}
    if args.version is not None:
        raise ValueError("use --version or --bump, not both")
    return {"version": edit.bumped(edit.current(character_root(args.character), "version"), args.bump)}


def chosen_changes(args: argparse.Namespace) -> dict[str, str]:
    """Return the settings given on the command line (with --perk and --bump worked out)."""
    return given_settings(args) | perk_lines(args) | bumped_version(args)


def shown(root: Path, name: str) -> str:
    try:
        return addons.unescape_lua(edit.current(root, name))
    except ValueError:
        return "(can't find its line: changed by hand?)"


def show_settings(root: Path) -> int:
    say(f"{name}: {shown(root, name)}" for name in edit.SETTINGS)
    return 0


def changed_lines(paths: Sequence[str]) -> list[str]:
    return [f"changed {path}" for path in paths] or ["nothing to change"]


def follow_up(root: Path, result: edit.Result) -> int:
    """Refresh add-ons and rebuild, if the change needs it."""
    say(changed_lines(result.changed))
    if result.refresh_addons:
        refresh_addons(root)
    return build_one(root) if result.rebuild else 0


def cmd_set(args: argparse.Namespace) -> int:
    root = character_root(args.character)
    changes = chosen_changes(args)
    if not changes:
        return show_settings(root)
    return follow_up(root, edit.apply_set(root, changes))


def items_after(root: Path, args: argparse.Namespace) -> list[str]:
    if args.add or args.remove:
        return edit.change_items(root, args.add, args.remove)
    return edit.starting_items(root)


def cmd_items(args: argparse.Namespace) -> int:
    root = character_root(args.character)
    items = items_after(root, args)
    print(f"{root.name} starts with: {', '.join(items) or 'nothing'} (plus any add-ons' items)")
    return 0


def cmd_art(args: argparse.Namespace) -> int:
    root = character_root(args.character)
    pictures = art.Pictures(args.painting, args.ghost, cutout=args.cutout, head_box=args.head_box)
    say(f"set {name}" for name in art.set_pictures(root, pictures))
    return build_one(root)


# --------------------------------------------------------------------------- list, build, verify, install


def describe_character(root: Path) -> str:
    extras = ", ".join(f"{kind} {preset}" for kind, preset in addons.installed(root))
    return f"{root.name} ({extras or 'no add-ons'})"


def describe_settings(kind: str, preset: str) -> str:
    known = addons.manifest(kind, preset).get("settings", {})
    return "".join(
        f"\n      --set {name}={item.get('default')}: {item.get('help', '')}" for name, item in known.items()
    )


def describe_addon(kind: str, preset: str) -> str:
    description = addons.manifest(kind, preset).get("description", "")
    return f"{kind} {preset}: {description}{describe_settings(kind, preset)}"


def all_addons() -> list[str]:
    return [describe_addon(kind, preset) for kind in addons.kinds() for preset in addons.presets(kind)]


def cmd_list(_args: argparse.Namespace) -> int:
    print("Characters:")
    say(describe_character(root) for root in character.all_roots())
    print(f"Add-ons ({DST} add <kind> <character> [preset]):")
    say(all_addons())
    print(f"Shared Lua libraries: {', '.join(lua_libs.available())}")
    return 0


def cmd_build(args: argparse.Namespace) -> int:
    return character.run_each(build, chosen_roots(args))


def cmd_verify(args: argparse.Namespace) -> int:
    return character.run_each(verify_all, chosen_roots(args))


def bash() -> str:
    found = shutil.which("bash")
    if found is None:
        raise ValueError("bash not found: on Windows, install Git for Windows and use Git Bash")
    return found


def cmd_install(args: argparse.Namespace) -> int:
    selected = ["--character", args.character] if args.character else []
    return run([bash(), str(character.REPO / "install.sh"), *selected, *args.options]).returncode


# --------------------------------------------------------------------------- doctor


def has_module(name: str) -> bool:
    return importlib.util.find_spec(name) is not None


def has_uv() -> bool:
    """Whether uv is available: running this (uv run sets UV), on PATH, or installed for Python."""
    return "UV" in os.environ or shutil.which("uv") is not None or has_module("uv")


def toolchain_checks() -> Iterator[Check]:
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
        return True, f"{root.name}: {verify_all(root, character.config(root))}"
    except (ValueError, OSError) as exc:
        return False, f"{root.name}: {exc}"


def status(passed: bool) -> str:  # noqa: FBT001 - a check's result, not an option
    return OK if passed else PROBLEM


def show(checks: Sequence[Check]) -> int:
    """Print each check, and return 0 if they all passed, else 1."""
    for passed, text in checks:
        print(f"  [{status(passed)}] {text}")
    return int(not all(passed for passed, _ in checks))


def cmd_doctor(_args: argparse.Namespace) -> int:
    return show([*toolchain_checks(), *(character_check(root) for root in character.all_roots())])


# --------------------------------------------------------------------------- check

QUALITY_GATES = (
    ("formatting", ["-m", "ruff", "format", "--check", "."]),
    ("linting", ["-m", "ruff", "check", "."]),
    ("types", ["-m", "mypy"]),
    ("tests", ["-m", "unittest", "discover", "--start-directory", "tests"]),
)


def gate(name: str, arguments: Sequence[str]) -> Check:
    print(f"--- {name}", flush=True)
    return run([sys.executable, *arguments]).returncode == 0, name


def cmd_check(_args: argparse.Namespace) -> int:
    """Run every quality gate, even after one fails, then summarize."""
    results = [gate(name, arguments) for name, arguments in QUALITY_GATES]
    print("--- summary")
    return show(results)


# --------------------------------------------------------------------------- arguments


def setup_new(new: argparse.ArgumentParser) -> None:
    new.add_argument("character", help="folder name, like brave_bea")
    new.add_argument("--name", required=True, help='full name, like "Brave Bea"')
    new.add_argument("--gender", default="NEUTRAL", choices=edit.GENDERS)
    new.add_argument("--author", help="for the Mods screen (default: your git user.name)")
    new.add_argument(
        "--with",
        dest="with_addon",
        action="append",
        default=[],
        metavar="KIND[:PRESET]",
        help="add an add-on too, like --with pet or --with perk:damage (repeat for more)",
    )
    new.add_argument("--no-build", action="store_true", help="don't build the art yet")
    new.set_defaults(run=cmd_new)


def add_addon_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("kind", choices=addons.kinds(), help="kind of add-on")
    parser.add_argument("character", help="character folder name")
    parser.add_argument("preset", nargs="?", help="which one, if the kind has more than one (see: list)")
    parser.add_argument("--force", action="store_true", help="also replace or delete files you changed")


def setup_add(add: argparse.ArgumentParser) -> None:
    add_addon_arguments(add)
    add.add_argument(
        "--set", action="append", default=[], metavar="NAME=VALUE", help="an add-on setting (see: list)"
    )
    add.set_defaults(run=cmd_add)


def setup_remove(remove: argparse.ArgumentParser) -> None:
    add_addon_arguments(remove)
    remove.set_defaults(run=cmd_remove)


def setup_set(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("character", help="character folder name (with no options: show the settings)")
    for name, setting in edit.SETTINGS.items():
        shown_help = argparse.SUPPRESS if name == "perks" else setting.help  # --perk writes it, line by line
        parser.add_argument(f"--{name.replace('_', '-')}", dest=name, help=shown_help)
    parser.add_argument(
        "--perk", action="append", default=[], help="a perk line for the select screen (repeat)"
    )
    parser.add_argument("--bump", choices=edit.PARTS, help="count the version up")
    parser.set_defaults(run=cmd_set)


def setup_items(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("character", help="character folder name (with no options: list the items)")
    parser.add_argument(
        "--add", action="append", default=[], metavar="ITEM", help="like flint (repeat for more)"
    )
    parser.add_argument("--remove", action="append", default=[], metavar="ITEM", help="take one away")
    parser.set_defaults(run=cmd_items)


def setup_art(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("character", help="character folder name")
    parser.add_argument("--painting", type=Path, help="the full-body picture the portraits are made from")
    parser.add_argument(
        "--cutout", action="store_true", help="the painting has a background: cut the figure out"
    )
    parser.add_argument("--ghost", type=Path, help="the ghost picture")
    parser.add_argument("--head-box", help="the face for the icons: auto, or LEFT,TOP,RIGHT,BOTTOM")
    parser.set_defaults(run=cmd_art)


def setup_rename(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("old", help="the character's folder name now")
    parser.add_argument("new", help="the new folder name")
    parser.add_argument("--no-build", action="store_true", help="don't rebuild the art yet")
    parser.set_defaults(run=cmd_rename)


def setup_install(install: argparse.ArgumentParser) -> None:
    install.add_argument("character", nargs="?", help="just this character")
    install.set_defaults(run=cmd_install)


def setup_target(run_command: Callable[[argparse.Namespace], int]) -> Setup:
    def setup(parser: argparse.ArgumentParser) -> None:
        parser.add_argument("character", nargs="?", help="character folder name, or a path to a mod")
        parser.add_argument("--all", action="store_true", help="every character")
        parser.set_defaults(run=run_command)

    return setup


def setup_plain(run_command: Callable[[argparse.Namespace], int]) -> Setup:
    def setup(parser: argparse.ArgumentParser) -> None:
        parser.set_defaults(run=run_command)

    return setup


INSTALL_HELP = "install into the game (runs install.sh; other options go to it: see ./install.sh --help)"
COMMANDS: tuple[tuple[str, str, Setup], ...] = (
    ("new", "start a new character", setup_new),
    ("add", "add an add-on, like a pet or a perk (run again to refresh it)", setup_add),
    ("remove", "remove an add-on", setup_remove),
    ("set", "change names, story, stats, speed, voice, gender, author or version", setup_set),
    ("items", "list, add or remove starting items", setup_items),
    ("art", "use new pictures for the portraits and icons", setup_art),
    ("rename", "rename a character (folder, files and code)", setup_rename),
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
    main_parser = argparse.ArgumentParser(
        prog="dst", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = main_parser.add_subparsers(dest="command", required=True)
    for name, text, setup in COMMANDS:
        setup(commands.add_parser(name, help=text))
    return main_parser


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
    tolerate_unprintable()
    args = parse(argv)
    try:
        return int(args.run(args))
    except (ValueError, OSError) as exc:
        print(f"dst {args.command}: {exc}", file=sys.stderr)
        return UNUSABLE


if __name__ == "__main__":
    raise SystemExit(main())
