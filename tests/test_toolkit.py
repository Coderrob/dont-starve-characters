"""Integration checks for the shared character pipeline using small independent mods."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

from PIL import Image

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))
import character
import ui
from build import build
from verify import check_registration, verify


class Toolkit(unittest.TestCase):
    """Tests for the build and verify tools on small generated mods."""

    def setUp(self) -> None:
        """Create a temporary repository with one small mod."""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name).resolve()
        self.root = self.make_mod("brave_bea")

    def make_mod(self, name: str) -> Path:
        """Create a mod folder with a one-sprite rig per build and placeholder UI images, and return it."""
        root = self.repo / name
        root.mkdir()
        (root / "character.json").write_text(json.dumps({"id": name}), encoding="utf-8")
        for folder, _, _ in character.builds(root, {"id": name}):
            sprite = folder / "head" / "head-0.png"
            sprite.parent.mkdir(parents=True)
            Image.new("RGBA", (8, 8), "navy").save(sprite)
            (folder / (folder.name + ".scml")).write_text(
                '<spriter_data><folder><file name="head/head-0.png" width="8" height="8" '
                'pivot_x="0.5" pivot_y="0.3"/></folder></spriter_data>',
                encoding="utf-8",
            )
        for png in ui.assets(root, name):
            png.parent.mkdir(parents=True, exist_ok=True)
            Image.new("RGBA", (16, 16), "purple").save(png)
        return root

    def test_cli_finished_art(self) -> None:
        """Check that build.py and verify.py run from the command line and catch stale files."""
        # No character plugin, custom font or concept painting required.
        for script in ("build", "verify"):
            run = subprocess.run(  # noqa: S603 - fixed argument list: this Python running the toolkit's own scripts
                [sys.executable, str(TOOLS / (script + ".py")), str(self.root)],
                cwd=self.repo,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertIn("verified 2 frames", run.stdout)
        self.assertIn('name="brave_bea.tex"', (self.root / "images/names_gold_brave_bea.xml").read_text())
        config = character.config(self.root)
        self.assertIn("0 files updated", build(self.root, config))
        (self.root / "modicon.tex").write_bytes(b"stale")
        with self.assertRaisesRegex(ValueError, "modicon.tex"):
            verify(self.root, config)

    def test_generated_ui_and_custom_bank(self) -> None:
        """Check that UI images come from the painting and that a custom bank goes into the ghost archive."""
        root = self.root
        bank = root / "custom.bin"
        bank.write_bytes(b"ANIM custom")
        Image.new("RGBA", (30, 35), "orange").save(root / "painting.png")
        settings = {
            "id": root.name,
            "banks": {"ghost": bank.name},
            "ui": {"figure": "painting.png", "ghost": "painting.png", "head_box": [3, 2, 20, 25]},
        }
        (root / "character.json").write_text(json.dumps(settings))
        build(root, character.config(root))
        with ZipFile(root / "anim/ghost_brave_bea_build.zip") as archive:
            self.assertEqual(archive.read("anim.bin"), bank.read_bytes())
        with Image.open(root / "modicon.png") as icon:
            self.assertEqual(icon.size, (128, 128))
            self.assertEqual(icon.getpixel((64, 64)), (255, 165, 0, 255))

    def test_failed_build_preserves_previous_release(self) -> None:
        """Check that a build that fails leaves the earlier release files untouched and writes no new ones."""
        previous = self.root / "anim/brave_bea.zip"
        previous.parent.mkdir()
        previous.write_bytes(b"previous")
        (self.root / "modicon.png").unlink()
        with self.assertRaises(FileNotFoundError):
            build(self.root, character.config(self.root))
        self.assertEqual(previous.read_bytes(), b"previous")
        self.assertFalse((self.root / "anim/ghost_brave_bea_build.zip").exists())

    def test_registration_requires_an_active_asset_declaration(self) -> None:
        """Check that only a real Asset line registers an asset, not a comment or another call."""
        (self.root / "modinfo.lua").write_text("icon = 'modicon.tex'")
        main = self.root / "modmain.lua"
        declaration = "Asset( 'ATLAS', 'images/avatar.xml' )"
        paths = [self.root / "images/avatar.xml", self.root / "modicon.tex"]
        main.write_text("-- " + declaration + "\nAddMinimapAtlas('images/avatar.xml')")
        with self.assertRaisesRegex(ValueError, "avatar.xml"):
            check_registration(self.root, paths)
        main.write_text(declaration)
        check_registration(self.root, paths)

    def test_all_discovers_only_configured_folders_and_reports_failures(self) -> None:
        """Check that --all runs for each character folder, skips others and exits 1 when one fails."""
        bad = self.make_mod("broken")
        (bad / "character.json").write_text('{"id":"wrong"}')
        other = self.make_mod("second")
        (self.repo / "unrelated").mkdir()
        seen: list[Path] = []
        with (
            patch.object(character, "REPO", self.repo),
            patch.object(sys, "argv", ["verify.py", "--all"]),
            patch("sys.stderr") as err,
            patch("sys.stdout"),
        ):
            code = character.cli(lambda root, _settings: seen.append(root), "verify")
        self.assertEqual(code, 1)
        self.assertIn("broken", str(err.write.call_args_list))
        self.assertEqual(seen, [self.root, other])

    def test_bad_config(self) -> None:
        """Check that invalid character.json settings are rejected with ValueError."""
        extras: list[dict[str, object]] = [
            {"id": "wrong"},
            {"cutout": {"source": "in.png", "output": "../out.png"}},
            {"art": {"generator": "../file"}},
            {"bank": {}},
            {"ui": {}},
            {"lua": "petkit"},
            {"lua": ["petkit", "petkit"]},
            {"lua": ["nope"]},
        ]
        for extra in extras:
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                (self.root / "character.json").write_text(json.dumps({"id": self.root.name, **extra}))
                character.config(self.root)


if __name__ == "__main__":
    unittest.main()
