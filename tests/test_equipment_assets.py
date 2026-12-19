"""Check what the game can display from the shipped equipment archives."""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from ktex import decode_tex
from verify_build import load_zip, render_frame

HELD = ("wheeta_baguette", "watniss_bow", "winnick_trident", "winnick_trap_basket")


class EquipmentAssets(unittest.TestCase):
    """Check native inventory dimensions and the player's hand attachment."""

    def test_inventory_bounds(self) -> None:
        """Keep the compiled artwork inside the slot with a transparent margin."""
        for name in (*HELD, "watniss_arrow", "watniss_quiver", "wheeta_rock_disguise"):
            with self.subTest(item=name):
                folder = ROOT / name.split("_")[0] / "images/inventoryimages"
                icon = decode_tex((folder / f"{name}.tex").read_bytes())
                self.assertEqual(icon.size, (64, 64))
                bounds = icon.getchannel("A").getbbox()
                assert bounds is not None
                left, top, right, bottom = bounds
                self.assertGreaterEqual(min(left, top, 64 - right, 64 - bottom), 4)

    def test_held_frames(self) -> None:
        """Idle and run use index 1, and weapon actions can request higher indices."""
        for name in HELD:
            with self.subTest(item=name):
                build, atlases = load_zip(ROOT / name.split("_")[0] / "anim" / f"{name}.zip")
                frames = next(frames for _, sym, frames in build["symbols"] if sym == f"swap_{name}")
                covered: set[int] = set()
                for frame in frames:
                    alpha = render_frame(build, atlases, frame).getchannel("A")
                    grip = (round(frame["w"] / 2 - frame["x"]), round(frame["h"] / 2 - frame["y"]))
                    self.assertTrue(alpha.getpixel(grip))
                    covered.update(range(frame["num"], frame["num"] + frame["dur"]))
                self.assertTrue(set(range(9)) <= covered)

    def test_worn_frames(self) -> None:
        """Cover the front, side and rear layers of the quiver and the rock's hide_idle pose."""
        for name, symbol, count in (
            ("watniss_quiver", "swap_body", 13),
            ("wheeta_rock_disguise", "swap_hat", 5),
        ):
            with self.subTest(item=name):
                build, atlases = load_zip(ROOT / name.split("_")[0] / "anim" / f"{name}.zip")
                frames = next(frames for _, sym, frames in build["symbols"] if sym == symbol)
                indices: list[int] = []
                for frame in frames:
                    alpha = render_frame(build, atlases, frame).getchannel("A")
                    self.assertIsNotNone(alpha.getbbox())
                    indices.extend(range(frame["num"], frame["num"] + frame["dur"]))
                self.assertEqual(indices, list(range(count)))
