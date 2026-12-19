"""Artist handoff, round-trip and failure checks for editable sheets."""

import shutil
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import art
import character
import dst
import scaffold
import sheets
import ui
from build import build
from verify import verify_all


class Sheets(unittest.TestCase):
    """Use temporary characters so a failed test cannot change any artwork."""

    def setUp(self) -> None:
        """Give each check a fresh workspace."""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve() / "bea"
        self.folder = self.root / sheets.FOLDER

    def test_standalone(self) -> None:
        """The shipped pack drops into a new mod and every drawing round-trips unchanged."""
        scaffold.copy_art(self.root)
        shutil.copytree(ROOT / "docs/example/sheets", self.folder)
        self.assertEqual(list(sheets.changes(self.root, {})), [])
        self.assertEqual(sum(map(len, sheets.read_layout(self.folder / "layout.json").values())), 219)
        with self.assertRaisesRegex(ValueError, "already exists"):
            sheets.template(self.root, {}, self.folder)

    def test_portrait_conflicts(self) -> None:
        """Reject a shadowed portrait before copying either input or altering settings."""
        self.folder.mkdir(parents=True)
        for role in ("figure", "ghost"):
            portrait = self.folder / f"portrait-{role}.png"
            portrait.touch()
            with self.assertRaisesRegex(ValueError, portrait.name):
                art.set_pictures(self.root, art.Pictures(Path("new.png"), Path("new-ghost.png")))
            self.assertFalse((self.root / art.CONCEPT).exists())
            portrait.unlink()

    def miniature(self) -> Path:
        """Make two tiny rigs with unusual pivots and independent UI sources."""
        self.root.mkdir()
        (self.root / "character.json").write_text('{"id":"bea"}', encoding="utf-8")
        for symbol, (folder, _, _) in zip(
            ("headbase", "ghost_body"), character.builds(self.root, {}), strict=True
        ):
            path = folder / symbol / f"{symbol}-7.png"
            path.parent.mkdir(parents=True)
            image = Image.new("RGBA", (32, 32))
            image.paste("navy", (5, 8, 25, 28))
            image.save(path)
            (folder / f"{folder.name}.scml").write_text(
                f'<spriter_data><folder><file name="{symbol}/{symbol}-7.png" width="32" height="32" '
                'pivot_x="1.3" pivot_y="-0.5"/></folder></spriter_data>',
                encoding="utf-8",
            )
        for png in ui.assets(self.root, self.root.name):
            png.parent.mkdir(parents=True, exist_ok=True)
            Image.new("RGBA", (16, 16), "purple").save(png)
        self.assertEqual(dst.main(["sheet", str(self.root)]), 0)
        return self.root / "exported/bea/headbase/headbase-7.png"

    def test_edit_and_build(self) -> None:
        """Moving two detached marks within a cell keeps their spacing, scale and pivot."""
        target = self.miniature()
        scml = target.parents[1] / "bea.scml"
        original = scml.read_bytes()
        page = self.folder / "heads.png"
        with Image.open(page) as source:
            image = Image.new("RGBA", source.size)
        image.paste("red", (70, 110, 80, 130))
        image.paste("red", (100, 110, 110, 130))
        image.save(page)
        build(self.root, {})
        self.assertIn("2 frames", verify_all(self.root, {}))
        self.assertEqual(scml.read_bytes(), original)
        with Image.open(target) as sprite:
            self.assertEqual(sprite.getbbox(), (5, 13, 25, 23))
            self.assertEqual(sprite.getpixel((15, 16))[3], 0)
        self.assertEqual(list(sheets.changes(self.root, {})), [])

    def test_bad_page(self) -> None:
        """Reject flattened guides, resized canvases and stale layouts before publication."""
        target = self.miniature()
        original = target.read_bytes()
        page = self.folder / "heads.png"
        shutil.copyfile(self.folder / "guides/heads.png", page)
        with self.assertRaisesRegex(ValueError, "transparent pixels"):
            build(self.root, {})
        self.assertEqual(original, target.read_bytes())
        Image.new("RGBA", (12, 12)).save(page)
        with self.assertRaisesRegex(ValueError, "canvas size"):
            list(sheets.changes(self.root, {}))
        (self.folder / "layout.json").write_text("{}", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "do not match"):
            list(sheets.changes(self.root, {}))

    def test_item(self) -> None:
        """Custom equipment includes both inventory and equipped frames."""
        root = ROOT / "winnick"
        drawings = sheets.pages(root, character.config(root))["item-trident"]
        page = sheets.Page("item-trident", drawings)
        (self.folder / "guides").mkdir(parents=True)
        boxes = page.export(self.folder)
        self.assertEqual(list(sheets.changed_page(page, self.folder, boxes)), [])
        self.assertEqual(len(boxes), 3)
        with self.assertRaisesRegex(ValueError, "inventory"):
            sheets.fitted(Image.new("RGBA", (32, 32)), drawings[0], boxes["inventory 0"])
