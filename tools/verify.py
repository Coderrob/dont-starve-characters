"""Check a character's compiled builds, textures, atlas names and mod references."""
import re
import shutil
import tempfile
from pathlib import Path

import character
import ui
import verify_build


def check_registration(root, paths):
    """Check the standard literal Lua registrations when building a complete mod."""
    main = root / "modmain.lua"
    if not main.exists() and not (root / "modinfo.lua").exists():
        return  # Art-only projects can be built before writing the game code.
    def code(path):
        text = path.read_text(encoding="utf-8")
        text = re.sub(r"--\[\[.*?\]\]", "", text, flags=re.S)
        return re.sub(r"(?m)^\s*--.*$", "", text)

    text = "\n".join(code(p) for p in [main, *root.glob("scripts/prefabs/*.lua")])
    registered = set(re.findall(
        r"""\bAsset\s*\(\s*["'](?:IMAGE|ATLAS|ANIM)["']\s*,\s*["']([^"']+)["']\s*\)""", text))
    info = code(root / "modinfo.lua")
    registered.update(re.findall(r"""(?m)^\s*icon(?:_atlas)?\s*=\s*["']([^"']+)["']""", info))
    missing = {p.relative_to(root).as_posix() for p in paths} - registered
    if missing:
        raise ValueError(f"Missing literal asset references in mod Lua: {sorted(missing)}")


def verify(root, settings):
    frames = 0
    paths = []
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
    return f"verified {frames} frames and {len(images)} UI textures and atlases"


if __name__ == "__main__":
    raise SystemExit(character.cli(verify, __doc__))
