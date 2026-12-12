"""Render frames back out of a build zip and compare against source PNGs."""
import sys
import zipfile
import os
import tempfile

import numpy as np
from PIL import Image

from bildfmt import read_build
from ktex import read_tex, unpremultiply


def render_frame(build, atlases, frame):
    vs = build["verts"][frame["ai"]: frame["ai"] + frame["ac"]]
    W, H = int(round(frame["w"])), int(round(frame["h"]))
    canvas = Image.new("RGBA", (W, H))
    x0c, y0c = frame["x"] - frame["w"] / 2, frame["y"] - frame["h"] / 2
    for i in range(0, len(vs), 3):
        tri = vs[i:i + 3]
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
    tmp = tempfile.mkdtemp()
    zipfile.ZipFile(path).extractall(tmp)
    b = read_build(os.path.join(tmp, "build.bin"))
    ats = [unpremultiply(read_tex(os.path.join(tmp, a))) for a in b["atlases"]]
    return b, ats


if __name__ == "__main__":
    zp, exported = sys.argv[1], sys.argv[2]
    b, ats = load_zip(zp)
    worst = 0
    for h, name, frames in b["symbols"]:
        for f in frames:
            src = os.path.join(exported, name, "%s-%d.png" % (name, f["num"]))
            img = np.asarray(Image.open(src).convert("RGBA")).astype(int)
            out = np.asarray(render_frame(b, ats, f)).astype(int)
            if out.shape != img.shape:
                print("SHAPE", name, f["num"], out.shape, img.shape)
                continue
            err = np.abs(out[:, :, 3] - img[:, :, 3]).mean()
            worst = max(worst, err)
            if err > 3:
                print("alpha err", name, f["num"], round(err, 2))
    print(b["name"], "symbols", len(b["symbols"]), "worst mean alpha err", round(worst, 3))
