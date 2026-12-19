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
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import TypedDict

from PIL import Image

from bildfmt import BuildFrame, Vertex, kleihash, write_build
from ktex import write_tex

ATLAS = 2048
GAP = 4  # keep parts in separate 4x4 DXT blocks so they never bleed
OPAQUE_ALPHA = 2  # texels above this alpha count as drawn when cropping a frame


class _PartSource(TypedDict):
    symbol: str
    num: int
    dur: int
    scale: float
    angle: float
    path: str
    img: Image.Image
    px: float
    py: float
    rect: tuple[int, int, int, int]
    crop: Image.Image


class Part(_PartSource, total=False):
    """One sprite frame; pack() adds its atlas index and top-left position there."""

    atlas: int
    at: tuple[int, int]


class Atlas(TypedDict):
    """One 2048-pixel texture sheet being filled, with the position where the next part goes."""

    img: Image.Image
    x: int
    y: int
    row: int
    used: int


def _r4(v: int) -> int:
    return (v + 3) // 4 * 4


def _duration(entry: ET.Element, num: int, rel: str) -> int:
    """Read how many frame indices a single sprite covers, for example on swap_object."""
    duration = int(entry.get("dst_duration", "1"))
    if not 1 <= duration <= 0x100000000 - num:
        raise ValueError(f"{rel}: invalid dst_duration {duration}")
    return duration


def load_parts(exported_dir: Path | str, scml_path: Path | str) -> list[Part]:
    """Load every sprite in document order, preserving the Spriter packing order.

    The directory names the symbol and the numeric filename suffix is the
    game frame number. Spriter file IDs are internal to the SCML document.
    """
    root = Path(exported_dir).resolve()
    scml = ET.parse(scml_path)  # noqa: S314 - the repo's own Spriter files, not untrusted input
    parts: list[Part] = []
    symbols: dict[int, str] = {}
    frames: set[tuple[str, int]] = set()
    for entry in scml.findall(".//folder/file"):
        rel = entry.get("name", "").replace("\\", "/")
        match = re.fullmatch(r"([^/:]+)/[^/:]+-([0-9]+)\.png", rel, re.IGNORECASE)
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
        left, t, r, b = _crop_box(img)
        if max(r - left, b - t) > ATLAS:
            raise ValueError(f"{rel}: cropped frame exceeds {ATLAS}px atlas")
        parts.append(
            Part(
                symbol=folder,
                num=num,
                dur=_duration(entry, num, rel),
                scale=float(entry.get("dst_scale", "1")),
                angle=float(entry.get("dst_angle", "0")),
                path=rel,
                img=img,
                px=px,
                py=py,
                rect=(left, t, r, b),
                crop=img.crop((left, t, r, b)),
            )
        )
    if not parts:
        raise ValueError(f"No sprite frames in {scml_path}")
    return parts


def _crop_box(img: Image.Image) -> tuple[int, int, int, int]:
    """Return the drawn area of a frame with a pixel of margin (a 2x2 box if it is empty)."""
    bb = img.getchannel("A").point(lambda a: 255 if a > OPAQUE_ALPHA else 0).getbbox()
    if bb is None:
        bb = (0, 0, 2, 2)
    return (
        max(bb[0] - 1, 0),
        max(bb[1] - 1, 0),
        min(bb[2] + 1, img.width),
        min(bb[3] + 1, img.height),
    )


