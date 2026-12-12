# Character development toolkit

Use Python 3.10+ and install `tools/requirements.txt`. Run commands from the
repository root. [The art guide](../docs/4-make-the-art.md) includes a minimal
configuration and a complete portrait example.

```sh
python tools/build.py awesome_isla
python tools/verify.py awesome_isla
python tools/build.py --all
python tools/verify.py --all
python -m unittest discover -s tests
```

## Inputs and outputs

`character.json` is a developer file. The installer leaves it out of a normal install.
The only required setting is `id`, matching the mod folder name.

| Setting | Behavior when present | When omitted |
| --- | --- | --- |
| `cutout` | Extract the foreground from `source` to `output` | Use existing images |
| `art` | Run the mod's `tools/<generator>.py` to generate sprites | Compile existing exports |
| `banks` | Override `player` or `ghost` with a path to an ANIM binary | Use `@shared/templates/player_anim.bin` and `@shared/templates/ghost_anim.bin` |
| `ui` | Create portraits and icons from `figure` and `ghost` | Compile the twelve existing UI PNGs |

Paths are relative to the mod. Prefix shared inputs with `@shared/` to resolve them
under this directory. Keep source artwork in the mod's `tools/concept/` folder so
the installer excludes it. The sample rig and frames in `templates/` are subject
to the [mod template license](../awesome_isla/LICENSE).

Builds run in a staging directory. The build checks the staged archives and textures,
then replaces changed outputs one file at a time. ZIP member contents determine
whether an archive changed. The compiler reads every SCML file entry, preserves
pixel pivots and packs cropped frames into DXT5 atlases. Verification compares
the complete archive payloads and regenerated UI files. It checks for literal
asset paths in the Lua files of mods using this repository's registration style.
An art-only project can omit both Lua entry points. Test gameplay in DST separately.

## Writing an art module

Only build trusted character folders. The optional generator runs Python code with
your permissions, in its own interpreter. Each character gets its own module imports.
A minimal example of the `art` section is shown below.

```json
{
  "id": "brave_bea",
  "art": {
    "generator": "draw_bea",
    "player_template": "@shared/templates/esctemplate_parts/esctemplate.scml",
    "ghost_template": "@shared/templates/ghost_parts/ghost_template.scml",
    "shirt": [50, 110, 80]
  }
}
```

In `brave_bea/tools/draw_bea.py`, define `generate(root, config)`. The toolkit passes
the absolute staged mod directory and the contents of `art` without `generator`.
Top-level `@shared/` values in that section arrive as absolute paths. The example
below recolors the template shirt. Add your own art for the other parts before
releasing a character.

```python
from sprites import SpriteSet, recolor


def generate(root, config):
    player = SpriteSet(root / config["player_template"])
    player.transform("torso", lambda image, index:
                     recolor(image, (242, 200, 76), config["shirt"]))
    player.save(root / "exported" / root.name)

    ghost = SpriteSet(root / config["ghost_template"])
    ghost.save(root / "exported" / f"ghost_{root.name}_build")
```

Use `SpriteSet.replace(symbol, index, image, pivot=None)` to replace a drawing,
`clear(symbol)` to hide a layer, and `pivot(symbol, index)` to read the registration
point in pixels from the upper left. Resizing a frame keeps the pixel pivot unless
you supply a new one. The toolkit publishes sprite PNGs and SCML in the two export
folders and generated PNGs in `tools/concept/`. Keep private helper images elsewhere.
UI output filenames and atlas element names come from `ui.assets(root, character)`.

For a single rig, see `python tools/build_anim.py --help` and
`python tools/verify_build.py --help`.
