"""Release regression tests for the two rigs and standard DST UI."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "awesome_isla"
sys.path.insert(0, str(ROOT.parent / "tools"))
import character
import ui
from verify import verify


class IslaAssets(unittest.TestCase):
    def test_release(self):
        self.assertEqual(verify(ROOT, character.config(ROOT)),
                         "verified 219 frames and 12 UI textures and atlases")

    def test_ui_names(self):
        assets = ui.assets(ROOT, ROOT.name)
        for prefix in ("names_", "names_gold_"):
            self.assertEqual(assets[ROOT / "images" / (prefix + "awesome_isla.png")],
                             "awesome_isla.tex")
        self.assertEqual(assets[ROOT / "bigportraits/awesome_isla_none.png"],
                         "awesome_isla_none_oval.tex")


if __name__ == "__main__":
    unittest.main()
