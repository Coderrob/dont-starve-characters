"""Build and verify one DST character or every configured mod."""

import shutil
import subprocess
import sys
import tempfile
from collections.abc import Iterator
from pathlib import Path
from zipfile import BadZipFile, ZipFile

import addons
import build_anim
import character
import lua_libs
import sheets
import stamp
import ui
from cutout_concept import save_cutout
from verify import verify


def compile_character(root: Path, settings: character.Settings) -> set[Path]:
    """Rebuild everything the settings ask for inside ROOT.

    That is the Lua libraries, the cutout, generated art, animation archives and UI images.
    """
    lua_libs.write(root, settings.get("lua", []))
    lua_libs.remove_stale(root, settings.get("lua", []))
    if "cutout" in settings:
        step = settings["cutout"]
        save_cutout(character.source(root, step["source"]), character.local(root, step["output"]))
    if "art" in settings:
        # Different mods may have helper modules with identical names.
        subprocess.run(  # noqa: S603 - fixed argument list: this Python running the toolkit's own generate.py
            [sys.executable, "-B", str(character.TOOLS / "generate.py"), str(root)], check=True, cwd=root
        )
    edited = sheets.apply_pages(root, settings)
    for folder, archive, bank in character.builds(root, settings):
        build_anim.build(folder, folder / (folder.name + ".scml"), folder.name, archive, bank)
    if "ui" in settings:
        options = settings["ui"].copy()
        for key in ("figure", "ghost", "portrait_frame", "modicon_frame"):
            if options.get(key):
                options[key] = character.source(root, options[key])
        for role in ("figure", "ghost"):
            portrait = root / sheets.FOLDER / f"portrait-{role}.png"
            if portrait.is_file():
                options[role] = portrait
        ui.generate(root, root.name, options)
    else:
        ui.compile_all(root, root.name)
    return edited


def unchanged(src: Path, dst: Path) -> bool:
    """Return True if DST already holds what SRC holds (for a ZIP, the same members with the same bytes)."""
    if not dst.is_file():
        return False
    if src.suffix != ".zip":
        return src.read_bytes() == dst.read_bytes()
    # Older ZIP writers timestamped each member. Avoid touching these archives
    # unless a game resource actually changed.
    try:
        with ZipFile(src) as new, ZipFile(dst) as old:
            return sorted(old.namelist()) == sorted(new.namelist()) and all(
                new.read(n) == old.read(n) for n in new.namelist()
            )
    except BadZipFile:
        return False


def outputs(root: Path, settings: character.Settings) -> Iterator[Path]:
    """Yield every file a build produces, so they can be copied out of the staging folder."""
    yield from lua_libs.expected(root, settings.get("lua", []))
    if "cutout" in settings:
        yield character.local(root, settings["cutout"]["output"])
    if "art" in settings:
        yield from (root / "tools" / "concept").glob("*.png")
    for folder, archive, _ in character.builds(root, settings):
        if "art" in settings:
            yield folder / (folder.name + ".scml")
            yield from folder.rglob("*.png")
        yield archive
    for image in ui.assets(root, root.name):
        if "ui" in settings:
            yield image
        yield image.with_suffix(".tex")
        yield image.with_suffix(".xml")


def build(root: Path, settings: character.Settings) -> str:
    """Build the character in a temporary copy, verify it, then copy over only the files that changed.

    Return a summary such as 'verified ..., N files updated'. Nothing is published if any step fails.
    """
    # Work in isolation. A bad face frame or font must not leave half a mod
    # rebuilt. Only publish known outputs after the complete validation pass.
    missing = addons.library_problems(root, settings.get("lua", []))
    if missing:
        raise ValueError("; ".join(missing))
    with tempfile.TemporaryDirectory() as tmp:
        stage = Path(tmp).resolve() / root.name
        shutil.copytree(root, stage, ignore=shutil.ignore_patterns(".git", "__pycache__"))
        edited = compile_character(stage, settings)
        result = verify(stage, settings)
        changed = 0
        for src in sorted(edited.union(outputs(stage, settings))):
            dst = character.local(root, str(src.relative_to(stage)))
            if not unchanged(src, dst):
                with build_anim.pending_output(dst) as pending:
                    shutil.copyfile(src, pending)
                changed += 1
        changed += lua_libs.remove_stale(root, settings.get("lua", []))
        stamp.write_stamp(root, settings)
        return f"{result}, {changed} files updated"


if __name__ == "__main__":
    raise SystemExit(character.cli(build, __doc__))
