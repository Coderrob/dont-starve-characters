# 4. Make the art

Run these commands from the top of the repository. If you just finished guide 3 inside
`brave_bea/`, run `cd ..` first. If you haven't set up the tools yet, do step 2 of
[guide 2](2-start-your-character.md) first. Run the tools through uv, as in
`python -m uv run tools/dst.py build brave_bea`, so they have the packages they need.

## Draw on the example sheets

### For the artist

Copy the entire [example sheets folder](example/sheets/) to your drawing workspace.
You can start before the developer creates the mod. Any editor that saves transparent
PNGs will work. To try one change, recolor the hair in the first drawing on
[`heads.png`](example/sheets/heads.png) and send the folder back for a test build.

1. Open the transparent page. Import the matching image from `guides/` as a locked
   bottom layer. The [head guide](example/sheets/guides/heads.png) shows the front,
   side, rear and special views, then the versions used under hats.
2. Redraw each part in its own square or rectangle. You can move the drawing inside
   the cell. Leave clear space around it and keep the same general proportions, especially
   where the neck, hands and feet meet other parts. Keep separate details like two eyes
   together in the same cell.
3. Hide the guide and any background before exporting. Keep the original PNG name
   and canvas size. Leave unchanged drawings in place. Erasing a drawing hides that
   frame in the game. Dark unused spaces on the guide must stay empty.
4. Return the whole folder, including the untouched `layout.json`. Keep layered working
   files elsewhere. No coordinates, file numbering or animation settings are needed.

| Page | What to draw |
| --- | --- |
| `heads.png`, `hair.png` | Head shapes, hair, hat variants and character icon |
| `expressions.png` | Eyes, mouths, cheeks and special expressions |
| `body.png`, `limbs.png` | Clothing, torso, hips, arms, hands, legs and feet |
| `ghost.png`, `effects.png` | Ghost parts and effects. Keep the examples for any unchanged effects. |
| `portrait-figure.png`, `portrait-ghost.png` | Two whole paintings on transparent backgrounds for the menus. Follow the examples for head placement. |
| `item-*.png` | Only on characters with custom equipment. Includes the inventory icon and each rig pose. |

### For the developer

For a new character, copy the finished folder to `brave_bea/tools/sheets/` so the
layout is at `brave_bea/tools/sheets/layout.json`. Alternatively, generate a fresh
standalone copy with `python -m uv run tools/dst.py sheet` in the repository root.

For an **existing character**, first export its own rig, portraits and custom equipment
with `python -m uv run tools/dst.py sheet brave_bea`. This creates the folder inside
the mod and refuses to replace existing sheets. Give the artist that copy. The common
grid is the same across characters, but the original drawing bounds belong to each rig.

After each handoff, run the normal commands.

```sh
python -m uv run tools/dst.py build brave_bea
python -m uv run tools/dst.py verify brave_bea
```

The build slices the pages after any custom generator runs, trims transparency,
fits each drawing proportionally inside its original visible bounds and keeps its
Spriter pivot and timing. It rejects canvas resizing, ink in unused cells and ink
within eight pixels of a cell edge. Check large changes to silhouettes in game.
The tool cannot infer where a joint belongs in a completely different pose.

While the sheets are present they own the corresponding frames. Edit the pages
instead of individual exported PNGs. The two portrait PNGs take precedence over
the configured paintings when UI generation is enabled. Remove the corresponding
portrait PNG from the pack to use the configured painting again. New equipment
added later can still build from its own files. Commit the sheets and rebuilt
outputs together. The installer skips the source folder.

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

## Slice a front-view concept

Drop one picture in the character folder, for example `brave_bea/brave_bea-concept.jpg`.
PNG, JPG and JPEG work. Use one standing figure facing forward, arms down, feet apart,
with a large head and a transparent or evenly colored background. Then run

```sh
python -m uv run tools/dst.py slice brave_bea
```

You can drop the picture in before the character exists: `dst new brave_bea` uses a folder
that holds only `brave_bea-concept.png` (or `.jpg`) and keeps the picture.
Use `--painting path/to/picture.png` for another filename, or `--dry-run` to list the
outputs without keeping them. Each run creates a fresh `brave_bea/concept-slices/`
folder (then `concept-slices-2/`, and so on). Normal installs skip these folders.
Your current rig, character settings and portraits stay untouched.

