# 4. Make the art

Run these commands from the top of the repository. If you just finished guide 3 inside
`brave_bea/`, run `cd ..` first. Install the shared tools' dependencies once with Python 3.10 or newer.

```sh
python -m pip install -r tools/requirements.txt
```

## Choose how to supply the artwork

Every mod has a `character.json` next to `modmain.lua`. If you copied Isla, replace
the entire configuration in the new folder before building. Her generator knows the
exact shapes and positions in her original paintings and would overwrite your sprites.

If you already have finished sprite and menu PNGs, this is the complete configuration.

```json
{
  "id": "brave_bea"
}
```

The ID must match the folder name. Use lowercase letters, digits and underscores,
starting with a letter. The toolkit derives both build names, the atlas names and
the texture names from this ID. You can add the optional sections below independently.

## Draw the player and ghost sprites

DST animates separate body parts. A portrait alone cannot tell the game how a
character looks from behind, with a hat, or while blinking. Use the copied sprites
as a guide for position and size. Replace each part with your own transparent PNG.

| Folder inside the mod | Artwork |
| --- | --- |
| `exported/brave_bea/` | Player sprites and `brave_bea.scml` |
| `exported/ghost_brave_bea_build/` | Ghost sprites and `ghost_brave_bea_build.scml` |

Start with `headbase/`, `headbase_hat/`, `face/` and the moving hair pieces.
Check the shirt, hands, shoes, shock poses and inventory icon too. Draw the ghost
body and expressions in the ghost folder. Preserve intentionally empty frames.

The SCML file records how each part attaches to the animation. Keep each PNG at its
listed size or update the dimensions and pivot in SCML. Each path should look like
`face/face-0.png`. The folder gives the symbol name and the numeric suffix gives the
frame number. Store sketches and previews outside the two exports, since the verifier
checks every PNG in them.

## Generate the menu artwork

For a painting on a flat background, you can ask the toolkit to remove the background
and make the portraits, icons and nameplates. Put your painted ghost on a transparent
background in `tools/concept/ghost.png` inside the mod. Use this configuration in place
of the minimal one.

```json
{
  "id": "brave_bea",
  "cutout": {
    "source": "brave_bea-concept.PNG",
    "output": "tools/concept/figure.png"
  },
  "ui": {
    "figure": "tools/concept/figure.png",
    "ghost": "tools/concept/ghost.png",
    "portrait_frame": "@shared/templates/bigportrait_frame.png",
    "modicon_frame": "@shared/templates/modicon_frame.png",
    "name_lines": ["BRAVE", "BEA"],
    "font": "impact.ttf"
  }
}
```

Paths start in the character folder. `@shared/` refers to the repository's `tools/`.
For an already transparent figure, omit `cutout` and point `ui.figure` to that PNG.
To check the background removal on its own, run this command.

```sh
python tools/cutout_concept.py brave_bea/brave_bea-concept.PNG brave_bea/tools/concept/figure.png
```

Optional `head_box` and `ghost_box` values in `ui` crop icons to the head. Each takes
four pixel coordinates in the resulting image, in left, top, right, bottom order.
Measure them on your own images. For example, `[0, 0, 500, 600]` takes a 500 by 600
rectangle starting at the top left.

Choose an installed font by filename or give a path to a local font. For hand-drawn
nameplates, omit `font` and supply `images/names_brave_bea.png` and
`images/names_gold_brave_bea.png`. Choose one or two lines of text. The optional
`grey_paper` and `gold_paper` settings accept RGB arrays. If you leave out the entire
`ui` section, supply all twelve PNGs in the layout of the copied mod, including
`modicon.png`. The toolkit compiles them without redrawing them.

## Build and verify

```sh
python tools/build.py brave_bea
python tools/verify.py brave_bea
```

The build works in a temporary copy. It checks both animation archives and all UI
textures before publishing changed files. Verification alone compares the checked-in
sprite and UI PNGs against the compiled files, including atlas names and animation
banks. It does not run a character's generator. Run the build after changing settings
or source paintings.

Use `--all` instead of a character ID to process every top-level folder with a
`character.json`. A failed character is reported by name. Other characters still run.
To work on a mod outside this repository, pass its full directory path.

## Optional custom sprite generator

For artwork that needs its own processing, see [the shared toolkit](../tools/README.md)
and [Isla's configuration](../awesome_isla/character.json). The shared tools can also
use custom player and ghost animation banks.

Next: [5. Test your character](5-test-your-character.md)
