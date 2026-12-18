"""Build only Dr Wholly's head and hair symbols, using Isla's idle transforms."""

import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
sys.path[:0] = [str(REPO / "tools"), str(REPO / "awesome_isla/tools")]

import hair_split  # noqa: E402
from make_isla_art import move_long_hair  # noqa: E402
from sprites import SpriteSet  # noqa: E402

SYMBOLS = ("headbase", "headbase_hat", "hairpigtails")
POSES = range(3)
SOURCE = ROOT / "tools/concept"
OUTPUT = ROOT / "tools/hair"


def apply(parts: SpriteSet) -> None:
    """Apply the nine frames directly to a full player SpriteSet before saving."""
    for symbol in SYMBOLS[:2]:
        for index in POSES:
            with Image.open(SOURCE / f"{symbol}-{index}.png") as image:
                parts.replace(symbol, index, image.convert("RGBA"))
    # Protect the pointed profile and allow extra travel beneath the wide collar.
    previous = hair_split.FACE_GROW, hair_split.CENTRE_OVERLAP
    try:
        hair_split.FACE_GROW, hair_split.CENTRE_OVERLAP = 8, 40
        move_long_hair(parts)
    finally:
        hair_split.FACE_GROW, hair_split.CENTRE_OVERLAP = previous


def build() -> None:
    """Export the selected sprites and their adjusted Spriter pivots."""
    template = REPO / "tools/templates/esctemplate_parts/esctemplate.scml"
    parts = SpriteSet(template)
    apply(parts)
    # Publish only these symbols. Never ship the starter character's other layers.
    with TemporaryDirectory() as tmp:
        stage = Path(tmp) / "hair"
        parts.save(stage)
        document = ET.parse(stage / "hair.scml")  # noqa: S314 - just saved from our local template
        root = document.getroot()
        for child in list(root):
            if child.tag != "folder" or child.get("name") not in SYMBOLS:
                root.remove(child)
                continue
            for frame in list(child):
                if int(frame.attrib["id"]) not in POSES:
                    child.remove(frame)
        ET.indent(document)
        document.write(stage / "hair.scml", encoding="utf-8", xml_declaration=True)
        SpriteSet(stage / "hair.scml").save(OUTPUT)


if __name__ == "__main__":
    build()