1. Open `preview.png` to check the cyan cuts on the trimmed `figure.png`. The tool
   estimates the neck, coat hem and centre between the feet. It exports the head,
   torso and both arms, hands, legs and feet as transparent PNGs. Left and right
   refer to the viewer. Check `remainder.png` for pixels outside the cuts, such as a
   trailing braid. It only appears when there are leftover pixels.
2. For a closer fit, edit `layout.json`. Each key names a PNG and each value is a
   polygon of at least three integer `[x, y]` points measured from the top left of
   **figure.png**. For example, add `"pin": [[100, 210], [125, 210], [125, 234], [100, 234]]`
   for a badge at those coordinates. Polygons can overlap. Use lowercase letters,
   digits and underscores, starting with a letter. You can also supply your own
   layout from the start for a different pose.
3. Run again with your edited file. The new folder contains the revised PNGs and
   `boxes.json`, which records each trimmed piece's left, top, right and bottom
   edges in figure pixels. The right and bottom edges are exclusive.

```sh
python -m uv run tools/dst.py slice brave_bea --layout brave_bea/concept-slices/layout.json
```

To make menu art, pass the chosen figure to `dst art --painting` with the four
numbers from the `head` entry in its `boxes.json` as `--head-box`, separated by commas.
The figure already has transparency, so omit `--cutout`.

The pieces are starting artwork. Review boundaries where clothing, hands or hair
overlap. One view cannot supply hidden edges, profile and rear artwork, separate
expressions or the ghost. Paint those and fit each piece to its rig as described below.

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

## Give items their own art

### Equipment art style

