"""Exercise the shared generator helpers against a synthetic Spriter rig."""

import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from sprites import SpriteSet, compose, recolor


class SpriteTests(unittest.TestCase):
    """Tests for recolouring, composing and saving sprite frames."""

    def test_recolor_keeps_ink_and_alpha(self) -> None:
        """Check that recolour changes only the main colour and keeps dark ink and transparency."""
        original = Image.new("RGBA", (3, 1))
        original.putdata([(0, 0, 0, 255), (240, 0, 0, 130), (240, 0, 0, 0)])
        result = recolor(original, (240, 0, 0), (0, 40, 120))
        self.assertEqual(result.getpixel((0, 0)), (0, 0, 0, 255))
        self.assertEqual(result.getpixel((1, 0)), (0, 40, 120, 130))
        self.assertEqual(result.getpixel((2, 0)), (240, 0, 0, 0))

    def test_compose_aligns_different_pivots(self) -> None:
        """Check that compose lines images up on their pivots and returns the combined pivot."""
        image, pivot = compose(
            [(Image.new("RGBA", (4, 4), "red"), (2, 2)), (Image.new("RGBA", (3, 3), "blue"), (0, 3))]
        )
        self.assertEqual(image.size, (5, 5))
        self.assertEqual(pivot, (2, 3))
        self.assertEqual(image.getpixel((0, 4)), (255, 0, 0, 255))
        self.assertEqual(image.getpixel((4, 0)), (0, 0, 255, 255))

    def test_generate_roundtrip(self) -> None:
        """Check that edited frames save to a new folder, load back with their pivots and keep the rest."""
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "base"
            out = Path(tmp) / "another_character"
            (source / "coat").mkdir(parents=True)
            for i in (0, 3, 5):
                Image.new("RGBA", (4, 4), "red").save(source / "coat" / f"pose-{i}.png")
            scml = source / "template.scml"
            scml.write_text(
                """<spriter_data><folder id="0">
                <file id="0" width="4" name="coat/pose-0.png" height="4" pivot_x=".5" pivot_y=".25"/>
                <file id="1" width="4" name="coat/pose-5.png" height="4"></file>
                <file id="2" width="4" name="coat/pose-3.png" height="4" />
            </folder><entity id="0" name="unchanged"/></spriter_data>""",
                encoding="utf-8",
            )
            frames = SpriteSet(scml)
            self.assertEqual(frames.indices("coat"), [0, 3, 5])
            frames.replace("coat", 0, Image.new("RGBA", (8, 8)))
            frames.replace("coat", 5, Image.new("RGBA", (8, 8)), (-2, 10))
            with self.assertRaises(ValueError):
                frames.save(source)
            frames.save(out)
            output = out / "another_character.scml"
            loaded = SpriteSet(output)
            self.assertEqual(loaded.pivot("coat", 0), (2, 3))
            self.assertEqual(loaded.pivot("coat", 5), (-2, 10))
            self.assertEqual(
                (source / "coat/pose-3.png").read_bytes(), (out / "coat/pose-3.png").read_bytes()
            )
            self.assertIn('<entity id="0" name="unchanged"/>', output.read_text(encoding="utf-8"))
            loaded.clear("coat")
            self.assertIsNone(loaded.image("coat", 3).getbbox())


if __name__ == "__main__":
    unittest.main()
