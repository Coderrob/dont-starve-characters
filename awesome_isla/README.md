# Awesome Isla — a Don't Starve Together character mod

Play as **Awesome Isla**, a kind, excitable ten-year-old with long light-brown hair, a fluffy purple bow
headband, a grey raglan tee with purple sleeves and ISLA on the front, black leggings and purple shoes.

## How to play as Isla (step by step)

You need Don't Starve Together on Steam. The steps below are for a Windows computer.
It takes about 5 minutes.

### The easy way (if you have Git Bash)

1. Open **Git Bash** in this folder. (In the folder, right-click an empty spot and pick
   **Open Git Bash here**.)
2. Type `./install.sh` and press Enter.
3. It finds the game, checks Isla, and copies her in. Answer its questions if it asks any.
4. Then do **Part 2** and **Part 3** below.

If that doesn't work, use Parts 1 to 3 instead.

### Part 1: Put Isla in the game's mods folder

1. Open **Steam**.
2. Click **Library** at the top.
3. In the list on the left, find **Don't Starve Together**. Right-click it.
4. Point to **Manage**, then click **Browse local files**. A folder opens.
5. Double-click the folder named **mods** to open it.
6. Copy this whole folder (the one with this README in it) into the **mods** folder.
7. Give the copied folder a simple name, like `awesome_isla`. No spaces is best.
8. Open your new folder to check it. You should see `modinfo.lua` and `modmain.lua` right
   inside it. If you only see one more folder, you put it one folder too deep. Move it up
   one level.

### Part 2: Turn Isla on

1. Start **Don't Starve Together**.
2. On the main menu, click **Mods**.
3. Click the **Server Mods** tab.
4. Find **Awesome Isla** in the list. Her picture has a purple bow.
5. Click her name, then click **Enable** (or click the box next to her name).
   A green check mark shows she is on.
6. Click **Apply**. If the game asks to restart, say yes.

### Part 3: Start a world and pick Isla

1. On the main menu, click **Play**, then **Host Game**.
2. Pick an empty slot to make a new world. (Or pick an old world to add Isla to it.)
3. Click the **Mods** tab at the top. Make sure **Awesome Isla** has a green check mark.
4. Click **Generate World** (or **Resume** for an old world).
5. When the character list shows up, click **Awesome Isla**. Then click **Select**.
6. Have fun!

### Playing with friends

Every player in the world needs Isla too, even friends who pick someone else.
Each friend has to do **Part 1** on their own computer. If they don't, the game won't let them join.

### If something goes wrong

- **Isla is not in the Mods list.** Go back to Part 1, step 8. The `modinfo.lua` file must be
  right inside your Isla folder, not in a folder inside it. Then close the game and open it again.
- **The game says a mod crashed.** Turn Isla off in the Mods screen so you can play.
  Then ask a grown-up to look at the file `client_log.txt`. It is in
  `Documents\Klei\DoNotStarveTogether`. The last lines say what went wrong.
- **Using a Mac?** The mods folder is in a different place. In Part 1, after step 4,
  right-click **dontstarve_steam** and choose **Show Package Contents**. Then open
  **Contents**, then **mods**.

## Perks

- **Never starves.** Her hunger never drains, and anything that lowers it is topped right back up.
- **Never loses her cool.** Sanity doesn't drain at night, in the dark or near monsters, and any
  sudden loss is topped right back up, so shadow creatures never appear. (Lunacy areas behave normally.)
- **Glows in the dark.** She gives off a warm light about as bright as a hand-held torch, so
  she can always see at night and Charlie (the thing in the dark) leaves her alone. The glow
  goes away while she's a ghost and comes back when she's revived.
- **Monsters can't hurt her.** Damage from any other creature, player, trap, or Charlie in the dark is
  ignored. Healing still works. Every so often she says so, kindly ("Let's be friends instead!").
- **Talks like a ten-year-old.** Everything she says is in her own voice: kind, excitable,
  always sharing, and a little scared of the dark.

Stats and starting inventory are defined in `TUNING` in `modmain.lua`.

## For mod makers

### Layout

| Path | What |
| --- | --- |
| `modinfo.lua`, `modmain.lua` | Mod metadata, assets, character registration, speech merge |
| `scripts/prefabs/awesome_isla.lua` | The character prefab: stats, no-starve, no-sanity-drain, no-enemy-damage, her glow (`awesome_isla_light`) |
| `scripts/prefabs/awesome_isla_none.lua` | Base skin (normal + ghost builds) |
| `scripts/speech_awesome_isla.lua` | Her hand-written lines. Edit these by hand; they always win. |
| `scripts/speech_awesome_isla_more.lua` | Generated: every other default game line, rewritten in her voice |
| `exported/awesome_isla/` | Body-part sprites (Spriter `.scml` + PNGs) |
| `exported/ghost_awesome_isla_build/` | Ghost sprites |
| `anim/*.zip` | Compiled character and ghost builds |
| `bigportraits/`, `images/`, `modicon.*` | Portraits, avatars, map icon, name plates (`.png` source → `.tex` + `.xml`) |
| `tools/` | Python asset pipeline (see below) |

