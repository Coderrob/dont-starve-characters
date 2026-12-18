"""Shared artwork operations for character generators using Spriter templates."""

import math
import re
import shutil
import xml.etree.ElementTree as ET
from collections.abc import Callable, Sequence
from pathlib import Path

import numpy as np
from PIL import Image

from build_anim import Part, load_parts

# Pixels darker than this fraction of the reference colour are ink, not part of the ramp.
MIN_RAMP = 0.35


def recolor(
    image: Image.Image, reference: Sequence[float], target: Sequence[float], tolerance: float = 60
) -> Image.Image:
    """Remap the black-to-reference ramp while retaining ink and transparency."""
    a = np.asarray(image.convert("RGBA")).astype(np.float32)
    rgb = a[:, :, :3]
    r = np.array(reference, np.float32)
    if not r.any():
        raise ValueError("The reference color for a ramp must be non-black")
    t = np.clip((rgb @ r) / (r @ r), 0, 1.15)
    resid = np.linalg.norm(rgb - t[:, :, None] * r, axis=2)
    mask = (resid < tolerance) & (t > MIN_RAMP) & (a[:, :, 3] > 0)
    new = np.clip(t[:, :, None] * np.array(target, np.float32), 0, 255)
    rgb[mask] = new[mask]
    return Image.fromarray(a.astype(np.uint8), "RGBA")


def compose(
    layers: Sequence[tuple[Image.Image, tuple[float, float]]],
) -> tuple[Image.Image, tuple[float, float]]:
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

    def __init__(self, scml: Path | str) -> None:
        """Load every frame the Spriter file lists, with its image and pivot; nothing is edited yet."""
        self.scml = Path(scml)
        parts = load_parts(self.scml.parent, self.scml)
        self._frames: dict[tuple[str, int], Part] = {(p["symbol"], p["num"]): p for p in parts}
        self._edited: set[str] = set()
        self._geometry: dict[str, dict[str, str]] = {}

    def indices(self, symbol: str) -> list[int]:
        """Return the sorted frame numbers of SYMBOL, or raise ValueError if there are none."""
        ids = sorted(i for name, i in self._frames if name == symbol)
        if not ids:
            raise ValueError(f"{self.scml}: missing symbol {symbol!r}")
        return ids

    def image(self, symbol: str, index: int) -> Image.Image:
        """Return the image of one frame of SYMBOL."""
        return self._frames[symbol, index]["img"]

    def pivot(self, symbol: str, index: int) -> tuple[float, float]:
        """Return a frame's pivot in pixels from its top-left corner (y counted down)."""
        p = self._frames[symbol, index]
        return p["px"] * p["img"].width, (1 - p["py"]) * p["img"].height

    def replace(
        self, symbol: str, index: int, image: Image.Image, pivot: tuple[float, float] | None = None
    ) -> None:
        """Keep the existing pixel pivot on resize unless given a new one."""
        p = self._frames[symbol, index]
        if pivot is not None or image.size != p["img"].size:
            x, y = pivot if pivot is not None else self.pivot(symbol, index)
            if not math.isfinite(x) or not math.isfinite(y) or min(image.size) <= 0:
                raise ValueError(f"{p['path']}: invalid pivot or size")
            px, py = f"{x / image.width:.6f}", f"{1 - y / image.height:.6f}"
            p.update({"px": float(px), "py": float(py)})
            self._geometry[p["path"]] = {
                "width": str(image.width),
                "height": str(image.height),
                "pivot_x": px,
                "pivot_y": py,
            }
        p["img"] = image
        self._edited.add(p["path"])

    def transform(self, symbol: str, fn: Callable[[Image.Image, int], Image.Image]) -> None:
        """Apply fn(image, frame_number) to each frame, in numeric order."""
        for i in self.indices(symbol):
            self.replace(symbol, i, fn(self.image(symbol, i), i))

    def clear(self, symbol: str) -> None:
        """Hide a symbol while preserving all its references and pivots."""
        self.transform(symbol, lambda image, _i: Image.new("RGBA", image.size))

    def save(self, destination: Path | str) -> None:
        """Write the edited frames and a copy of the Spriter file to DESTINATION.

        Only file entries whose size or pivot changed are rewritten; the rest of the XML is kept as is.
        Raise ValueError if DESTINATION is the template's own folder.
        """
        dst = Path(destination)
        if dst.resolve() == self.scml.parent.resolve():
            raise ValueError("Sprite output must be separate from the template")

        # Keep the editor's original XML formatting and animation timelines.
        # Reserialize only file entries whose geometry actually changed.
        pending = self._geometry.copy()

        def resize(match: re.Match[str]) -> str:
            tag = match.group()
            closed = tag.endswith("/>")
            entry = ET.fromstring(tag if closed else tag + "</file>")  # noqa: S314 - a tag of the repo's own Spriter file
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
