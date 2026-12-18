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
- **Raises a pet Tallbird.** She starts with a Tallbird egg (and 4 rot to feed the baby). Put it on the ground and stay next
  to it for about 30 seconds, and it hatches into a baby Tallbird that thinks she's its mom. It
  follows her everywhere, keeping close, and fights anything that goes after her. It grows into
  a teen after 5 days and a full Tallbird 10 days after that, and stays her friend the whole time.
  - **It only eats rot.** Hand it rot, or it pecks up rot it finds on the ground nearby when it's
    hungry. It needs about one rot a day, and each rot heals it too. After a few days without
    rot it starts to starve. It doesn't get hungry while Isla is away.
  - **It never really dies.** If it's killed or starves, it turns straight back into an egg
    right where it was. Hatch it again and the cycle starts over, from a baby.
  - The egg can't be eaten, cooked or spoiled, and never goes bad from the cold or heat. It
    belongs to the first Isla who hatches it, and after that it only hatches for her. If she logs out or goes to the caves with it, she drops it,
    just like Chester's Eye Bone. The bird stays on the surface where it is, and comes
    back to her when she returns.
  - An Isla from a world saved before she had a pet gets her egg the next time she loads in.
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
| `scripts/awesome_isla_tallbird_def.lua`, `scripts/prefabs/awesome_isla_tallbird.lua` | Her pet's definition (stats, art from the game's own Tallbird, and lines for the egg and each stage), and the prefab file that loads it. Made by `tools/dst.py add pet` from [`common/addons/pet/tallbird`](../common/addons/pet/tallbird/), which also adds the marked pet block at the end of `modmain.lua` |
| `scripts/awesome_isla_petkit/` | How a pet behaves (hatching, following, food, guarding, growing, back to an egg). A copy of [`common/lua/petkit`](../common/lua/petkit/README.md) made by `dst build`: edit that folder, not this one |
| `scripts/awesome_isla_lines/` | Picking and saying her lines (used by her and her pet). A copy of [`common/lua/lines`](../common/lua/lines/lines.lua), like the petkit |
| `scripts/speech_awesome_isla.lua` | Her hand-written lines. Edit these by hand; they always win. |
| `scripts/speech_awesome_isla_more.lua` | Generated: every other default game line, rewritten in her voice |
| `exported/awesome_isla/` | Body-part sprites (Spriter `.scml` + PNGs) |
| `exported/ghost_awesome_isla_build/` | Ghost sprites |
| `anim/*.zip` | Compiled character and ghost builds |
| `bigportraits/`, `images/`, `modicon.*` | Portraits, avatars, map icon, name plates (`.png` source → `.tex` + `.xml`) |
| `tools/` | Isla-specific artwork and sprite generator |

### Speech

`modmain.lua` loads `speech_awesome_isla_more.lua` and merges `speech_awesome_isla.lua` on top of it,
key by key. A hand-written list (such as `COMBAT_QUIT`) replaces the whole list. To change a line,
add it to `speech_awesome_isla.lua`; don't edit the generated file by hand. Game updates add new lines
over time, and anything missing from both files falls back to the game's default line.

### Rebuilding the art

Use the [shared toolkit](../tools/README.md) from the repository root. Players can
install this folder by itself. Rebuilding the art requires the repository's tools and
templates as well as this folder.

```sh
python -m pip install uv     # once
python -m uv sync            # once, and after the packages in pyproject.toml change
python -m uv run tools/dst.py build awesome_isla
python -m uv run tools/dst.py verify awesome_isla
```

[`character.json`](character.json) selects the concept painting, templates, generator,
palette, shirt text, facial scale and portrait crops. The generator in
`tools/make_isla_art.py` knows Isla's particular drawing and rig. It creates both sets
of sprites and a ghost portrait for the shared UI generator. Shirt lettering supports
A, I, L, S or a blank shirt. This setting changes the player sprites. The printed
letters in the original portraits are part of their artwork.

If Impact is unavailable the build warns and reuses the two existing nameplate PNGs.
To redraw them, install the font or set `ui.font` to a suitable font file.

The front head uses the original painting. The profile and rear views use two matching
1774 × 887 sheets in `tools/concept/`. Keep the heads aligned in `turnaround.png` and
`turnaround_hat.png` so equipping a hat removes the bow without shifting the face.
The profile eye and cheek come from the animated face symbol.

`hair_split.py` separates the long locks from the head so they swing behind the arms.
The front pieces share the rear painting and overlap in the middle. This lets them
cover the shirt from behind while the back head keeps a full layer of hair underneath.
The profile uses its own moving lock. Each piece uses the idle animation transform
to line up with its head at rest.

The electric shock animation uses frame 3 of `headbase` and `headbase_hat`.
`tools/concept/shock.png` holds the two X-ray drawings side by side. The left
one has Isla's bow. The right one fits under a hat. Keep the sockets solid black
and the teeth on the same baseline when editing either drawing.

`ghost_art.py` keeps the template's floating silhouette, animated tail and dissolving
wisps. It adds the purple bow and round eyes from the concept painting and keeps
the expressive lids for angry, shy and hit poses. The avatar uses the resting pose.

The template's face frames are a cat's (almond eyes, cat nose, fangs). `face_frames.py` keeps
each expression's brows, lids and timing, but swaps in her round ringed eyes, nose stroke,
hatched blush and smile from the painting; open mouths become a rounded mouth with a tongue,
and grimaces a flat row of teeth. The head frames are 60px taller than the template's to fit the tips, and
the shared sprite writer updates the `.scml` so each frame keeps its pivot on the same pixel.
The autocompiler in Don't Starve Mod Tools will also rebuild everything from the PNGs and `.scml`,
if you have it installed.

### Uploading to the Workshop

Exclude `character.json`, `tools/`, `exported/`, `awesome-isla-concept.PNG` and any reference photos when uploading
to the Workshop.

Based on the [Extended Sample Character](https://forums.kleientertainment.com/forums/topic/46849-tutorial-using-extended-sample-character-template/) template.
