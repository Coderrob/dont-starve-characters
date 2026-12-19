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

    def test_weapon_reach(self) -> None:
        """Measure visible weapon spans in the archive, excluding transparent canvas padding."""
        for name, axis, minimum, maximum in (
            ("winnick_trident", 1, 305, 335),
            ("wheeta_baguette", 1, 245, 275),
            ("watniss_bow", 0, 290, 325),
        ):
            with self.subTest(item=name):
                build, atlases = load_zip(ROOT / name.split("_")[0] / "anim" / f"{name}.zip")
                frame = next(frames[0] for _, sym, frames in build["symbols"] if sym == f"swap_{name}")
                alpha = render_frame(build, atlases, frame).getchannel("A")
                box = alpha.point(lambda a: 255 if a > 100 else 0).getbbox()
                assert box is not None
                span = box[axis + 2] - box[axis]
                self.assertGreaterEqual(span, minimum)
                self.assertLessEqual(span, maximum)
                # The angled bow's lower tip sits behind the hand and rises as the wrist turns.
                self.assertLess(box[3] - frame["h"] / 2 + frame["y"], 120 if axis == 0 else 90)

    def test_bow_faces_target(self) -> None:
        """The firing pose maps positive sprite Y toward Watniss, where the string belongs."""
        build, atlases = load_zip(ROOT / "watniss/anim/watniss_bow.zip")
        frame = next(frames[0] for _, sym, frames in build["symbols"] if sym == "swap_watniss_bow")
        alpha = render_frame(build, atlases, frame).getchannel("A").point(lambda a: 255 if a > 100 else 0)
        x = round(frame["w"] / 2 - frame["x"])
        y = round(frame["h"] / 2 - frame["y"])
        # A clear gap separates the grip from the taut string on the archer's side.
        self.assertIsNone(alpha.crop((x - 2, y + 20, x + 3, y + 40)).getbbox())
        self.assertIsNotNone(alpha.crop((x - 2, y + 40, x + 3, y + 85)).getbbox())
        self.assertIsNone(alpha.crop((x - 2, y - 85, x + 3, y - 40)).getbbox())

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
