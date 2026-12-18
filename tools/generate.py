"""Run a trusted character's art module in a separate interpreter per build."""

import runpy
import sys
from pathlib import Path

import character


def generate(root: Path) -> None:
    """Run the character's own art generator (named in character.json) to draw its sprites.

    `@shared/` paths in the art settings are resolved first, then the generator's
    `generate(root, art)` is called.
    """
    art = character.config(root)["art"]
    module = character.local(root, "tools/" + art.pop("generator") + ".py")
    for key, value in art.items():
        if isinstance(value, str) and value.startswith("@shared/"):
            art[key] = str(character.source(root, value))
    sys.path.insert(0, str(module.parent))
    hooks = runpy.run_path(str(module))
    hooks["generate"](root, art)


if __name__ == "__main__":
    generate(Path(sys.argv[1]).resolve())
