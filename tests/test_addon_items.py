"""The item add-ons: each one's definition, run as Lua, belongs to the character it was added to.

Every item preset is added to a new character, with its settings changed, and its definition
file (scripts/<id>_<item>_def.lua) is run under Lua 5.1 with stand-ins for the game's globals.
Its prefab names must start with the character's id (so they can't clash with the game's own
"trident" or "spear"), only that character can craft it, and the settings must reach it.
"""

import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tools"))

from lupa import lua51  # type: ignore[import-untyped]

import addons
import character
import scaffold
import ui
import verify
from textfiles import read

# The game's globals the definitions use when they load.
STAND_INS = """
TUNING = { UNARMED_DAMAGE = 10, TRAP_USES = 8 }
Vector3 = function(x, y, z) return { x = x, y = y, z = z } end
"""

# Each preset's settings, changed from their defaults, and where they land in its definition.
CHANGED: dict[str, tuple[dict[str, str], dict[str, float]]] = {
    "baguette": ({"damage": "60", "uses": "90"}, {"damage": 60, "uses": 90}),
    "bow": (
        {"damage": "40", "close_bonus": "0.5", "range": "14", "uses": "50", "arrows": "6"},
        {"damage": 40, "close_bonus": 0.5, "range": 14, "uses": 50, "arrow.makes": 6},
    ),
    "rock_disguise": ({"rocks": "5"}, {"rocks": 5}),
    "trap_basket": ({"range": "10"}, {"range": 10, "uses": 8}),
    "trident": ({"damage": "45", "uses": "250"}, {"damage": 45, "uses": 250}),
}


def run_definition(path: Path) -> object:
    """Run an item definition Lua file with the game's globals stubbed in, and return the table it returns."""
    runtime = lua51.LuaRuntime()
    runtime.execute(STAND_INS)
    return runtime.execute(read(path))


def field(table: object, dotted: str) -> object:
    """Return the value at a dotted path (such as `arrow.makes`) inside a Lua table."""
    for part in dotted.split("."):
        table = table[part]  # type: ignore[index]
    return table


def names(definition: object) -> list[str]:
    """Return every prefab name in DEFINITION (its own, or its items')."""
    found = [definition["name"]] if definition["name"] else []  # type: ignore[index]
    for part in ("bow", "arrow", "quiver", "shot"):
        item = definition[part]  # type: ignore[index]
        found += [item["name"]] if item else []
    return found


class Items(unittest.TestCase):
    """Tests for the item add-ons."""

    def test_custom_art_survives_refresh_and_is_checked(self) -> None:
        """Check that an item's own art is used, kept when the add-on is added again, and verified."""
        with tempfile.TemporaryDirectory() as tmp, patch.object(character, "REPO", Path(tmp)):
            shutil.copyfile(REPO / "install.sh", Path(tmp) / "install.sh")
            root = scaffold.create(Path(tmp), "brave_bea", "Brave Bea", scaffold.Choices(gender="FEMALE"))
            module = root / "scripts/brave_bea_item_art.lua"
            module.write_text('return { baguette = { bank = "brave_bea_baguette" } }', encoding="utf-8")
            rig = root / "tools/items/brave_bea_baguette"
            rig.mkdir(parents=True)
            addons.add(root, "item", "baguette")
            addons.add(root, "item", "baguette", settings={"damage": "55"})
            addons.add(root, "item", "trident")
            runtime = lua51.LuaRuntime()
            runtime.execute(STAND_INS)
            runtime.globals().package.loaded[module.stem] = runtime.execute(read(module))
            definition = root / "scripts/brave_bea_baguette_def.lua"
            item = runtime.execute(read(definition))
            self.assertEqual(item.damage, 55)
            self.assertEqual(item.art.bank, rig.name)
            stock = runtime.execute(read(root / "scripts/brave_bea_trident_def.lua"))
            self.assertEqual(stock.art.bank, "trident")
            self.assertIn(root / "images/inventoryimages/brave_bea_baguette.png", ui.assets(root, root.name))
            verify.check_registration(root, [])
            with self.assertRaisesRegex(ValueError, "Missing item rigs"):
                verify.item_registration(root, module, '{ "ANIM", "anim/brave_bea_missing.zip" }')
            module.unlink()
            with self.assertRaisesRegex(ValueError, "brave_bea_item_art"):
                verify.check_registration(root, [])

    def test_every_item_preset_is_covered(self) -> None:
        """Check that every item preset has changed settings listed in this test."""
        self.assertEqual(sorted(addons.presets("item")), sorted(CHANGED))

    def test_settings_are_numbers_with_limits(self) -> None:
        """Check that every item setting is a number with a minimum and a maximum."""
        for preset in addons.presets("item"):
            for name, setting in addons.manifest("item", preset).get("settings", {}).items():
                with self.subTest(preset=preset, setting=name):
                    self.assertIn(setting.get("type"), ("number", "integer"))
                    self.assertIn("minimum", setting)
                    self.assertIn("maximum", setting)

    def test_definitions_belong_to_the_character(self) -> None:
        """Check that each item's settings land in its definition and its names are the character's."""
        with tempfile.TemporaryDirectory() as tmp, patch.object(character, "REPO", Path(tmp)):
            shutil.copyfile(REPO / "install.sh", Path(tmp) / "install.sh")
            root = scaffold.create(Path(tmp), "brave_bea", "Brave Bea", scaffold.Choices(gender="FEMALE"))
            for preset, (given, expected) in CHANGED.items():
                with self.subTest(preset=preset):
                    addons.add(root, "item", preset, settings=given)
                    definition = run_definition(root / "scripts" / f"brave_bea_{preset}_def.lua")
                    self.assertEqual(definition["owner_tag"], "brave_bea")  # type: ignore[index]
                    prefabs = names(definition)
                    self.assertTrue(prefabs)
                    for name in prefabs:
                        self.assertTrue(name.startswith("brave_bea_"), name)
                    for dotted, value in expected.items():
                        self.assertEqual(field(definition, dotted), value, dotted)
                    self.assertIn(f'"brave_bea_{preset}"', read(root / "modmain.lua"))
            self.assertEqual(addons.problems(root), [])


if __name__ == "__main__":
    unittest.main()
