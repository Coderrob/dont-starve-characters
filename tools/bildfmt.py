"""Reader/writer for Klei BILD (build.bin) version 6."""
import struct


def kleihash(s):
    h = 0
    for c in s.lower():
        h = (ord(c) + (h << 6) + (h << 16) - h) & 0xFFFFFFFF
    return h


def read_build(path):
    with open(path, "rb") as f:
        return decode_build(f.read())


def decode_build(d):
    """Read a build.bin payload directly from a game archive."""
    if d[:4] != b"BILD":
        raise ValueError("Invalid BILD signature")
    o = [4]

    def u32():
        v = struct.unpack_from("<I", d, o[0])[0]
        o[0] += 4
        return v

    def st():
        n = u32()
        s = d[o[0]:o[0] + n].decode()
        o[0] += n
        return s

    ver = u32()
    if ver != 6:
        raise ValueError(f"Unsupported BILD version {ver}")
    nsym = u32()
    nframes = u32()
    name = st()
    atlases = [st() for _ in range(u32())]
    syms = []
    for _ in range(nsym):
        h = u32()
        frames = []
        for _ in range(u32()):
            fn, dur = struct.unpack_from("<II", d, o[0])
            x, y, w, hh = struct.unpack_from("<4f", d, o[0] + 8)
            ai, ac = struct.unpack_from("<II", d, o[0] + 24)
            o[0] += 32
            frames.append(dict(num=fn, dur=dur, x=x, y=y, w=w, h=hh, ai=ai, ac=ac))
        syms.append([h, frames])
    if sum(len(frames) for _, frames in syms) != nframes:
        raise ValueError("BILD frame count mismatch")
    nv = u32()
    verts = [struct.unpack_from("<6f", d, o[0] + 24 * i) for i in range(nv)]
    o[0] += 24 * nv
    names = {}
    for _ in range(u32()):
        h = u32()
        names[h] = st()
    for s in syms:
        s.insert(1, names.get(s[0], hex(s[0])))
    return dict(version=ver, name=name, atlases=atlases, symbols=syms, verts=verts)


def write_build(path, name, atlases, symbols):
    """symbols: list of (symname, [frame dicts with num,dur,x,y,w,h,verts]) where
    verts is a list of (x,y,z,u,v,w) tuples.

    Symbols are written sorted by their hash and frames by their number, the way Klei's
    own compiler writes them: the game looks symbols up assuming that order, and draws
    nothing for a symbol it can't find (missing heads, bodies, ...)."""
    symbols = sorted(((s, sorted(f, key=lambda fr: fr["num"])) for s, f in symbols),
                     key=lambda sym: kleihash(sym[0]))
    out = bytearray(b"BILD")
    nframes = sum(len(f) for _, f in symbols)

    def u32(v):
        out.extend(struct.pack("<I", v))

    def st(s):
        b = s.encode()
        u32(len(b))
        out.extend(b)

    u32(6)
    u32(len(symbols))
    u32(nframes)
    st(name)
    u32(len(atlases))
    for a in atlases:
        st(a)
    allverts = []
    for sname, frames in symbols:
        u32(kleihash(sname))
        u32(len(frames))
        for f in frames:
            out.extend(struct.pack("<II4fII", f["num"], f["dur"], f["x"], f["y"], f["w"], f["h"],
                                   len(allverts), len(f["verts"])))
            allverts.extend(f["verts"])
    u32(len(allverts))
    for v in allverts:
        out.extend(struct.pack("<6f", *v))
    u32(len(symbols))
    for sname, _ in symbols:
        u32(kleihash(sname))
        st(sname)
    with open(path, "wb") as f:
        f.write(out)
