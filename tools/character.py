"""Conventions shared by the character build and verification commands."""
import argparse
import json
import re
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
REPO = TOOLS.parent
BANKS = {"player": "@shared/templates/player_anim.bin",
         "ghost": "@shared/templates/ghost_anim.bin"}


def local(root, name):
    """Resolve a relative path without allowing accidental writes outside the mod."""
    if not isinstance(name, str) or not name or Path(name).anchor:
        raise ValueError(f"Expected a relative path, got {name!r}")
    path = (root / name).resolve()
    if not path.is_relative_to(root) or path == root:
        raise ValueError(f"Path outside {root}: {name}")
    return path


def source(root, name):
    if isinstance(name, str) and name.startswith("@shared/"):
        return local(TOOLS, name.removeprefix("@shared/"))
    return local(root, name)


def config(root):
    path = root / "character.json"
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict) or data.get("id") != root.name or not re.fullmatch(
            r"[a-z][a-z0-9_]*", root.name):
        raise ValueError(f"{path}: id must match the lowercase character folder name")
    unknown = data.keys() - {"id", "banks", "art", "ui", "cutout"}
    if unknown:
        raise ValueError(f"{path}: unknown settings {sorted(unknown)}")
    for section in data.keys() - {"id"}:
        if not isinstance(data[section], dict):
            raise ValueError(f"{path}: {section} must be an object")
    if data.get("banks", {}).keys() - BANKS.keys():
        raise ValueError(f"{path}: only player and ghost banks are supported")
    if "cutout" in data:
        step = data["cutout"]
        if step.keys() != {"source", "output"}:
            raise ValueError("cutout requires source and output paths")
        source(root, step["source"])
        dst = local(root, step["output"])
        if dst.suffix.lower() != ".png":
            raise ValueError("cutout output must be a PNG")
    if "art" in data:
        generator = data["art"].get("generator")
        if not isinstance(generator, str) or not generator.isidentifier():
            raise ValueError("art.generator must name a local Python module in the mod's tools/")
    if "ui" in data:
        options = data["ui"]
        if not {"figure", "ghost"} <= options.keys():
            raise ValueError("ui requires figure and ghost images, or omit ui for finished PNGs")
        supported = {"figure", "ghost", "head_box", "ghost_box", "portrait_frame", "modicon_frame",
                     "font", "name_lines", "grey_paper", "gold_paper", "reuse_nameplates_if_font_missing"}
        if options.keys() - supported:
            raise ValueError(f"{path}: unknown UI settings {sorted(options.keys() - supported)}")
    return data


def builds(root, settings):
    for kind, default in BANKS.items():
        name = root.name if kind == "player" else f"ghost_{root.name}_build"
        bank = source(root, settings.get("banks", {}).get(kind, default))
        with bank.open("rb") as stream:
            if stream.read(4) != b"ANIM":
                raise ValueError(f"Invalid {kind} animation bank: {bank}")
        yield root / "exported" / name, root / "anim" / (name + ".zip"), bank


def cli(action, description):
    parser = argparse.ArgumentParser(description=description)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("character", nargs="?", help="character ID or path to a mod directory")
    group.add_argument("--all", action="store_true", help="all top-level character.json files")
    args = parser.parse_args()
    if args.all:
        roots = sorted(p.parent for p in REPO.glob("*/character.json") if p.is_file())
        if not roots:
            parser.error(f"No configured characters under {REPO}")
    else:
        arg = Path(args.character)
        roots = [(REPO / arg if arg.name == args.character else arg).resolve()]
    failures = 0
    for root in roots:
        try:
            print(f"{root.name}: {action(root, config(root))}", flush=True)
        except Exception as exc:
            print(f"{root.name}: {type(exc).__name__}: {exc}", file=sys.stderr)
            failures += 1
    return int(bool(failures))
