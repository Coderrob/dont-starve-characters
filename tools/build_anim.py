"""Compile an exported/<char>/ Spriter folder into a DST character anim zip.

Does what Klei's autocompiler does for a character build (build.bin + atlas
textures), without needing Don't Starve Mod Tools installed.

usage: python build_anim.py <exported_dir> <scml> <build_name> <out_zip> [anim.bin]
"""
import argparse
import math
import re
import tempfile
import xml.etree.ElementTree as ET
import zipfile
from contextlib import contextmanager
from pathlib import Path

from PIL import Image

from bildfmt import kleihash, write_build
from ktex import write_tex

ATLAS = 2048
GAP = 4  # keep parts in separate 4x4 DXT blocks so they never bleed


def _r4(v):
    return (v + 3) // 4 * 4


def load_parts(exported_dir, scml_path):
    """Load every sprite in document order, preserving the Spriter packing order.

    The directory names the symbol and the numeric filename suffix is the
    game frame number. Spriter file IDs are internal to the SCML document.
    """
    root = Path(exported_dir).resolve()
    scml = ET.parse(scml_path)
    parts = []
    symbols = {}
    frames = set()
    for entry in scml.findall(".//folder/file"):
        rel = entry.get("name", "").replace("\\", "/")
        match = re.fullmatch(r"([^/:]+)/[^/:]+-([0-9]+)\.png", rel, re.I)
        if not match or match[1] in (".", "..") or not (root / rel).resolve().is_relative_to(root):
            raise ValueError(f"{scml_path}: expected symbol/name-<frame>.png, got {rel!r}")
        folder, num = match[1], int(match[2])
        other = symbols.setdefault(kleihash(folder), folder)
        if other != folder:
            raise ValueError(f"Symbol hash collision between {folder} and {other}")
        if (folder, num) in frames:
            raise ValueError(f"Duplicate frame {num} for symbol {folder}")
        frames.add((folder, num))
        try:
            size = int(entry.attrib["width"]), int(entry.attrib["height"])
            px, py = float(entry.get("pivot_x", 0)), float(entry.get("pivot_y", 1))
        except (KeyError, ValueError) as exc:
            raise ValueError(f"{rel}: invalid SCML dimensions or pivot") from exc
        # A pivot can legitimately fall outside the image, e.g. a hanging lock.
        if not math.isfinite(px) or not math.isfinite(py):
            raise ValueError(f"{rel}: non-finite pivot")
        with Image.open(root / rel) as source:
            if source.size != size:
                raise ValueError(f"{rel}: PNG size {source.size} differs from SCML {size}")
            img = source.convert("RGBA")
        bb = img.getchannel("A").point(lambda a: 255 if a > 2 else 0).getbbox()
        if bb is None:
            bb = (0, 0, 2, 2)
        l, t, r, b = max(bb[0] - 1, 0), max(bb[1] - 1, 0), min(bb[2] + 1, img.width), min(bb[3] + 1, img.height)
        if max(r - l, b - t) > ATLAS:
            raise ValueError(f"{rel}: cropped frame exceeds {ATLAS}px atlas")
        parts.append(dict(symbol=folder, num=num, path=rel, img=img, px=px, py=py,
                          rect=(l, t, r, b), crop=img.crop((l, t, r, b))))
    if not parts:
        raise ValueError(f"No sprite frames in {scml_path}")
    return parts


def pack(parts):
    order = sorted(range(len(parts)), key=lambda i: -parts[i]["crop"].height)
    atlases = []
    cur = None
    for i in order:
        w, h = parts[i]["crop"].size
        if cur is None or cur["x"] + w > ATLAS:
            if cur is not None:
                cur["y"] += _r4(cur["row"]) + GAP
                cur["x"], cur["row"] = 0, 0
            if cur is None or cur["y"] + h > ATLAS:
                cur = dict(img=Image.new("RGBA", (ATLAS, ATLAS)), x=0, y=0, row=0, used=0)
                atlases.append(cur)
        parts[i]["atlas"] = len(atlases) - 1
        parts[i]["at"] = (cur["x"], cur["y"])
        cur["img"].paste(parts[i]["crop"], (cur["x"], cur["y"]))
        cur["x"] += _r4(w) + GAP
        cur["row"] = max(cur["row"], h)
        cur["used"] = max(cur["used"], cur["y"] + cur["row"])
    # shrink each atlas height to the smallest power of two that fits
    for a in atlases:
        hgt = 1
        while hgt < a["used"]:
            hgt *= 2
        a["img"] = a["img"].crop((0, 0, ATLAS, hgt))
    return atlases


@contextmanager
def pending_output(destination):
    """Publish atomically, inheriting the destination folder's Windows permissions."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    # A file moved out of TemporaryDirectory retains its private ACL on Windows.
    with tempfile.NamedTemporaryFile(dir=destination.parent, delete=False) as stream:
        pending = Path(stream.name)
    try:
        yield pending
        pending.replace(destination)
    finally:
        pending.unlink(missing_ok=True)


def build(exported_dir, scml_path, build_name, out_zip, anim_bin=None):
    parts = load_parts(exported_dir, scml_path)
    atlases = pack(parts)
    symbols = {}
    for p in parts:
        W, H = p["img"].size
        fx, fy = (0.5 - p["px"]) * W, (p["py"] - 0.5) * H
        x0c, y0c = fx - W / 2.0, fy - H / 2.0
        l, t, r, b = p["rect"]
        aw, ah = atlases[p["atlas"]]["img"].size
        ax, ay = p["at"]
        u0, u1 = ax / aw, (ax + r - l) / aw
        vt, vb = 1 - ay / ah, 1 - (ay + b - t) / ah
        X0, X1, Y0, Y1 = x0c + l, x0c + r, y0c + t, y0c + b
        a = float(p["atlas"])
        verts = [(X0, Y0, 0, u0, vt, a), (X1, Y0, 0, u1, vt, a), (X0, Y1, 0, u0, vb, a),
                 (X1, Y0, 0, u1, vt, a), (X1, Y1, 0, u1, vb, a), (X0, Y1, 0, u0, vb, a)]
        symbols.setdefault(p["symbol"], []).append(
            dict(num=p["num"], dur=1, x=fx, y=fy, w=float(W), h=float(H), verts=verts))
    sym_list = [(s, sorted(f, key=lambda f: f["num"])) for s, f in symbols.items()]
    names = ["atlas-%d.tex" % i for i in range(len(atlases))]
    with tempfile.TemporaryDirectory() as tmp, pending_output(Path(out_zip)) as archive:
        tmp = Path(tmp)
        write_build(tmp / "build.bin", build_name, names, sym_list)
        for n, a in zip(names, atlases):
            write_tex(a["img"], tmp / n)
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
            # Fixed member dates keep rebuilding an unchanged character a no-op.
            files = [(name, tmp / name) for name in ["build.bin", *names]]
            if anim_bin:
                files.insert(0, ("anim.bin", Path(anim_bin)))
            for name, path in files:
                z.writestr(zipfile.ZipInfo(name), path.read_bytes(), zipfile.ZIP_DEFLATED)
    return parts, atlases


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Compile a DST character build.")
    for arg in ("exported_dir", "scml_path", "build_name", "out_zip"):
        parser.add_argument(arg)
    parser.add_argument("anim_bin", nargs="?")
    args = parser.parse_args()
    build(**vars(args))
    print("wrote", args.out_zip)
