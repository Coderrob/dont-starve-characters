"""Exercise the shared compiler using an independent miniature Spriter export."""

import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from build_anim import ATLAS, build, load_parts
from verify_build import load_zip, render_frame, verify


class CharacterBuild(unittest.TestCase):
    """Tests for compiling and verifying a build archive from a tiny Spriter export."""

    def setUp(self) -> None:
        """Create a one-sprite export, its Spriter file and an animation bank in a temporary folder."""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.folder = root / "example"
        self.archive = root / "anim" / "example.zip"
        self.scml = self.folder / "example.scml"
        self.bank = root / "example_anim.bin"
        self.bank.write_bytes(b"ANIM test")
        self.sprite = self.folder / "hand" / "glove-7.png"
        self.sprite.parent.mkdir(parents=True)
        Image.new("RGBA", (8, 8), (255, 0, 0, 128)).save(self.sprite)
        self.entry = """<file height="8" name="hand/glove-7.png"
                              width="8" pivot_y="-0.5" id="1" pivot_x="1.25" />"""
        self.write_scml(self.entry)

    def write_scml(self, entries: str) -> None:
        """Write the Spriter file with the given file entries."""
        self.scml.write_text(f"<spriter_data><folder>{entries}</folder></spriter_data>", encoding="utf-8")

    def compile(self, bank: Path | str | None = None) -> None:
        """Compile the test export into the archive, with an optional animation bank."""
        build(self.folder, self.scml, "example", self.archive, bank)

    def test_round_trip(self) -> None:
        """Check that a build is repeatable, verifies, decodes to the right frame and draws back."""
        self.compile(str(self.bank))
        data = self.archive.read_bytes()
        self.compile(self.bank)
        self.assertEqual(self.archive.read_bytes(), data)
        self.assertEqual(verify(self.archive, self.folder, anim_bin=self.bank), 1)
        geometry, atlases = load_zip(self.archive)
        self.assertEqual(geometry["name"], "example")
        _, name, frames = geometry["symbols"][0]
        self.assertEqual(name, "hand")
        frame = frames[0]
        self.assertEqual(frame["dur"], 1)
        self.assertEqual((frame["num"], frame["x"], frame["y"]), (7, -6, -8))
        rendered = render_frame(geometry, atlases, frame)
        self.assertEqual(rendered.getchannel("A").getextrema(), (128, 128))

    def test_sprite_pose(self) -> None:
        """Rotating and enlarging a frame also transforms its off-centre grip."""
        self.write_scml(self.entry.replace("<file ", '<file dst_scale="2" dst_angle="90" '))
        self.compile()
        geometry, _ = load_zip(self.archive)
        frame = geometry["symbols"][0][2][0]
        self.assertEqual((frame["w"], frame["h"]), (16, 16))
        self.assertAlmostEqual(frame["x"], -16)
        self.assertAlmostEqual(frame["y"], 12)
        for invalid in ('dst_scale="0"', 'dst_scale="inf"', 'dst_angle="nan"'):
            self.write_scml(self.entry.replace("<file ", f"<file {invalid} "))
            with self.assertRaisesRegex(ValueError, "invalid dst_scale or dst_angle"):
                self.compile()

    def test_sprite_duration(self) -> None:
        """Keep the full requested frame range in build.bin and reject empty ranges."""
        self.write_scml(self.entry.replace("<file ", '<file dst_duration="9" '))
        self.compile()
        geometry, _ = load_zip(self.archive)
        self.assertEqual(geometry["symbols"][0][2][0]["dur"], 9)
        self.write_scml(self.entry.replace("<file ", '<file dst_duration="0" '))
        with self.assertRaisesRegex(ValueError, "invalid dst_duration"):
            self.compile()

    def test_build_only_and_transparent_frame(self) -> None:
        """Check that a fully transparent frame builds and verifies, with no anim.bin without a bank."""
        Image.new("RGBA", (8, 8)).save(self.sprite)
        self.compile()
        self.assertEqual(verify(self.archive, self.folder), 1)
        with ZipFile(self.archive) as archive:
            self.assertCountEqual(archive.namelist(), ["build.bin", "atlas-0.tex"])

    def test_stale_assets(self) -> None:
        """Check that verify fails when the bank, the Spriter file or a sprite changes after the build."""
        self.compile(self.bank)
        self.bank.write_bytes(b"ANIM changed")
        with self.assertRaisesRegex(ValueError, "anim.bin"):
            verify(self.archive, self.folder, anim_bin=self.bank)
        self.write_scml(self.entry.replace("1.25", "1.5"))
        with self.assertRaisesRegex(ValueError, "build.bin"):
            verify(self.archive, self.folder)
        self.write_scml(self.entry)
        Image.new("RGBA", (8, 8), (0, 255, 0, 128)).save(self.sprite)
        with self.assertRaisesRegex(ValueError, "atlas-0.tex"):
            verify(self.archive, self.folder)

    def test_unregistered_sprite_and_extra_archive_member(self) -> None:
        """Check that verify fails for an extra archive member and for a sprite the Spriter file lacks."""
        self.compile()
        with ZipFile(self.archive, "a") as z:
            z.writestr("old.tex", b"stale")
        with self.assertRaisesRegex(ValueError, "old.tex"):
            verify(self.archive, self.folder)
        self.compile()
        Image.new("RGBA", (8, 8)).save(self.sprite.with_name("glove-8.png"))
        with self.assertRaisesRegex(ValueError, "glove-8.png"):
            verify(self.archive, self.folder)

    def test_invalid_scml(self) -> None:
        """Check that Spriter files with missing, repeated, badly named or wrong file entries are rejected."""
        for entries in (
            "",
            self.entry * 2,
            self.entry.replace("glove-7", "glove"),
            self.entry.replace("hand/", "../"),
            self.entry.replace("1.25", "nan"),
            self.entry.replace('width="8"', 'width="10"'),
        ):
            with self.subTest(entries=entries), self.assertRaises(ValueError):
                self.write_scml(entries)
                load_parts(self.folder, self.scml)

    def test_oversized_frame(self) -> None:
        """Check that a frame bigger than the atlas is refused."""
        self.write_scml(self.entry.replace('width="8"', f'width="{ATLAS + 1}"'))
        Image.new("RGBA", (ATLAS + 1, 8), "white").save(self.sprite)
        with self.assertRaisesRegex(ValueError, "atlas"):
            self.compile()

    def test_missing_bank_preserves_previous_build(self) -> None:
        """Check that a build with a missing bank fails and leaves the earlier archive untouched."""
        self.compile()
        previous = self.archive.read_bytes()
        with self.assertRaises(FileNotFoundError):
            self.compile(self.folder / "missing.bin")
        self.assertEqual(self.archive.read_bytes(), previous)


if __name__ == "__main__":
    unittest.main()
