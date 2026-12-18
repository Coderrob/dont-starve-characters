"""Every Lua function in every character mod and shared library stays small: cyclomatic complexity below 4.

Complexity is measured by lizard (see pyproject.toml). It counts one for the
function plus one for each if, elseif, for, while, and, or. To fix a failure, split the
function into small helpers, or swap a chain of branches for a lookup table.
"""

import unittest
from collections.abc import Iterator
from pathlib import Path

import lizard

ROOT = Path(__file__).resolve().parents[1]
MAX_COMPLEXITY = 3


def mod_lua_files() -> Iterator[Path]:
    """Shared libraries in common/lua, and the Lua of each character mod (art tools left out)."""
    yield from sorted((ROOT / "common" / "lua").rglob("*.lua"))
    for modinfo in sorted(ROOT.glob("*/modinfo.lua")):
        yield from sorted(path for path in modinfo.parent.rglob("*.lua") if "tools" not in path.parts)


def too_complex(path: Path) -> list[str]:
    """Functions in PATH over the limit, as 'file:line name (complexity)'."""
    analysis = lizard.analyze_file(str(path))
    return [
        f"{path.relative_to(ROOT)}:{fn.start_line} {fn.name} ({fn.cyclomatic_complexity})"
        for fn in analysis.function_list
        if fn.cyclomatic_complexity > MAX_COMPLEXITY
    ]


class LuaComplexity(unittest.TestCase):
    """Tests that the Lua in the mods stays simple."""

    def test_mods_have_lua(self) -> None:
        """Check that Lua files were found, so the complexity test is not empty."""
        self.assertTrue(any(mod_lua_files()))

    def test_every_function_is_simple(self) -> None:
        """Check that no Lua function is over the complexity limit."""
        problems = [problem for path in mod_lua_files() for problem in too_complex(path)]
        self.assertEqual(problems, [], "split these into smaller functions:\n" + "\n".join(problems))


if __name__ == "__main__":
    unittest.main()