### Speech

`modmain.lua` loads `speech_awesome_isla_more.lua` and merges `speech_awesome_isla.lua` on top of it,
key by key. A hand-written list (such as `COMBAT_QUIT`) replaces the whole list. To change a line,
add it to `speech_awesome_isla.lua`; don't edit the generated file by hand. Game updates add new lines
over time, and anything missing from both files falls back to the game's default line.

### Rebuilding the art

You don't need Don't Starve Mod Tools. `tools/` has a small Python pipeline (`pip install pillow numpy`).
All of her art comes from the concept painting `awesome-isla-concept.PNG`.

```sh
# 0. cut the concept art out of its background -> tools/concept/awesome_isla_cutout.png
python tools/cutout_concept.py

# 1. sprites: the head is cut from the concept with a blank face (tools/concept_head.py),
#    every face expression gets her own eyes, nose, blush and mouth (tools/face_frames.py,
#    features from tools/concept_face.py), her long hair moves behind the body
#    (tools/hair_split.py), the template cat's leftover frames become hers
#    (tools/leftover_frames.py), the body parts are the template's, recoloured and detailed,
#    and her ghost is made next to it (tools/ghost_art.py)
python tools/make_isla_art.py tools/templates/esctemplate_parts exported/awesome_isla

# 2. compile the anim builds (build.bin + DXT5 atlases)
cd tools
python build_anim.py ../exported/awesome_isla ../exported/awesome_isla/awesome_isla.scml awesome_isla ../anim/awesome_isla.zip templates/player_anim.bin
python build_anim.py ../exported/ghost_awesome_isla_build ../exported/ghost_awesome_isla_build/ghost_awesome_isla_build.scml ghost_awesome_isla_build ../anim/ghost_awesome_isla_build.zip templates/ghost_anim.bin
python verify_build.py ../anim/awesome_isla.zip ../exported/awesome_isla
cd ..

# 3. portraits, avatars, icons, name plates (+ .tex/.xml), from the concept cutout
python tools/make_isla_ui.py .
```

In game the head is drawn over the arms, so `concept_head.py` splices her hair to shoulder
length (the hair down to the jaw, then the concept's own pointed tips); the portraits keep the
full length. `hair_split.py` then moves the hair below her ears out of the head and into the
`hairpigtails` pieces, which the game draws behind her body and arms, and sways when she moves.
Each piece uses the game's own head-to-pigtail transform, so at rest it lines up exactly.
The pieces also carry hair from well above the cut, hidden behind the head, and the head's
hair ends in pointed tips over them, so they stay joined when the hair swings.
From behind, the game draws her body in front of her head and only the two front pieces in
front of the body, so those pieces are painted from the back view's hair out to the middle of her
back (hidden behind her body when she faces you), one painting with its own outline and
pointed tips, so no stray outlines show inside the hair when they swing. The back head keeps
its hair too, so a big swing (chopping) shows hair under the pieces, not a gap.

The side and back views are drawn, not copied from the front (`concept_head.py`): the side
view is a profile facing right (drawn like the game's girls: a small pointed, upturned nose, little
lips and a smile, a pointed chin and a straight jaw back to an ear on the hairline; the whole
bow, hair over the top and down the back; the shape is the `PROFILE` list), placed where the side face sprite draws her eye; the back view is
all hair, painted with strands falling from the crown (`paint_hair`), under the bow and band.

The template (esctemplate) is a cat. `leftover_frames.py` replaces what was still the cat's:
the electric-shock x-ray head becomes the template's skull on an x-ray of her own hair and bow,
the cat-ear and tail bones are emptied, and the icon becomes her head. `ghost_art.py` gives
her ghost round eyes and her bow and drops the cat ghost's side tufts
(source art: `tools/templates/ghost_parts`).

The template's face frames are a cat's (almond eyes, cat nose, fangs). `face_frames.py` keeps
each expression's brows, lids and timing, but swaps in her round ringed eyes, nose stroke,
hatched blush and smile from the painting; open mouths become a rounded mouth with a tongue,
and grimaces a flat row of teeth. The head frames are 20px taller than the template's to fit the tips, and
`make_isla_art.py` rewrites the `.scml` so each frame keeps its pivot on the same pixel.
The autocompiler in Don't Starve Mod Tools will also rebuild everything from the PNGs and `.scml`,
if you have it installed.

### Uploading to the Workshop

Exclude `tools/`, `exported/`, `awesome-isla-concept.PNG` and any reference photos when uploading
to the Workshop.

Based on the [Extended Sample Character](https://forums.kleientertainment.com/forums/topic/46849-tutorial-using-extended-sample-character-template/) template.
