"""The dst command line's modules stay small: every function's cyclomatic complexity is below 4.

Measured by lizard, like the Lua (see tests/test_lua_complexity.py). It counts one for the
function plus one for each if, elif, for, while, and, or, except, and each `for`/`if` in a
comprehension.
"""

import unittest
from pathlib import Path

import lizard

TOOLS = Path(__file__).resolve().parents[1] / "tools"
MAX_COMPLEXITY = 3
# The older art pipeline, written before this limit. They aren't held to it yet; ruff's
# complexity rules cover them. Every other module in tools/, including new ones, is.
OLDER_ART_TOOLS = frozenset(
    {
        "bildfmt.py",
        "build.py",
        "build_anim.py",
        "character.py",
        "cutout_concept.py",
        "generate.py",
        "ktex.py",
        "sprites.py",
        "ui.py",
        "verify.py",
        "verify_build.py",
    }
)


def modules() -> list[Path]:
    """Return the modules held to the limit: every tools/*.py but the older art tools."""
    return sorted(path for path in TOOLS.glob("*.py") if path.name not in OLDER_ART_TOOLS)


def too_complex(path: Path) -> list[str]:
    """Return PATH's functions over the limit, as 'file:line name (complexity)'."""
    analysis = lizard.analyze_file(str(path))
    return [
        f"tools/{path.name}:{fn.start_line} {fn.name} ({fn.cyclomatic_complexity})"
        for fn in analysis.function_list
        if fn.cyclomatic_complexity > MAX_COMPLEXITY
    ]


class PythonComplexity(unittest.TestCase):
    """Tests that the toolkit's Python functions stay simple."""

    def test_new_modules_are_covered(self) -> None:
        """Check that new modules are held to the limit and the exempt list has no missing files."""
        self.assertIn(TOOLS / "dst.py", modules())
        present = {path.name for path in TOOLS.glob("*.py")}
        self.assertEqual(OLDER_ART_TOOLS - present, set(), "remove modules that are gone from the list")

    def test_every_function_is_simple(self) -> None:
        """Check that no function in the checked modules is over the complexity limit."""
        problems = [problem for path in modules() for problem in too_complex(path)]
        self.assertEqual(problems, [], "split these into smaller functions:\n" + "\n".join(problems))


if __name__ == "__main__":
    unittest.main()
