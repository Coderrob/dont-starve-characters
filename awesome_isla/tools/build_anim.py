"""Compile an exported/<char>/ Spriter folder into a DST character anim zip.

Does what Klei's autocompiler does for a character build (build.bin + atlas
textures), without needing Don't Starve Mod Tools installed.

usage: python build_anim.py <exported_dir> <scml> <build_name> <out_zip> [anim.bin]
"""
import os
import re
import sys
import tempfile
import zipfile

from PIL import Image

from bildfmt import write_build
from ktex import write_tex

ATLAS = 2048
GAP = 4  # keep parts in separate 4x4 DXT blocks so they never bleed


def _r4(v):
    return (v + 3) // 4 * 4


def load_parts(exported_dir, scml_path):
    scml = open(scml_path, encoding="utf-8").read()
    parts = []
    for m in re.finditer(r'<file id="\d+" name="([^"]+)" width="(\d+)" height="(\d+)" '
                         r'pivot_x="([^"]+)" pivot_y="([^"]+)"', scml):
        rel, w, h, px, py = m.groups()
        folder, fname = rel.split("/")
        num = re.search(r"-(\d+)\.png$", fname)
        if not num:
            continue
        img = Image.open(os.path.join(exported_dir, rel)).convert("RGBA")
        assert img.size == (int(w), int(h)), rel
        bb = img.getchannel("A").point(lambda a: 255 if a > 2 else 0).getbbox()
        if bb is None:
            bb = (0, 0, 2, 2)
        l, t, r, b = max(bb[0] - 1, 0), max(bb[1] - 1, 0), min(bb[2] + 1, img.width), min(bb[3] + 1, img.height)
        parts.append(dict(symbol=folder, num=int(num.group(1)), img=img, px=float(px), py=float(py),
                          rect=(l, t, r, b), crop=img.crop((l, t, r, b))))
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
    with tempfile.TemporaryDirectory() as tmp:
        write_build(os.path.join(tmp, "build.bin"), build_name, names, sym_list)
        for n, a in zip(names, atlases):
            write_tex(a["img"], os.path.join(tmp, n))
        with zipfile.ZipFile(out_zip, "w", zipfile.ZIP_DEFLATED) as z:
            if anim_bin:
                z.writestr("anim.bin", open(anim_bin, "rb").read())
            z.writestr("build.bin", open(os.path.join(tmp, "build.bin"), "rb").read())
            for n in names:
                z.writestr(n, open(os.path.join(tmp, n), "rb").read())
    return parts, atlases


if __name__ == "__main__":
    a = sys.argv[1:]
    build(a[0], a[1], a[2], a[3], a[4] if len(a) > 4 else None)
    print("wrote", a[3])
