# 4. Make the art

Run these commands from the top of the repository. If you just finished guide 3 inside
`brave_bea/`, run `cd ..` first. If you haven't set up the tools yet, do step 2 of
[guide 2](2-start-your-character.md) first. Run the tools through uv, as in
`python -m uv run tools/dst.py build brave_bea`, so they have the packages they need.

## Choose how to supply the artwork

Every mod has a `character.json` next to `modmain.lua`. `dst new` makes one that builds
the portraits from a placeholder drawing (`tools/concept/brave_bea_figure.png`). Change
it as described below to use your own art.

Change only the parts you need; don't replace the whole file. The tools keep the `"lua"`
and `"addons"` parts up to date (the shared code and add-ons your character uses), and
nothing works right without them.

**The quick way:** for one painting, `dst art` does the setup below for you. It copies the
pictures into `tools/concept/`, points `character.json` at them, and builds:

```sh
python -m uv run tools/dst.py art brave_bea --painting ~/Pictures/bea.png --cutout --ghost ~/Pictures/bea_ghost.png
```

Leave out `--cutout` if the painting already has a see-through background. The ghost
picture needs a see-through background too. The pictures are copied to
`tools/concept/brave_bea_painting.png` and `brave_bea_ghost.png` (and the cut-out figure
is saved as `brave_bea_cutout.png`), so you can delete the originals. If something is
wrong, `dst art` changes nothing and says why.
`--head-box auto` picks the face for the small icons by itself; to pick it yourself, give
four numbers, like `--head-box 100,20,300,230` (see `head_box` below).

If you already have finished sprite and menu PNGs, the art tools need only the `"id"`
line. Remove the `"cutout"` and `"ui"` sections, and leave everything else (like
`"lua"` and `"addons"`) as it is.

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
background in `tools/concept/ghost.png` inside the mod. Add these `cutout` and `ui`
sections to your `character.json` (keep `id`, `lua` and `addons` as they are):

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
python -m uv run tools/cutout_concept.py brave_bea/brave_bea-concept.PNG brave_bea/tools/concept/figure.png
```

Optional `head_box` and `ghost_box` values in `ui` crop icons to the head. Each takes
four pixel coordinates in the resulting image, in left, top, right, bottom order.
`head_box` can also be `"auto"`, which takes the top of the figure. That needs a figure
with a see-through background; for a painting with a background, use `--cutout` or give
the four numbers.
Measure them on your own images. For example, `[0, 0, 500, 600]` takes a 500 by 600
rectangle starting at the top left.

Choose an installed font by filename or give a path to a local font. For hand-drawn
nameplates, omit `font` and supply `images/names_brave_bea.png` and
`images/names_gold_brave_bea.png`. Choose one or two lines of text. The optional
`grey_paper` and `gold_paper` settings accept RGB arrays. With
`"reuse_nameplates_if_font_missing": true`, a computer without the font keeps the
nameplate PNGs it already has instead of failing the build. If you leave out the entire
`ui` section, supply all twelve PNGs in the layout of the copied mod, including
`modicon.png`. The toolkit compiles them without redrawing them.

## Build and verify

```sh
python -m uv run tools/dst.py build brave_bea
python -m uv run tools/dst.py verify brave_bea
```

The build works in a temporary copy. It checks both animation archives and all UI
textures before publishing changed files. Verification alone compares the checked-in
sprite and UI PNGs against the compiled files, including atlas names and animation
banks. It does not run a character's generator. Run the build after changing settings
or source paintings. If you forget, `dst verify` and `dst doctor` notice: the build saves
a fingerprint of the art's settings and pictures in `tools/build-stamp.json`, and they
compare against it.

Use `--all` instead of a character ID to process every top-level folder with a
`character.json`. A failed character is reported by name. Other characters still run.
To work on a mod outside this repository, pass its full directory path.
`python -m uv run tools/build.py` and `tools/verify.py` still work on their own, too.

## Optional custom sprite generator

For artwork that needs its own processing, see [the shared toolkit](../tools/README.md)
and [Isla's configuration](../awesome_isla/character.json). The shared tools can also
use custom player and ghost animation banks.

Next: [5. Test your character](5-test-your-character.md)
