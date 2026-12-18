"""Check a character's compiled builds, textures, atlas names and mod references."""

import re
import shutil
import tempfile
from collections.abc import Iterable
from pathlib import Path

import addons
import character
import item_art
import lua_libs
import stamp
import ui
import verify_build


def item_registration(root: Path, bindings: Path, source: str) -> set[str]:
    """Catch a custom rig with a prefab still pointing at the stock art, or vice versa."""
    registered = set(re.findall(r'\{\s*"(?:IMAGE|ATLAS|ANIM)"\s*,\s*"([^"]+)"\s*\}', source))
    rigs = {folder.name for folder in character.item_sources(root)}
    expected = {Path(p).stem for p in registered if p.startswith(f"anim/{root.name}_")}
    missing = expected - rigs
    if missing:
        raise ValueError(f"Missing item rigs under tools/items: {sorted(missing)}")
    for kind, preset in addons.installed(root):
        if kind != "item":
            continue
        name = f"{root.name}_{preset}"
        definition = root / "scripts" / f"{name}_def.lua"
        if not definition.is_file():
            continue
        if item_art.requires_art(definition.read_text(encoding="utf-8"), root.name) != (name in rigs):
            raise ValueError(
                f"Check {bindings.name} and tools/items/{name}, then run dst add item {root.name} {preset}"
            )
    return registered


def check_registration(root: Path, paths: Iterable[Path]) -> None:
    """Check the standard literal Lua registrations when building a complete mod."""
    main = root / "modmain.lua"
    if not main.exists() and not (root / "modinfo.lua").exists():
        return  # Art-only projects can be built before writing the game code.

    def code(path: Path) -> str:
        text = path.read_text(encoding="utf-8")
        text = re.sub(r"--\[\[.*?\]\]", "", text, flags=re.DOTALL)
        return re.sub(r"(?m)^\s*--.*$", "", text)

    text = "\n".join(code(p) for p in [main, *root.glob("scripts/prefabs/*.lua")])
    registered = set(
        re.findall(r"""\bAsset\s*\(\s*["'](?:IMAGE|ATLAS|ANIM)["']\s*,\s*["']([^"']+)["']\s*\)""", text)
    )
    bindings = root / "scripts" / f"{root.name}_item_art.lua"
    registered.update(item_registration(root, bindings, code(bindings) if bindings.is_file() else ""))
    info = code(root / "modinfo.lua")
    registered.update(re.findall(r"""(?m)^\s*icon(?:_atlas)?\s*=\s*["']([^"']+)["']""", info))
    missing = {p.relative_to(root).as_posix() for p in paths} - registered
    if missing:
        raise ValueError(f"Missing literal asset references in mod Lua: {sorted(missing)}")


def verify(root: Path, settings: character.Settings) -> str:
    """Check the character's archives, UI textures, atlases and Lua registration against the sources.

    Return a summary of what was verified; raise ValueError for the first thing that is out of date.
    """
    frames = 0
    paths: list[Path] = []
    for folder, archive, bank in character.builds(root, settings):
        frames += verify_build.verify(archive, folder, anim_bin=bank)
        paths.append(archive)

    images = ui.assets(root, root.name)
    with tempfile.TemporaryDirectory() as tmp:
        for image, element in images.items():
            copy = Path(tmp) / image.name
            shutil.copyfile(image, copy)
            ui.compile_png(copy, element)
            for ext in (".xml", ".tex"):
                actual = image.with_suffix(ext)
                if copy.with_suffix(ext).read_bytes() != actual.read_bytes():
                    raise ValueError(f"{actual} differs from the current PNG or atlas settings")
                paths.append(actual)
    check_registration(root, paths)
    shared = lua_libs.check(root, settings.get("lua", []))
    lua = f", and {shared} shared Lua files" if shared else ""
    return f"verified {frames} frames and {len(images)} UI textures and atlases{lua}"


def installer_problems(root: Path) -> list[str]:
    """Return a problem if the character's install.sh differs from the repository's."""
    main, copy = character.REPO / "install.sh", root / "install.sh"
    if root.parent != character.REPO or not copy.is_file() or main.read_bytes() == copy.read_bytes():
        return []
    return ["install.sh differs from the repository's: copy the top-level install.sh over it"]


def build_problems(root: Path, settings: character.Settings) -> list[str]:
    """Return a problem if the character was never built, else any stale-art problem."""
    missing = [name for _, name, _ in character.builds(root, settings) if not name.is_file()]
    if missing:
        return [f"not built yet (no {missing[0].relative_to(root).as_posix()}): run `dst build {root.name}`"]
    return stamp.problems(root, settings)


def verify_all(root: Path, settings: character.Settings) -> str:
    """Check everything about a character: what verify checks, plus that nothing is stale.

    Stale means: the art's sources changed since the last build, an add-on's block no
    longer matches its template, or the character's install.sh is an old copy.
    """
    found = (
        build_problems(root, settings)
        + addons.problems(root)
        + addons.library_problems(root, settings.get("lua", []))
        + installer_problems(root)
        + item_art.problems(root)
    )
    if found:
        raise ValueError("; ".join(found))
    return verify(root, settings)


if __name__ == "__main__":
    raise SystemExit(character.cli(verify_all, __doc__))