def pose_sprite(part: Part) -> None:
    """Apply the in-hand pose only at compile time, keeping source sheets at native resolution."""
    scale, angle = part["scale"], part["angle"]
    if scale == 1 and angle == 0:
        return
    source = part["img"]
    if not (0 < scale <= ATLAS / max(source.size) and math.isfinite(angle)):
        raise ValueError(f"{part['path']}: invalid dst_scale or dst_angle")
    size = round(source.width * scale), round(source.height * scale)
    if min(size) < 1:
        raise ValueError(f"{part['path']}: dst_scale makes the sprite empty")
    image = source.resize(size, Image.Resampling.LANCZOS)
    # Pillow rotates counterclockwise about the canvas centre. Carry the grip
    # through that same rotation and the translation of the expanded canvas.
    dx, dy = (part["px"] - 0.5) * image.width, (0.5 - part["py"]) * image.height
    if angle:
        image = image.rotate(angle, Image.Resampling.BICUBIC, expand=True)
        rad = math.radians(angle)
        dx, dy = dx * math.cos(rad) + dy * math.sin(rad), dy * math.cos(rad) - dx * math.sin(rad)
    rect = _crop_box(image)
    crop = image.crop(rect)
    if max(crop.size) > ATLAS:
        raise ValueError(f"{part['path']}: posed frame exceeds {ATLAS}px atlas")
    part["img"], part["rect"], part["crop"] = image, rect, crop
    part["px"], part["py"] = 0.5 + dx / image.width, 0.5 - dy / image.height


def pack(parts: list[Part]) -> list[Atlas]:
    """Pack the parts onto atlas sheets, tallest first, filling rows left to right.

    Each part is given its atlas number and position.
    """
    order = sorted(range(len(parts)), key=lambda i: -parts[i]["crop"].height)
    atlases: list[Atlas] = []
    cur: Atlas | None = None
    for i in order:
        w, h = parts[i]["crop"].size
        if cur is None or cur["x"] + w > ATLAS:
            if cur is not None:
                cur["y"] += _r4(cur["row"]) + GAP
                cur["x"], cur["row"] = 0, 0
            if cur is None or cur["y"] + h > ATLAS:
                cur = {"img": Image.new("RGBA", (ATLAS, ATLAS)), "x": 0, "y": 0, "row": 0, "used": 0}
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
def pending_output(destination: Path) -> Iterator[Path]:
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


def build(
    exported_dir: Path | str,
    scml_path: Path | str,
    build_name: str,
    out_zip: Path | str,
    anim_bin: Path | str | None = None,
) -> tuple[list[Part], list[Atlas]]:
    """Compile a DST build archive from a Spriter export.

    Pack the frames into atlas textures and write build.bin and the atlas-N.tex files (plus anim.bin
    when ANIM_BIN is given) into OUT_ZIP. Return the parts and atlases.
    """
    parts = load_parts(exported_dir, scml_path)
    for part in parts:
        pose_sprite(part)
    atlases = pack(parts)
    symbols: dict[str, list[BuildFrame]] = {}
    for p in parts:
        width, height = p["img"].size
        fx, fy = (0.5 - p["px"]) * width, (p["py"] - 0.5) * height
        x0c, y0c = fx - width / 2.0, fy - height / 2.0
        left, t, r, b = p["rect"]
        aw, ah = atlases[p["atlas"]]["img"].size
        ax, ay = p["at"]
        u0, u1 = ax / aw, (ax + r - left) / aw
        vt, vb = 1 - ay / ah, 1 - (ay + b - t) / ah
        x0, x1, y0, y1 = x0c + left, x0c + r, y0c + t, y0c + b
        a = float(p["atlas"])
        verts: list[Vertex] = [
            (x0, y0, 0, u0, vt, a),
            (x1, y0, 0, u1, vt, a),
            (x0, y1, 0, u0, vb, a),
            (x1, y0, 0, u1, vt, a),
            (x1, y1, 0, u1, vb, a),
            (x0, y1, 0, u0, vb, a),
        ]
        symbols.setdefault(p["symbol"], []).append(
            BuildFrame(num=p["num"], dur=p["dur"], x=fx, y=fy, w=float(width), h=float(height), verts=verts)
        )
    sym_list = [(s, sorted(f, key=lambda f: f["num"])) for s, f in symbols.items()]
    names = [f"atlas-{i}.tex" for i in range(len(atlases))]
    with tempfile.TemporaryDirectory() as tmp_dir, pending_output(Path(out_zip)) as archive:
        tmp = Path(tmp_dir)
        write_build(tmp / "build.bin", build_name, names, sym_list)
        for n, atlas in zip(names, atlases, strict=True):
            write_tex(atlas["img"], tmp / n)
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
