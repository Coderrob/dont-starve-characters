"""Check a DST archive against its SCML, source PNGs and optional animation bank."""

import argparse
import tempfile
import zipfile
from collections.abc import Sequence
from pathlib import Path

from PIL import Image

from bildfmt import Build, Frame, decode_build
from build_anim import build
from ktex import decode_tex, unpremultiply


def render_frame(build: Build, atlases: Sequence[Image.Image], frame: Frame) -> Image.Image:
    """Draw one frame of a build back into an image, by copying its atlas rectangles to their places."""
    vs = build["verts"][frame["ai"] : frame["ai"] + frame["ac"]]
    # The frame sizes and vertices are floats, so round() already returns an int.
    canvas = Image.new("RGBA", (round(frame["w"]), round(frame["h"])))
    x0c, y0c = frame["x"] - frame["w"] / 2, frame["y"] - frame["h"] / 2
    # build_anim emits two triangles per rectangular atlas region. Their
    # bounding boxes coincide, so compositing both would double the opacity.
    for i in range(0, len(vs), 6):
        tri = vs[i : i + 6]
        at = atlases[int(tri[0][5])]
        xs, ys = [v[0] for v in tri], [v[1] for v in tri]
        us, vv = [v[3] for v in tri], [v[4] for v in tri]
        left, right, top, bottom = min(xs), max(xs), min(ys), max(ys)
        ul, ur = min(us) * at.width, max(us) * at.width
        vt, vb = (1 - max(vv)) * at.height, (1 - min(vv)) * at.height
        if right - left < 1 or bottom - top < 1:
            continue
        piece = at.crop((round(ul), round(vt), round(ur), round(vb))).resize(
            (round(right - left), round(bottom - top))
        )
        canvas.alpha_composite(piece, (round(left - x0c), round(top - y0c)))
    return canvas


def load_zip(path: Path | str) -> tuple[Build, list[Image.Image]]:
    """Load geometry and top-level textures for previewing compiled frames."""
    with zipfile.ZipFile(path) as archive:
        b = decode_build(archive.read("build.bin"))
        ats = [unpremultiply(decode_tex(archive.read(a))) for a in b["atlases"]]
    return b, ats


def verify(
    archive: Path | str,
    exported_dir: Path | str,
    *,
    scml_path: Path | str | None = None,
    build_name: str | None = None,
    anim_bin: Path | str | None = None,
) -> int:
    """Return the verified frame count, or raise on a missing or stale asset.

    Recompile into temporary storage so the comparison includes every frame,
    pivot, colour channel and mip level, independent of ZIP timestamps.
    Pass the source animation bank to check its exact contents as well.
    """
    folder = Path(exported_dir)
    name = build_name or folder.name
    scml = scml_path or folder / (name + ".scml")
    with zipfile.ZipFile(archive) as actual, tempfile.TemporaryDirectory() as tmp:
        fresh = Path(tmp) / "expected.zip"
        parts, _ = build(folder, scml, name, fresh, anim_bin)
        pngs = {
            p.relative_to(folder).as_posix()
            for p in folder.rglob("*")
            if p.is_file() and p.suffix.lower() == ".png"
        }
        mismatches = pngs ^ {part["path"] for part in parts}
        if mismatches:
            raise ValueError(f"{scml}: sprite list differs from disk: {sorted(mismatches)}")
        with zipfile.ZipFile(fresh) as expected:
            members = actual.namelist()
            if anim_bin is None and "anim.bin" in members:
                members.remove("anim.bin")
                if not actual.read("anim.bin").startswith(b"ANIM"):
                    raise ValueError(f"{archive}: invalid anim.bin")
            if sorted(members) != sorted(expected.namelist()):
                raise ValueError(f"{archive}: expected {expected.namelist()}, found {members}")
            for entry in expected.namelist():
                if actual.read(entry) != expected.read(entry):
                    raise ValueError(f"{archive}: {entry} differs from the current sources")
    return len(parts)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive")
    parser.add_argument("exported_dir")
    parser.add_argument("--scml-path")
    parser.add_argument("--build-name")
    parser.add_argument("--anim-bin")
    args = parser.parse_args()
    print(f"{args.archive}: verified {verify(**vars(args))} frames")