The visual reference is the [Refined Spear inventory icon](https://dontstarve.wiki.gg/images/thumb/Refined_Spear_Icon.png/119px-Refined_Spear_Icon.png?c68468).
Equipment looks handmade and a little weathered. The silhouette identifies the item
at a glance. Ink marks and small changes in color tell the player what it's made of.

| Trident | Trap basket | Bow | Arrow | Baguette |
| :---: | :---: | :---: | :---: | :---: |
| <img src="../winnick/images/inventoryimages/winnick_trident.png" width="64" alt="Three silver tines and a teal grip"> | <img src="../winnick/images/inventoryimages/winnick_trap_basket.png" width="64" alt="Domed woven trap with a braided rim and teal rope handle"> | <img src="../watniss/images/inventoryimages/watniss_bow.png" width="64" alt="Crooked wooden bow with an olive wrap"> | <img src="../watniss/images/inventoryimages/watniss_arrow.png" width="64" alt="Chipped point and split ivory feathers"> | <img src="../wheeta/images/inventoryimages/wheeta_baguette.png" width="64" alt="Toasted crust with three pale cuts"> |

- **Shape.** Long tools run from lower left to upper right in the inventory. The trap has
  a low, uneven rim with a dark opening above crossed twigs. Clear gaps separate the trident's
  tines and the bowstring from the limbs.
- **Ink.** Uneven near-black contours taper into sharp corners. Short, broken strokes
  follow the wood grain, curve around rope and cross the shadowed side of the crust.
  The outside contour is stronger than the interior marks.
- **Color and light.** Muted olive, brown and straw cover most surfaces. Faded teal
  picks out the trident grip. A flat gray face and dark, chipped edges define each
  tine and the flint arrowhead. Feathers and exposed bread crumb are warm ivory. The darkest
  shadows sit under bindings and between strips of wicker.
- **Framing.** These inventory icons use a transparent 64 × 64 canvas with at least
  four pixels of clear margin around every tip and loose thread.
  There is no background, glow or cast shadow.
- **In play.** The same materials and markings carry through to every frame. The hand
  pivot sits on the grip or the basket's rope handle. The arrow points right in its
  flight frame. Held and ground sprites have their own dimensions and pivots in
  the item's Spriter file.

The [trap reference](https://oyster.ignimgs.com/mediawiki/apis.ign.com/dont-starve/1/1b/TrapFrame.jpg)
shows how little detail a small prop needs. A few broken ink lines describe the weave.
The ribs curve over the dome, the reeds end unevenly and one side falls into shadow. At thumbnail size,
the gap under the rim and the forked stick distinguish the set trap from the sprung one.

Winnick's throwable basket has a low wicker dome and a wide braided rim. The
unmarked weave leaves the short teal throwing loop easy to spot. The inventory
and held sprites show the open underside. The `side` animation uses that same pose
in flight and on water. On land, `idle` props the rim on a twig. In `trap_pre` the
basket lifts clear of the twig and drops flat. The closed basket rustles in
`trap_loop` while the catch stays hidden.

The same economy of line carries through the other items. The trident's center tine
rises above two hooked barbs. Short twig stubs break up the bow's curve while the
string stays taut. The arrow has a straight shaft and two ragged rows of feathers.
The baguette is a long, evenly thick loaf with rounded ends and three diagonal cuts.
Each cut has a jagged dark lip around pale crumb. Short cracks and patches of
crosshatching along the toasted edge give the crust its brittle appearance.

### Connect the item artwork

The full-size equipment drawings live in each character's `tools/concept/items/`
folder. When changing a drawing, export the inventory PNG and each affected rig
frame before building. For Winnick's basket, `trap_basket.png` supplies the set
pose, `trap_basket_full.png` the sprung pose and `trap_basket_flight.png` the
inventory, held and airborne poses.

The 64-pixel inventory slot applies only to the icon. The equipped drawing uses
the player's hand as its pivot. The compiler reads optional `dst_scale` and
`dst_angle` attributes on the held sprite's SCML `<file>` entry. Their defaults
are 1 and 0 degrees counterclockwise. This keeps the source sheet, ground pose
and inventory icon independent of the equipped size. Measure the visible ink
in the compiled pose. Winnick's trident spans about 320 units, Wheeta's loaf
about 260 and Watniss's bow about 310 across its tips. Watniss uses the blowdart
animation to shoot. In the equipped sprite the string runs below the grip, so the
firing pose brings the string toward her and the wooden limbs toward the target.

The player requests frame 1 of `swap_object` while standing and running. Attacks
can request other frames. For a single static hand sprite, the repository compiler
reads `dst_duration="9"` on the frame 0 `<file>` in the item's SCML. That sprite
covers indices 0 through 8. A file without this attribute covers one index.

Worn equipment uses different frame numbers. Watniss's quiver uses `swap_body`
frames 0–5 for the chest strap, 6–8 for the back view and 9–12 for the quiver
behind the torso. A single pose can show the strap and quiver together. Wheeta's
rock uses `swap_hat` frame 4 in `hide_idle`. Its bottom edge sits at ground level.

Items from `dst add item` (the bow, the trident, ...) borrow the game's art until you give
them yours. `dst list` shows which: `item bow (stand-in art)` or `item bow (own art)`. Each
item's stand-in is the `art` table in `scripts/brave_bea_<item>_def.lua`, and its
comments name every picture it needs. Watniss (`watniss/`) is a complete example.

1. For each item, make a rig folder `tools/items/brave_bea_<item>/` with its PNG symbols,
   its Spriter file and its `anim.bin` (the ground, held and other animations). Once the
   file in step 2 exists, `dst build` compiles it into `anim/brave_bea_<item>.zip`, and its picture into
   `images/inventoryimages/brave_bea_<item>.tex` and `.xml`.
2. Name the art in `scripts/brave_bea_item_art.lua`: one table per item (or per piece: the
   bow has `bow`, `arrow`, `shot` and `quiver`), with the same keys as the stand-in
   (`assets`, `bank`, `build`, `anim`, `swap_build`, `swap_symbol`, `image`, `atlas`, ...).
3. Run `dst add item brave_bea <item>` again. It switches the item to your art once both
   the rig folder and `brave_bea_item_art.lua` exist; until then `dst next` reminds you.

`dst verify` reads your anim files and checks every name in `brave_bea_item_art.lua`
against them: banks, builds, held and worn symbols, animations, files and atlas pictures.
A misspelled name otherwise only shows up in the game as an invisible or frozen item.
Names that don't start with `brave_bea_` are the game's own, like the quiver's
`ui_icepack_2x3` window, and aren't checked.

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
