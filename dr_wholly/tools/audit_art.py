"""Check Dr Wholly's exported frames and menus against a newly scaffolded survivor."""

import hashlib
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parent / "tools"))

import character  # noqa: E402
import scaffold  # noqa: E402
import ui  # noqa: E402
import verify  # noqa: E402
from build_anim import load_parts  # noqa: E402

# The head paintings include the swept hair. Only three hanging locks move.
# The two empty FX frames are timing gaps between ghost transitions.
EMPTY = {
    "hair": range(4),
    "hairfront": range(2),
    "hair_hat": range(4),
    "hairpigtails": (3, 4),
    "tail": range(12),
    "skirt": range(5),
    "face_sail": (0,),
    "ghost_hairpigtails": (0, 1),
    "ghost_FX": (7, 19),
}


def same(a: Image.Image, b: Image.Image) -> bool:
    """Compare visible pixels, ignoring metadata and RGB hidden under zero alpha."""
    x, y = a.convert("RGBa"), b.convert("RGBa")
    return x.size == y.size and ImageChops.difference(x, y).getbbox(alpha_only=False) is None


def frames(scml: Path) -> dict[tuple[str, int], Image.Image]:
    """Use the same symbol and frame keys as the animation compiler."""
    return {(p["symbol"], p["num"]): p["img"] for p in load_parts(scml.parent, scml)}


def check_rig(name: str, template: str) -> None:
    """Reject missing, unexpected, blank or unchanged frames."""
    baseline = frames(scaffold.RIG / template)
    actual = frames(ROOT / "exported" / name / f"{name}.scml")
    if actual.keys() != baseline.keys():
        raise ValueError(f"{name} frame mismatch: {actual.keys() ^ baseline.keys()}")
    hidden = 0
    errors = []
    for (symbol, index), image in actual.items():
        blank = image.getbbox() is None
        hidden += blank
        if blank != (index in EMPTY.get(symbol, ())):
            errors.append(f"{symbol}-{index} unexpected visibility")
        elif not blank and same(image, baseline[symbol, index]):
            errors.append(f"{symbol}-{index} still matches the starter")
    if errors:
        raise ValueError(", ".join(errors))
    print(f"{name}: {len(actual) - hidden} customized, {hidden} intentionally empty")


def fingerprint(path: Path) -> tuple[tuple[int, int], bytes] | None:
    """Ignore filenames, metadata, transparent borders and hidden colors."""
    with Image.open(path) as source:
        image = source.convert("RGBA")
    bounds = image.getbbox()
    if not bounds:
        return None
    visible = image.crop(bounds).convert("RGBa")
    return visible.size, hashlib.sha256(visible.tobytes()).digest()


def check_all_pngs(folder: Path) -> None:
    """Check every painting and sprite against all starter assets, even across roles."""
    originals = {}
    for base in (scaffold.RIG, folder):
        for path in base.rglob("*.png"):
            key = fingerprint(path)
            if key is not None:
                originals[key] = path
    paths = list(ROOT.rglob("*.png"))
    for path in paths:
        key = fingerprint(path)
        if key is None:
            # check_rig validates the exact set of transparent animation frames.
            if not path.is_relative_to(ROOT / "exported"):
                raise ValueError(f"Unexpected blank artwork: {path}")
        elif key in originals:
            raise ValueError(f"{path} duplicates starter art from {originals[key]}")
    print(f"All {len(paths)} PNGs checked against the full starter library")


def check_ui(folder: Path) -> None:
    """Recreate the starter menus using the same ID, name and font."""
    name = ROOT.name
    opts = scaffold.ui_settings(name, "Dr Wholly", "impact.ttf")
    for key in ("figure", "ghost", "portrait_frame", "modicon_frame"):
        opts[key] = character.source(folder, opts[key])
    scaffold.draw_figure(opts["figure"], name)
    ui.generate(folder, name, opts)
    paths = ui.assets(folder, name)
    for path in paths:
        current = ROOT / path.relative_to(folder)
        with Image.open(current) as image, Image.open(path) as starter:
            if not image.getbbox() or same(image, starter):
                raise ValueError(f"Blank or starter UI: {current}")
    print(f"UI: {len(paths)} customized")
    check_all_pngs(folder)


if __name__ == "__main__":
    check_rig(ROOT.name, "esctemplate_parts/esctemplate.scml")
    check_rig(f"ghost_{ROOT.name}_build", "ghost_parts/ghost_template.scml")
    with TemporaryDirectory() as tmp:
        check_ui(Path(tmp))
    print(verify.verify_all(ROOT, character.config(ROOT)))
