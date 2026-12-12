"""Check a DST archive against its SCML, source PNGs and optional animation bank."""
import argparse
import tempfile
import zipfile
from pathlib import Path

from PIL import Image

from bildfmt import decode_build
from build_anim import build
from ktex import decode_tex, unpremultiply


def render_frame(build, atlases, frame):
    vs = build["verts"][frame["ai"]: frame["ai"] + frame["ac"]]
    W, H = int(round(frame["w"])), int(round(frame["h"]))
    canvas = Image.new("RGBA", (W, H))
    x0c, y0c = frame["x"] - frame["w"] / 2, frame["y"] - frame["h"] / 2
    # build_anim emits two triangles per rectangular atlas region. Their
    # bounding boxes coincide, so compositing both would double the opacity.
    for i in range(0, len(vs), 6):
        tri = vs[i:i + 6]
        at = atlases[int(tri[0][5])]
        xs, ys = [v[0] for v in tri], [v[1] for v in tri]
        us, vv = [v[3] for v in tri], [v[4] for v in tri]
        l, r, t, b = min(xs), max(xs), min(ys), max(ys)
        ul, ur = min(us) * at.width, max(us) * at.width
        vt, vb = (1 - max(vv)) * at.height, (1 - min(vv)) * at.height
        if r - l < 1 or b - t < 1:
            continue
        piece = at.crop((int(round(ul)), int(round(vt)), int(round(ur)), int(round(vb)))).resize(
            (int(round(r - l)), int(round(b - t))))
        canvas.alpha_composite(piece, (int(round(l - x0c)), int(round(t - y0c))))
    return canvas


def load_zip(path):
    """Load geometry and top-level textures for previewing compiled frames."""
    with zipfile.ZipFile(path) as archive:
        b = decode_build(archive.read("build.bin"))
        ats = [unpremultiply(decode_tex(archive.read(a))) for a in b["atlases"]]
    return b, ats


def verify(archive, exported_dir, *, scml_path=None, build_name=None, anim_bin=None):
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
        pngs = {p.relative_to(folder).as_posix() for p in folder.rglob("*")
                if p.is_file() and p.suffix.lower() == ".png"}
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
