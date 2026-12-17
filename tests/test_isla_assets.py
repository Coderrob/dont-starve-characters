"""Release regression tests for the two rigs and standard DST UI."""

import sys
import unittest
from pathlib import Path
from typing import cast

ROOT = Path(__file__).resolve().parents[1] / "awesome_isla"
sys.path.insert(0, str(ROOT.parent / "tools"))
import character
import ui
from verify import verify
from verify_build import load_zip, render_frame


class IslaAssets(unittest.TestCase):
    def test_shock_sockets_stay_dark_and_opaque(self) -> None:
        build, atlases = load_zip(ROOT / "anim/awesome_isla.zip")
        symbols = {name: frames for _, name, frames in build["symbols"]}
        for name in ("headbase", "headbase_hat"):
            with self.subTest(symbol=name):
                poses = {frame["num"]: frame for frame in symbols[name]}
                for key in ("x", "y", "w", "h"):
                    self.assertAlmostEqual(poses[0][key], poses[3][key], places=3)
                shock = render_frame(build, atlases, poses[3])
                # Hair highlights used to show through the hollow eye sockets.
                for x in (123, 189):
                    socket = shock.crop((x - 16, 185, x + 16, 213))
                    # An RGBA image gives one (min, max) pair per band.
                    bands = cast("tuple[tuple[int, int], ...]", socket.getextrema())
                    red, green, blue, alpha = bands
                    self.assertGreater(alpha[0], 240)
                    self.assertLess(max(red[1], green[1], blue[1]), 40)

    def test_release(self) -> None:
        self.assertEqual(
            verify(ROOT, character.config(ROOT)),
            "verified 219 frames and 12 UI textures and atlases, and 7 shared Lua files",
        )

    def test_ui_names(self) -> None:
        assets = ui.assets(ROOT, ROOT.name)
        for prefix in ("names_", "names_gold_"):
            self.assertEqual(assets[ROOT / "images" / (prefix + "awesome_isla.png")], "awesome_isla.tex")
        self.assertEqual(assets[ROOT / "bigportraits/awesome_isla_none.png"], "awesome_isla_none_oval.tex")


if __name__ == "__main__":
    unittest.main()
