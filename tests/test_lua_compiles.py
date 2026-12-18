"""Every Lua file compiles under Lua 5.1, the game's Lua, including made-from-template ones.

The made-from-template ones also keep every function under the complexity limit.

The templates are filled in with a name and author full of quotes and backslashes, so a
gap in the escaping shows up as a syntax error here instead of a crash in the game.
"""

import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tools"))

import lizard
from lupa import lua51  # type: ignore[import-untyped]

import addons
import character
import edit
import scaffold
from textfiles import read

MAX_COMPLEXITY = 3  # as in test_lua_complexity.py
# Text `dst set` writes into Lua strings: quotes, backslashes, brackets and line breaks.
HOSTILE_SETTINGS = {
    "name": "Bea O'Neil",
    "title": 'The "Brave" \\ ]] end',
    "quote": 'She said "\\n" --[[',
    "perks": '*Brave "really"\n*Odd \\ ]]',
    "about": 'Line one.\nLine "two" ]==]',
    "survivability": "Grim'\"",
    "author": 'Rob "]] \\ end',
}
HOSTILE_NAME = "Bea O'Neil-Smith"
HOSTILE_AUTHOR = "Rob \"]] \\ end --[[ O'Brien"

COMPILE = lua51.LuaRuntime().eval(
    "function(text, name) local _, problem = loadstring(text, name) return problem end"
)


def problem(path: Path) -> str | None:
    """Return the Lua compile error for the file, or None if it compiles."""
    found: str | None = COMPILE(read(path), "@" + path.as_posix())
    return found


def lua_files(root: Path) -> list[Path]:
    """Return every .lua file under ROOT, sorted."""
    return sorted(root.rglob("*.lua"))


class Compiles(unittest.TestCase):
    """Tests that the Lua the toolkit writes compiles."""

    def assert_compiles(self, files: list[Path]) -> None:
        """Check that there are files and that each one compiles."""
        self.assertTrue(files)
        for path in files:
            with self.subTest(path=path.as_posix()):
                self.assertIsNone(problem(path))

    def test_every_character_and_shared_lua(self) -> None:
        """Check that the Lua of every character in the repository and the shared Lua compiles."""
        characters = [modinfo.parent for modinfo in sorted(REPO.glob("*/modinfo.lua"))]
        self.assertIn(REPO / "awesome_isla", characters)
        mods = [path for root in characters for path in lua_files(root) if "tools" not in path.parts]
        self.assert_compiles(mods + lua_files(REPO / "common" / "lua"))

    def test_a_new_character_with_every_add_on(self) -> None:
        """Check that a new character with every add-on and awkward text compiles and stays simple."""
        with tempfile.TemporaryDirectory() as tmp, patch.object(character, "REPO", Path(tmp)):
            shutil.copyfile(REPO / "install.sh", Path(tmp) / "install.sh")
            choices = scaffold.Choices(gender="FEMALE", author=HOSTILE_AUTHOR)
            root = scaffold.create(Path(tmp), "brave_bea", HOSTILE_NAME, choices)
            for kind in addons.kinds():
                for preset in addons.presets(kind):
                    addons.add(root, kind, preset)
            self.assert_compiles(lua_files(root))
            self.assertEqual(addons.problems(root), [])
            complex_functions = [
                f"{path.name}:{function.start_line} {function.name}"
                for path in lua_files(root)
                for function in lizard.analyze_file(str(path)).function_list
                if function.cyclomatic_complexity > MAX_COMPLEXITY
            ]
            self.assertEqual(complex_functions, [])
            edit.apply_set(root, HOSTILE_SETTINGS)
            addons.add(root, "pet", "tallbird")  # the pet's name comes from --name
            self.assert_compiles(lua_files(root))


if __name__ == "__main__":
    unittest.main()
