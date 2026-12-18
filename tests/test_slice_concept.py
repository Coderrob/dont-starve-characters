"""Exercise the concept slicer without game files or an installed character."""

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import character
import dst
import slice_concept
from cutout_concept import MIN_POCKET, large_pockets


class SliceTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve() / "bea"
        self.root.mkdir()
        (self.root.parent / "install.sh").touch()
        (self.root / "character.json").write_text('{"id":"bea"}', encoding="utf-8")
        self.file = self.root / "bea-concept.PNG"
        image = Image.new("RGBA", (240, 340))
        draw = ImageDraw.Draw(image)
        draw.ellipse((20, 20, 219, 217), fill="#f8e9c8")
        draw.rectangle((75, 207, 164, 282), fill="#638474")
        draw.rectangle((95, 275, 104, 308), fill="black")
        draw.rectangle((135, 275, 144, 308), fill="black")
        draw.rectangle((82, 300, 104, 319), fill="white")
        draw.rectangle((135, 300, 157, 319), fill="white")
        image.save(self.file)

    def test_drop_in_and_dry_run(self) -> None:
        with patch.object(character, "REPO", self.root.parent):
            self.assertEqual(dst.main(["slice", "bea", "--dry-run"]), 0)
            out = self.root / "concept-slices"
            self.assertFalse(out.exists())
            self.assertEqual(dst.main(["slice", "bea"]), 0)
        boxes = json.loads((out / "boxes.json").read_text())
        self.assertEqual(boxes["head"][:3], [0, 0, 200])
        self.assertIn("foot_right", boxes)
        self.assertIn("arm_left", boxes)
        self.assertTrue((out / "preview.png").exists())
        self.assertFalse((self.root / "exported").exists())
        self.assertEqual((self.root / "character.json").read_text(), '{"id":"bea"}')
        again = slice_concept.export(self.root, None, out / "layout.json")
        self.assertNotEqual(again, out)
        for name in boxes:
            self.assertEqual((again / f"{name}.png").read_bytes(), (out / f"{name}.png").read_bytes())

    def test_polygon_and_remainder_preserve_alpha(self) -> None:
        layout = self.root / "parts.json"
        layout.write_text('{"badge":[[90,200],[110,200],[100,225]]}', encoding="utf-8")
        out = slice_concept.export(self.root, self.file, layout)
        with Image.open(out / "badge.png") as badge:
            self.assertEqual(badge.size, (21, 26))
            self.assertEqual(badge.getpixel((0, 25))[3], 0)
        with Image.open(out / "remainder.png") as rest:
            self.assertEqual(rest.getpixel((100, 205))[3], 0)
            self.assertEqual(rest.getpixel((100, 50))[3], 255)

    def test_invalid_layout_does_not_publish(self) -> None:
        layout = self.root / "parts.json"
        for data in (
            {},
            {"../head": [[0, 0], [1, 1], [2, 0]]},
            {"arm": [[0, 0], [300, 2], [3, 0]]},
            {"empty": [[0, 0], [2, 2], [0, 3]]},
            {"head": [[0, 0], True, [0, 3]]},
        ):
            layout.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaises(ValueError):
                slice_concept.export(self.root, None, layout)
            self.assertFalse((self.root / "concept-slices").exists())

    def test_opaque_and_ambiguous(self) -> None:
        path = self.root / "bea-concept.jpg"
        with Image.open(self.file) as source:
            canvas = Image.new("RGB", source.size, "#333333")
            canvas.paste(source, mask=source.getchannel("A"))
            canvas.save(path, quality=98)
        with self.assertRaisesRegex(ValueError, "found 2"):
            slice_concept.discover(self.root)
        out = slice_concept.export(self.root, path, None)
        with Image.open(out / "figure.png") as figure:
            self.assertEqual(figure.getpixel((0, 0))[3], 0)
            self.assertLess(figure.width, 240)

    def test_pockets_use_four_connected_pixels_and_include_threshold(self) -> None:
        mask = np.zeros((3, MIN_POCKET + 2), dtype=bool)
        mask[0, :MIN_POCKET] = True
        mask[1, MIN_POCKET] = True
        mask[2, : MIN_POCKET - 1] = True
        kept = large_pockets(mask)
        self.assertEqual(kept.sum(), MIN_POCKET)
        self.assertTrue(kept[0, :MIN_POCKET].all())
