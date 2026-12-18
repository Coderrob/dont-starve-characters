"""Reader/writer for Klei BILD (build.bin) version 6."""

import struct
from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import TypedDict

BILD_VERSION = 6

# One vertex: x, y, z, u, v and the atlas index.
Vertex = tuple[float, float, float, float, float, float]


class Frame(TypedDict):
    """A symbol frame as stored in a build.bin: ai/ac index its run of vertices."""

    num: int
    dur: int
    x: float
    y: float
    w: float
    h: float
    ai: int
    ac: int


class Build(TypedDict):
    """A decoded build.bin: its version, name, atlas names, symbols with their frames, and all vertices."""

    version: int
    name: str
    atlases: list[str]
    symbols: list[tuple[int, str, list[Frame]]]
    verts: list[Vertex]


class BuildFrame(TypedDict):
    """A symbol frame to write, with its own vertices."""

    num: int
    dur: int
    x: float
    y: float
    w: float
    h: float
    verts: Sequence[Vertex]


def kleihash(s: str) -> int:
    """Return the 32-bit hash Klei uses for names in build files, taken over the lower-case text."""
    h = 0
    for c in s.lower():
        h = (ord(c) + (h << 6) + (h << 16) - h) & 0xFFFFFFFF
    return h


def read_build(path: Path | str) -> Build:
    """Read and decode the build.bin file at PATH."""
    return decode_build(Path(path).read_bytes())


def decode_build(d: bytes) -> Build:
    """Read a build.bin payload directly from a game archive."""
    if d[:4] != b"BILD":
        raise ValueError("Invalid BILD signature")
    o = [4]

    def u32() -> int:
        v: int = struct.unpack_from("<I", d, o[0])[0]
        o[0] += 4
        return v

    def st() -> str:
        n = u32()
        s = d[o[0] : o[0] + n].decode()
        o[0] += n
        return s

    ver = u32()
    if ver != BILD_VERSION:
        raise ValueError(f"Unsupported BILD version {ver}")
    nsym = u32()
    nframes = u32()
    name = st()
    atlases = [st() for _ in range(u32())]
    syms: list[tuple[int, list[Frame]]] = []
    for _ in range(nsym):
        h = u32()
        frames: list[Frame] = []
        for _ in range(u32()):
            fn, dur = struct.unpack_from("<II", d, o[0])
            x, y, w, hh = struct.unpack_from("<4f", d, o[0] + 8)
            ai, ac = struct.unpack_from("<II", d, o[0] + 24)
            o[0] += 32
            frames.append({"num": fn, "dur": dur, "x": x, "y": y, "w": w, "h": hh, "ai": ai, "ac": ac})
        syms.append((h, frames))
    if sum(len(frames) for _, frames in syms) != nframes:
        raise ValueError("BILD frame count mismatch")
    nv = u32()
    verts: list[Vertex] = [struct.unpack_from("<6f", d, o[0] + 24 * i) for i in range(nv)]
    o[0] += 24 * nv
    names: dict[int, str] = {}
    for _ in range(u32()):
        h = u32()
        names[h] = st()
    symbols = [(h, names.get(h, hex(h)), frames) for h, frames in syms]
    return {"version": ver, "name": name, "atlases": atlases, "symbols": symbols, "verts": verts}


def write_build(
    path: Path | str,
    name: str,
    atlases: Sequence[str],
    symbols: Iterable[tuple[str, Iterable[BuildFrame]]],
) -> None:
    """Write a build.bin from (symbol name, frames) pairs.

    symbols: list of (symname, [frame dicts with num,dur,x,y,w,h,verts]) where
    verts is a list of (x,y,z,u,v,w) tuples.

    Symbols are written sorted by their hash and frames by their number, the way Klei's
    own compiler writes them: the game looks symbols up assuming that order, and draws
    nothing for a symbol it can't find (missing heads, bodies, ...).
    """
    ordered = sorted(
        ((s, sorted(f, key=lambda fr: fr["num"])) for s, f in symbols), key=lambda sym: kleihash(sym[0])
    )
    out = bytearray(b"BILD")
    nframes = sum(len(f) for _, f in ordered)

    def u32(v: int) -> None:
        out.extend(struct.pack("<I", v))

    def st(s: str) -> None:
        b = s.encode()
        u32(len(b))
        out.extend(b)

    u32(BILD_VERSION)
    u32(len(ordered))
    u32(nframes)
    st(name)
    u32(len(atlases))
    for a in atlases:
        st(a)
    allverts: list[Vertex] = []
    for sname, frames in ordered:
        u32(kleihash(sname))
        u32(len(frames))
        for f in frames:
            out.extend(
                struct.pack(
                    "<II4fII",
                    f["num"],
                    f["dur"],
                    f["x"],
                    f["y"],
                    f["w"],
                    f["h"],
                    len(allverts),
                    len(f["verts"]),
                )
            )
            allverts.extend(f["verts"])
    u32(len(allverts))
    for v in allverts:
        out.extend(struct.pack("<6f", *v))
    u32(len(ordered))
    for sname, _ in ordered:
        u32(kleihash(sname))
        st(sname)
    Path(path).write_bytes(out)
