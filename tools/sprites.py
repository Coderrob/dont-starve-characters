"""Shared artwork operations for character generators using Spriter templates."""
import math
import re
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
from PIL import Image

from build_anim import load_parts


def recolor(image, reference, target, tolerance=60):
    """Remap the black-to-reference ramp while retaining ink and transparency."""
    a = np.asarray(image.convert("RGBA")).astype(np.float32)
    rgb = a[:, :, :3]
    r = np.array(reference, np.float32)
    if not r.any():
        raise ValueError("The reference color for a ramp must be non-black")
    t = np.clip((rgb @ r) / (r @ r), 0, 1.15)
    resid = np.linalg.norm(rgb - t[:, :, None] * r, axis=2)
    mask = (resid < tolerance) & (t > 0.35) & (a[:, :, 3] > 0)
    new = np.clip(t[:, :, None] * np.array(target, np.float32), 0, 255)
    rgb[mask] = new[mask]
    return Image.fromarray(a.astype(np.uint8), "RGBA")


def compose(layers):
    """Composite (image, pixel pivot) layers, returning the result and its pivot."""
    x0 = min(-p[0] for _, p in layers)
    y0 = min(-p[1] for _, p in layers)
    x1 = max(im.width - p[0] for im, p in layers)
    y1 = max(im.height - p[1] for im, p in layers)
    out = Image.new("RGBA", (math.ceil(x1 - x0), math.ceil(y1 - y0)))
    for im, p in layers:
        out.alpha_composite(im, (round(-p[0] - x0), round(-p[1] - y0)))
    return out, (-x0, -y0)


class SpriteSet:
    """Template frames indexed by (symbol, frame number), with top-left pixel pivots.

    Use replace() for individual drawings or transform() for a whole symbol.
    Unmodified frames are copied byte for byte, including unusual rig poses.
    """

    def __init__(self, scml):
        self.scml = Path(scml)
        parts = load_parts(self.scml.parent, self.scml)
        self._frames = {(p["symbol"], p["num"]): p for p in parts}
        self._edited = set()
        self._geometry = {}

    def indices(self, symbol):
        ids = sorted(i for name, i in self._frames if name == symbol)
        if not ids:
            raise ValueError(f"{self.scml}: missing symbol {symbol!r}")
        return ids

    def image(self, symbol, index):
        return self._frames[symbol, index]["img"]

    def pivot(self, symbol, index):
        p = self._frames[symbol, index]
        return p["px"] * p["img"].width, (1 - p["py"]) * p["img"].height

    def replace(self, symbol, index, image, pivot=None):
        """Keep the existing pixel pivot on resize unless given a new one."""
        p = self._frames[symbol, index]
        if pivot is not None or image.size != p["img"].size:
            x, y = pivot if pivot is not None else self.pivot(symbol, index)
            if not math.isfinite(x) or not math.isfinite(y) or min(image.size) <= 0:
                raise ValueError(f"{p['path']}: invalid pivot or size")
            px, py = f"{x / image.width:.6f}", f"{1 - y / image.height:.6f}"
            p.update(px=float(px), py=float(py))
            self._geometry[p["path"]] = dict(width=str(image.width), height=str(image.height),
                                             pivot_x=px, pivot_y=py)
        p["img"] = image
        self._edited.add(p["path"])

    def transform(self, symbol, fn):
        """Apply fn(image, frame_number) to each frame, in numeric order."""
        for i in self.indices(symbol):
            self.replace(symbol, i, fn(self.image(symbol, i), i))

    def clear(self, symbol):
        """Hide a symbol while preserving all its references and pivots."""
        self.transform(symbol, lambda image, i: Image.new("RGBA", image.size))

    def save(self, destination):
        dst = Path(destination)
        if dst.resolve() == self.scml.parent.resolve():
            raise ValueError("Sprite output must be separate from the template")

        # Keep the editor's original XML formatting and animation timelines.
        # Reserialize only file entries whose geometry actually changed.
        pending = self._geometry.copy()

        def resize(match):
            tag = match.group()
            closed = tag.endswith("/>")
            entry = ET.fromstring(tag if closed else tag + "</file>")
            attrs = pending.pop(entry.get("name", "").replace("\\", "/"), None)
            if not attrs:
                return tag
            entry.attrib.update(attrs)
            updated = ET.tostring(entry, encoding="unicode")
            if tag.endswith(" />"):
                return updated
            return updated.removesuffix(" />") + ("/>" if closed else ">")

        xml = re.sub(r"<file\b[^>]*>", resize, self.scml.read_text(encoding="utf-8"))
        if pending:
            raise ValueError(f"{self.scml}: unresolved frames {list(pending)}")
        for p in self._frames.values():
            path = dst / p["path"]
            path.parent.mkdir(parents=True, exist_ok=True)
            if p["path"] in self._edited:
                p["img"].save(path)
            else:
                shutil.copyfile(self.scml.parent / p["path"], path)
        (dst / (dst.name + ".scml")).write_text(xml, encoding="utf-8")
