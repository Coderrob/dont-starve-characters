"""Check the neck joint of the compiled player sprites in a side-facing idle pose."""

import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from verify_build import load_zip, render_frame


class ProfileAssets(unittest.TestCase):
    """Protect the fit of both normal and hat profiles."""

    def test_neck_overlap(self) -> None:
        """Keep a band of overlap so a slight tilt cannot separate the head and shirt."""
        for name in ("awesome_isla", "dr_wholly", "watniss", "wheeta", "winnick"):
            self._check_profile(name)

    def _check_profile(self, name: str) -> None:
        build, atlases = load_zip(ROOT / name / "anim" / f"{name}.zip")
        symbols = {sym: frames for _, sym, frames in build["symbols"]}

        def pixels(symbol: str, index: int, dx: int, dy: int) -> set[tuple[int, int]]:
            frame = next(f for f in symbols[symbol] if f["num"] == index)
            image = render_frame(build, atlases, frame)
            y, x = np.where(np.asarray(image.getchannel("A")) > 127)
            x += dx + round(frame["x"] - frame["w"] / 2)
            y += dy + round(frame["y"] - frame["h"] / 2)
            return set(zip(x.tolist(), y.tolist(), strict=True))

        # In side idle the head pivot sits 11 pixels right and 77 above the torso.
        torso = pixels("torso", 3, 0, 0)
        for head in ("headbase", "headbase_hat"):
            with self.subTest(character=name, symbol=head):
                joint = pixels(head, 1, 11, -77) & torso
                self.assertGreaterEqual(len({y for _, y in joint}), 10)
