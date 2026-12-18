"""Shared Lua libraries are copied into each mod under the mod's own name, and kept in step."""

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))
import character
import lua_libs

PET = 'local Owner = require "petkit/owner"\nlocal Brain = require("brains/braincommon")\nreturn {}\n'
OWNER = "return {}\r\n"


class LuaLibs(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name).resolve()
        common = base / "common" / "lua"
        (common / "petkit").mkdir(parents=True)
        (common / "petkit" / "pet.lua").write_bytes(PET.encode())
        (common / "petkit" / "owner.lua").write_bytes(OWNER.encode())
        (common / "weapons").mkdir()
        (common / "weapons" / "sword.lua").write_text('return require "petkit/owner"\n')
        patcher = patch.object(lua_libs, "COMMON", common)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.root = base / "brave_bea"
        self.root.mkdir()

    def copy(self, name: str) -> Path:
        return self.root / "scripts" / "brave_bea_petkit" / name

    def test_copies_under_the_mods_own_name(self) -> None:
        written = lua_libs.write(self.root, ["petkit"])
        self.assertEqual(written, [self.copy("owner.lua"), self.copy("pet.lua")])
        text = self.copy("pet.lua").read_text()
        self.assertTrue(text.startswith("-- Copied from common/lua/petkit/pet.lua"))
        self.assertIn('require "brave_bea_petkit/owner"', text)
        self.assertIn('require("brains/braincommon")', text)  # the game's own scripts stay put

    def test_keeps_line_endings(self) -> None:
        lua_libs.write(self.root, ["petkit"])
        self.assertEqual(
            self.copy("owner.lua").read_bytes(),
            b"-- Copied from common/lua/petkit/owner.lua by `dst build` and `dst add`. "
            b"Edit that file, not this copy.\r\nreturn {}\r\n",
        )

    def test_check_passes_when_in_step(self) -> None:
        lua_libs.write(self.root, ["petkit"])
        self.assertEqual(lua_libs.check(self.root, ["petkit"]), 2)

    def test_check_reports_edited_missing_and_stale_copies(self) -> None:
        lua_libs.write(self.root, ["petkit"])
        self.copy("pet.lua").write_text("-- edited by hand\n")
        self.copy("owner.lua").unlink()
        self.copy("old.lua").write_text("return {}\n")
        self.assertEqual(
            lua_libs.problems(self.root, ["petkit"]),
            [
                "missing scripts/brave_bea_petkit/owner.lua",
                "edited scripts/brave_bea_petkit/pet.lua",
                "stale scripts/brave_bea_petkit/old.lua",
            ],
        )
        with self.assertRaisesRegex(ValueError, "run `dst build <character>`"):
            lua_libs.check(self.root, ["petkit"])

    def test_dropping_a_library_makes_its_copies_stale(self) -> None:
        lua_libs.write(self.root, ["petkit"])
        self.assertEqual(len(lua_libs.stale(self.root, [])), 2)
        self.assertEqual(lua_libs.remove_stale(self.root, []), 2)
        self.assertFalse((self.root / "scripts" / "brave_bea_petkit").exists())
        self.assertEqual(lua_libs.check(self.root, []), 0)

    def test_a_library_needing_another_must_list_both(self) -> None:
        with self.assertRaisesRegex(ValueError, "'petkit' is required but not listed"):
            lua_libs.write(self.root, ["weapons"])
        lua_libs.write(self.root, ["weapons", "petkit"])
        sword = self.root / "scripts" / "brave_bea_weapons" / "sword.lua"
        self.assertIn('require "brave_bea_petkit/owner"', sword.read_text())

    def test_character_json_names_libraries(self) -> None:
        self.assertEqual(lua_libs.available(), ["petkit", "weapons"])
        for bad in ("petkit", ["petkit", "petkit"], ["nope"]):
            with self.subTest(lua=bad), self.assertRaises(ValueError):
                lua_libs.check_names(bad)
        (self.root / "character.json").write_text(json.dumps({"id": "brave_bea", "lua": ["petkit"]}))
        self.assertEqual(character.config(self.root)["lua"], ["petkit"])


class RepositoryCopies(unittest.TestCase):
    def test_every_mod_matches_common(self) -> None:
        for path in sorted(character.REPO.glob("*/character.json")):
            settings = character.config(path.parent)
            with self.subTest(mod=path.parent.name):
                self.assertEqual(lua_libs.problems(path.parent, settings.get("lua", [])), [])


if __name__ == "__main__":
    unittest.main()
