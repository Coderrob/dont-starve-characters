"""The dst command line's modules stay small: every function's cyclomatic complexity is below 4.

Measured by lizard, like the Lua (see tests/test_lua_complexity.py). It counts one for the
function plus one for each if, elif, for, while, and, or, except, and each `for`/`if` in a
comprehension. The older art tools aren't held to this limit; ruff's complexity rules
cover them.
"""

import unittest
from pathlib import Path

import lizard

TOOLS = Path(__file__).resolve().parents[1] / "tools"
MAX_COMPLEXITY = 3
MODULES = (
    "addons.py",
    "art.py",
    "dst.py",
    "edit.py",
    "lua_libs.py",
    "rename.py",
    "scaffold.py",
    "stamp.py",
    "templates.py",
    "textfiles.py",
)


def too_complex(path: Path) -> list[str]:
    """Return PATH's functions over the limit, as 'file:line name (complexity)'."""
    analysis = lizard.analyze_file(str(path))
    return [
        f"tools/{path.name}:{fn.start_line} {fn.name} ({fn.cyclomatic_complexity})"
        for fn in analysis.function_list
        if fn.cyclomatic_complexity > MAX_COMPLEXITY
    ]


class PythonComplexity(unittest.TestCase):
    def test_every_function_is_simple(self) -> None:
        problems = [problem for name in MODULES for problem in too_complex(TOOLS / name)]
        self.assertEqual(problems, [], "split these into smaller functions:\n" + "\n".join(problems))


if __name__ == "__main__":
    unittest.main()
