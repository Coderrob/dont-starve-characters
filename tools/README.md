# Character development toolkit

Use Python 3.10+ and [uv](https://docs.astral.sh/uv/): `python -m pip install uv`, then
`python -m uv sync` installs the packages listed in `pyproject.toml`. Run the tools
through uv from the repository root. `tools/dst.py` is the front door; run it with `--help`,
or with `--help` after a command, for the details. [The art guide](../docs/4-make-the-art.md)
includes a minimal configuration and a complete portrait example.

```sh
python -m uv run tools/dst.py sheet                  # standalone sheets/ for a new design
python -m uv run tools/dst.py sheet brave_bea        # export the mod into brave_bea/tools/sheets/
python -m uv run tools/dst.py slice brave_bea        # drop brave_bea-concept.jpg in brave_bea/ first
python -m uv run tools/dst.py build awesome_isla      # or --all
python -m uv run tools/dst.py verify awesome_isla     # or --all; also finds stale art and add-ons
python -m uv run tools/dst.py check                   # formatting, linting, types and tests
```

`build.py` and `verify.py` also run on their own, with a character id, `--all`, or a path.

| `dst` exit status | Meaning |
| --- | --- |
| 0 | It worked. |
| 1 | A character failed to build or verify (each is reported by name, and the rest still run), a `check` gate failed, or `doctor` found a problem. |
| 2 | The command couldn't run: a bad name or option, an unknown add-on, a hand-edited line `set` can't find. Nothing was changed. |
| other | `install` passes on `install.sh`'s own status. |

`dst verify` (and `doctor`, for every character) checks:
- the builds and menu art match their sources, and a build has been made since the art's settings or pictures last changed (`tools/build-stamp.json`);
- each add-on's block in `modmain.lua` matches its preset, and each of its files is there;
- the shared Lua copies are up to date, and every library the code requires is listed in `"lua"`;
- the character's `install.sh` is the same as the top-level one.

It also notes anything still placeholder (see `dst next`). That's a reminder, not a
failure: a character with the template's look still builds and plays.

Every command's `--help` ends with the guide that explains it, and so does every error.

| Module | What it does |
| --- | --- |
| `dst.py` | The command line: `new`, `add`, `remove`, `set`, `items`, `art`, `slice`, `rename`, `next`, `speech`, `list`, `build`, `verify`, `install`, `doctor`, `check`. `--dry-run` (on `new`, `add`, `remove`, `set`, `items`, `art`, `slice`, `rename`) runs the command on a scratch copy of the character and lists the files it would add, change or remove. |
| `nextsteps.py` | What's still placeholder in a character (the template body, the drawn portraits, the starter text and speech, items on stand-in art), and the commands that replace it: `dst next`, and notes in `new`, `set`, `list` and `verify`. |
| `item_art.py` | Which art each item uses (own, stand-in, or own but not switched on), and `dst verify`'s check that every name in `scripts/<id>_item_art.lua` is in the character's anim files and atlases. |
| `speech.py` | `dst speech`: the character's own lines, which add-on lines are still defaults (from each `addon.json`'s `"speech"`), and, with `--game-dir`, its coverage of Wilson's lines. |
| `scaffold.py` | `dst new`: fills `common/templates/character/` and draws the placeholder art. |
| `addons.py` | `dst add` and `remove`: the blocks in `modmain.lua`, the add-on's files, and its record in `character.json`. |
| `edit.py` | `dst set` and `items`: finds each setting's one line (or the lobby bios' block) and changes only its value. |
| `art.py` | `dst art`: copies pictures in and points `character.json` at them. |
| `slice_concept.py` | `dst slice` extracts transparent front-view pieces, a cut preview and editable polygons. See [the slicing guide](../docs/4-make-the-art.md#slice-a-front-view-concept). |
| `rename.py` | `dst rename`: copies the character under its new id, whole words only. |
| `lua_libs.py` | Copies shared Lua from `common/lua/` into each character, with requires renamed. |
| `stamp.py` | Fingerprints the art's inputs at build time, so stale art is noticed. |
| `templates.py`, `textfiles.py` | Filling `{{placeholders}}` (escaped for Lua), and reading and writing text with its line endings kept. |
| `character.py` | Reads and checks `character.json`, and runs a command for one or every character. |
| `sheets.py` | Export [editable pages](../docs/example/sheets/) and fit cells to their original sprites during a build. |
| `build.py`, `verify.py` | Build the art and shared Lua; check the result. |

## Inputs and outputs

`character.json` is a developer file. The installer leaves it out of a normal install.
The art tools need only `id`, matching the mod folder name. `dst add` and `remove` keep
`lua` and `addons` up to date; don't remove or hand-edit them.

| Setting | Behavior when present | When omitted |
| --- | --- | --- |
| `id` | Names the builds, atlases and textures; must equal the folder name | Required |
| `cutout` | Extract the foreground from `source` to `output` | Use existing images |
| `art` | Run the mod's `tools/<generator>.py` to generate sprites | Compile existing exports |
| `banks` | Override `player` or `ghost` with a path to an ANIM binary | Use `@shared/templates/player_anim.bin` and `@shared/templates/ghost_anim.bin` |
| `ui` | Create portraits and icons from `figure` and `ghost` | Compile the twelve existing UI PNGs |
| `lua` | Copy the listed shared Lua libraries from `common/lua/` into the mod | No shared Lua |
| `addons` | Written by `dst add`/`remove`, one entry per add-on, like `"perk damage": {"settings": {"multiplier": "1.5"}}` or `"pet tallbird": {"files": {"scripts/brave_bea_tallbird_def.lua": "<fingerprint>"}}`. `settings` remembers `--set` values; `files` holds a fingerprint of each file as `dst` wrote it, so `add` and `remove` can tell your edits apart (`--force` overrides) | No add-ons |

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

## Writing an add-on

An add-on is a folder `common/addons/<kind>/<preset>/`; the kind is the folder it's in
(`pet`, `perk`, `item`), so `dst add`, `dst list` and the tests find a new one without
any code change. It holds:

- `modmain.lua`: the block `dst add` puts between the `-- [dst add-on: ...]` markers in the
  character's `modmain.lua`.
- `addon.json`:
  - `description`: one line for `dst list`.
  - `settings`: each `--set` name, with `type` (`number`, or `integer` for counts),
    `default` (as text), `help`, and optional `minimum` and `maximum`.
  - `files`: template file -> where it goes in the character, like
    `"prefab.lua": "scripts/prefabs/{{id}}_bow.lua"`.
  - `lua`: shared libraries it needs (below).
  - `speech`: every line its `modmain.lua` fills in, like `"ANNOUNCE_BONUS_FISH"` or
    `"DESCRIBE.{{ID}}_BOW"`, for `dst speech` (`tests/test_text_speech_art.py` checks it
    matches the code).
- The template files. In them and in `modmain.lua`, `{{id}}`, `{{ID}}`, `{{name}}` and each
  setting's `{{name}}` are filled in (escaped for Lua strings); item templates also get
  `{{item_art_module}}` (see "Give items their own art" in guide 4).

`tests/test_lua_compiles.py` adds every preset to a character with awkward names and
compiles the result, and `common/` Lua is held to the same complexity limit as below.

## Shared Lua libraries

Gameplay code that more than one character can use lives in `common/lua/<library>/`,
for example [`petkit`](../common/lua/petkit/README.md) for pets, `lines` for saying a
character's lines, and `calm` for making creatures leave a target alone for a while. A mod has to work on
its own, and DST shares one `require` path between all enabled mods, so each mod gets
its own copy under its own name. For `"lua": ["petkit"]` in `brave_bea/character.json`,
`dst build` writes `brave_bea/scripts/brave_bea_petkit/` and turns `require "petkit/pet"`
into `require "brave_bea_petkit/pet"`. It also removes copies the mod no longer lists.
`dst verify` fails when a copy is missing, edited by hand, or stale. Edit `common/lua/`,
then rebuild. Every Lua function must stay below cyclomatic complexity 4
(`tests/test_lua_complexity.py`).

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
    player.transform("torso", lambda image, index: recolor(image, (242, 200, 76), config["shirt"]))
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

### Custom equipment

Keep the item symbols, `<id>_<item>.scml` and `anim.bin` together under
`tools/items/<id>_<item>/` inside the mod. Supply a matching
`images/inventoryimages/<id>_<item>.png` and a Lua table in `scripts/<id>_item_art.lua`.
Each entry supplies its assets, bank, build, clip, inventory atlas and equipped
symbol as used by the preset. The bow uses the whole table for bow, arrow,
shot and quiver. See Watniss for that layout and Winnick for a thrown trap.

Run `dst add item <id> <preset>` after adding the sources to bind the preset.
The standard build compiles these item ZIPs and inventory textures. Verification
checks the source frames, banks, atlases and bindings. Other presets keep their
stock art. Check attachment points and state transitions in the game.

For a single rig, see `python -m uv run tools/build_anim.py --help` and
`python -m uv run tools/verify_build.py --help`.
