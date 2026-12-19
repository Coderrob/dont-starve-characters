# 2. Start your character

The `dst` tool makes a new character for you: a folder with working code, a plain
placeholder look, and every picture the game needs. It plays right away, so you can try
it in the game before you change anything.

In these steps, replace `brave_bea` with **your** folder name, and `Brave Bea` with your
character's full name.

## Step 1: Open Git Bash in the repository

1. Open the `dont-starve-characters` folder.
2. Right-click an empty spot in the folder and pick **Open Git Bash here**.

## Step 2: Set up the tools (once)

The tools are written in Python. You need Python 3.10 or newer from
[python.org](https://www.python.org/downloads/) (tick **Add Python to PATH** when you
install it). Then type these two lines. The first installs **uv**, which fetches
everything else the tools need; the second does that fetching.

```sh
python -m pip install uv
python -m uv sync
```

Check that everything is ready:

```sh
python -m uv run tools/dst.py doctor
```

Every line should say `[ok]`. The font line is optional.

All the commands in these guides start with `python -m uv run tools/dst.py`. In the text
we shorten that to `dst`, so `dst set` means `python -m uv run tools/dst.py set`.

## Step 3: Make your character

Type this on one line. `--gender` is one of `FEMALE`, `MALE`, `ROBOT`, `NEUTRAL` or `PLURAL`.

```sh
python -m uv run tools/dst.py new brave_bea --full-name "Brave Bea" --gender FEMALE
```

It takes a few seconds. Now there is a new folder, `brave_bea`, next to `awesome_isla`.
The tool tells you what it made, what it chose for you, and your next steps:

```text
Made brave_bea in D:\dont-starve-characters\brave_bea
  code: modinfo.lua, modmain.lua and scripts/, from common/templates/character
  placeholder art: the template's body in exported/, and a drawn figure for the portraits ...
  author: Your Name (from git's user.name); change it with `dst set brave_bea --author ...`
  voice: willow (picked for FEMALE); change it with `dst set brave_bea --voice ...`
Next steps for brave_bea (see them again with `dst next brave_bea`):
  write its select-screen text: ... set brave_bea --title "The ..." --quote "..." ...
  ...
```

You can give the select-screen text straight away, too. `dst new` takes every option
`dst set` takes (below), so one command can make a finished-looking character:

```sh
python -m uv run tools/dst.py new brave_bea --full-name "Brave Bea" --gender FEMALE --title "The Fearless" --quote "Nothing scares me!" --perk "Never gets scared" --perk "Hates the dark" --about "Bea isn't afraid of anything. Almost."
```

More options: `--author "Your Name"` puts your name on the **Mods** screen (without it, the
tool uses your Git name), `--voice wendy` picks whose voice sounds they use (without it,
one is picked for the gender), `--no-build` skips making the art for now, and `--dry-run`
shows what would be made without making anything.

The folder name must use lowercase letters, digits and `_`, and start with a letter. It
can't be a name the game already uses, like `wilson`. The in-game name is the last word of
the full name (`Bea`); give `--name Bea` to choose it, or change it later with `dst set`.
(Older versions of these guides used `--name` for the full name. That still works when
there's no `--full-name`, with a note.)

Lost track of what's left to do? `dst next brave_bea` lists what's still placeholder (the
template body, the drawn portraits, the starter text) and the command for each. `dst list`
and `dst verify` mention it too, without failing.

To start with add-ons already in, add `--with` once for each one, like
`--with pet --with perk:damage`. See "Add a pet or perks" below.

## Step 4: Try it in the game

```sh
python -m uv run tools/dst.py install brave_bea
```

Start the game, turn on **Brave Bea** in **Mods**, and pick her in a new world. She
looks like the game's template character, with a simple drawing for her portraits.
Guides 3 and 4 give her powers and a real look.

## Change the basics with `dst set`

`dst set` changes your character's names, story and stats for you. It finds the right line
in the right file, so you don't have to. To see the current values:

```sh
python -m uv run tools/dst.py set brave_bea
```

To change some, name them. For example:

```sh
python -m uv run tools/dst.py set brave_bea --health 175 --speed 1.1 --title "The Fearless" --quote "Nothing scares me!"
```

It says what each one was and is now, like `title: The Brand New -> The Fearless`. Add
`--dry-run` to see that without changing anything. `--dry-run` works on `new`, `add`,
`remove`, `items`, `art`, `slice` and `rename` too.

| Option | What it changes |
| --- | --- |
| `--full-name` | The name on the select screen and the **Mods** screen. It also remakes the nameplate. Up to 30 letters, digits, spaces, `'` and `-`. |
| `--name` | The short name the game shows in the world, and in the pet's name. Same rules as `--full-name`. |
| `--title`, `--quote`, `--about` | The words on the select screen. `--quote` changes the wardrobe's quote too. Type the quote without quote marks: the tool adds them. |
| `--perk` | The lines about powers on the select screen. Use it once per line; together they replace the old lines. Don't type the `*` at the start: the tool adds it. They are only words: to give the power itself, add a perk (below) or write it (guide 3). |
| `--bio` | The lobby's favorite and least favorite things, written `Title: what it says`, like `--bio "Favorite Color: Green"`. Use it once per entry, up to 3; together they replace the old ones. |
| `--description` | What the **Mods** screen says about your mod. |
| `--skin-description` | What the wardrobe says about her everyday look. |
| `--survivability` | How hard she is to survive as. The game's own characters use `Slim`, `Grim` or `None`. |
| `--health`, `--hunger`, `--sanity` | Her stats. Wilson has 150 health, 150 hunger and 200 sanity. |
| `--speed` | How fast she walks. 1 is normal; 1.1 is a little faster. |
| `--voice` | Whose voice sounds she uses: one of the game's characters, like `wilson`, `willow`, `wendy` or `wx78`. `dst new` picks one for the gender. |
| `--gender` | `FEMALE`, `MALE`, `ROBOT`, `NEUTRAL` or `PLURAL`. The game uses it for "he", "she" or "they" in death announcements and when someone examines her skeleton. |
| `--author`, `--version`, `--bump` | For the **Mods** screen. `--bump patch` counts `1.0.0` up to `1.0.1`; `minor` gives `1.1.0` and `major` gives `2.0.0`. Use `--version` or `--bump`, not both. |

It only works on lines it recognizes. If you rewrote a line by hand, it shows the line it
was looking for and changes nothing, so edit that one by hand too (guide 3).

It changes only the line it names. Other text that mentions the name, like the "about me"
story, the bios, the descriptions and your `README.md`, keeps the old name: change those
with the options above, or by hand (guide 3).

`dst next`, `dst list` and `dst verify` say which text is still what `dst new` wrote, like
`still placeholder: bios, description, speech`, so nothing ships saying "Still deciding.".

## Change starting items with `dst items`

```sh
python -m uv run tools/dst.py items brave_bea --add flint --add spear --remove torch
```

Use the item's code name (its *prefab*), like `flint` or `spear`. With no `--add` or
`--remove`, it lists them.

## Add a pet, perks or items (optional)

Characters can have add-ons: ready-made features that the tool wires in for you. To see
which ones there are, and the settings each one has:

```sh
python -m uv run tools/dst.py list
```

To give your character a pet Tallbird (it hatches from an egg they start with, eats only
rot, guards them, grows up, and turns back into its egg if it dies):

```sh
python -m uv run tools/dst.py add pet brave_bea
```

To take it away again, use `remove` instead of `add`. Running `add` again is safe: it
puts back the tool's part of `modmain.lua` and the shared code, and keeps any changes you
made to the pet's own files (`scripts/brave_bea_tallbird_def.lua` and
`scripts/prefabs/brave_bea_tallbird.lua`). Add `--force` to replace those files too.

Perks are small powers. Each one has a setting you can change with `--set`:

```sh
python -m uv run tools/dst.py add perk brave_bea damage --set multiplier=1.5
python -m uv run tools/dst.py add perk brave_bea hunger_rate --set rate=0.75
```

| Perk | What it does | Setting |
| --- | --- | --- |
| `damage` | Hits harder. | `multiplier`: 1 is normal. Starts at 1.25; from 0 to 10. |
| `armor` | Blocks part of every hit. | `share`: 0.2 blocks a fifth. Starts at 0.2; from 0 to 0.9. |
| `hunger_rate` | Gets hungry slower or faster. | `rate`: 1 is normal. Starts at 0.75; from 0 to 10. |
| `sanity_regen` | Slowly regains sanity. | `points` each minute. Starts at 2; below 0 drains sanity. |
| `afraid_of_dark` | Loses sanity faster at dusk, at night and in caves. | `multiplier`: how many times the normal drain. Starts at 2; from 0 to 10. |
| `needs_company` | At night, loses extra sanity unless another living player is near. | `points` each minute (starts at 5) and `radius` (starts at 12; 4 is about one tile). |
| `tent_nightmares` | Sleeping in a tent, a nightmare wakes her and costs sanity. A bedroll or Siesta Lean-to is fine. | `seconds` before she wakes (starts at 4) and `sanity` lost (starts at 10). |
| `enemy_magnet` | Nearby creatures that can fight pick on him. Pets, followers and Chester don't. | `radius` (starts at 8) and `period`, seconds between checks (starts at 2). |
| `fishing` | With a fishing rod at a pond, fish bite sooner, and sometimes he catches two. | `wait`: share of the normal wait, starts at 0.4. `bonus_chance` starts at 0.3. |
| `loves_fish` | Fish foods give more hunger and sanity. | `bonus` multiplier (starts at 1.5) and extra `sanity` per fish (starts at 5). |
| `fish_slap` | He can hold a live fish and hit with it. Each hit makes it go off a little. Only he can. | `damage` (starts at 20) and `spoil_per_hit` (starts at 0.05). |
| `fireside_therapy` | At night beside a burning fire, she says therapist lines now and then, and every living player near her (her too) slowly gains sanity. | `points` each minute (starts at 10), `radius` (8), `fire_distance` (6) and `talk`, seconds between lines (about 8). |
| `calming_presence` | Creatures fighting a player near her may calm down and leave that player alone for a while. Hitting one ends it. Bosses don't calm. | `radius` (8), `chance` each check (0.25), `period` (2) and `calm` seconds (6). |
| `afraid_of_spiders` | Loses sanity fast while a spider (any kind) or a spider den is near. | `points` each minute (starts at 20) and `radius` (8). |
| `plant_therapy` | Tends (talks to) nearby farm crops, so each stage grows faster, and a ripe crop she harvests may bring a second one. | `radius` (6), `speed` (1.5 = half again as fast) and `bonus_chance` (0.5). |
| `beefalo_whisperer` | Angry beefalo near her (in heat, or fighting a player) calm down and leave their target alone for a while. | `radius` (10), `period` (1) and `calm` seconds (10). |

Write numbers like `1.5` or `0.5`, not `.5`. There are several perks, so always name the
one you mean: `dst add perk brave_bea` alone asks you to choose.

The tool remembers your settings, so running `add` again keeps them. To change one, run
`add` again with a new `--set`. `remove` takes an add-on out again, like
`dst remove perk brave_bea damage`. If you changed one of an add-on's files, `remove`
leaves it in place; add `--force` to delete it anyway.

Items are things only your character can craft. They're in the crafting menu's tab with your
character's portrait, and in the game's matching tab too (Weapons for the trident, say).
They use the game's art (a blow dart, the Bush Hat and so on) until you give them your own:
each item's `scripts/brave_bea_<item>_def.lua` has one `art` table that names its pictures (guide 4 shows how to use your own).

```sh
python -m uv run tools/dst.py add item brave_bea trident
python -m uv run tools/dst.py add item brave_bea bow --set damage=40 --set range=14
```

| Item | What it is | Recipe | Settings |
| --- | --- | --- | --- |
| `bow` | A bow, arrows and a quiver. Wear the quiver (body slot, holds only the arrows) and the bow shoots one arrow per shot, from far away. Arrows hit harder the closer the target. With no arrows it only bashes. | Bow: 1 Rope, 3 Twigs. 4 arrows from 1 Twig, 1 Flint and 1 Crow, Redbird, Snowbird or Canary Feather. Quiver: 1 Pig Skin, 1 Rope. | `damage` (34), `close_bonus` (0.25 = a quarter more up close), `range` (12), `uses` (100), `arrows` made per craft (4), starting bows `start` (0), `start_quiver` (0 or 1), `start_arrows` (0 to 20, default 0) |
| `baguette` | A stale baguette that fights like a spear, only harder. | 3 Seeds, 1 Ash | `damage` (51), `uses` (150), `start` (1) |
| `trident` | A trident that fights like a spear. | 1 Log, 3 Flint, 1 Rope | `damage` (42.5), `uses` (200), `start` (1) |
| `rock_disguise` | Worn on the head; use it to hide like the Bush Hat, and creatures after her forget her. Moving ends it. Needs Rocks in the inventory (they aren't used up). | 4 Rocks, 1 Rope | `rocks` needed (3; 0 for none), `start` (0) |
| `trap_basket` | The game's trap, but thrown. It catches what the trap catches where it lands; otherwise it lands as a set trap. | 6 Cut Grass, 2 Twigs, 1 Rope | `range` (8), `start` (0) |

`start` is how many she has when she first spawns (0 to 5); the lobby shows them with her
starting items. Counts like `uses`, `arrows`, `rocks` and `start` are whole numbers.

To start with Watniss's hunting kit, give the character a bow, a quiver and one
stack of 20 arrows. The `arrows` setting still controls how many one craft makes.

```sh
python -m uv run tools/dst.py add item brave_bea bow --set start=1 --set start_quiver=1 --set start_arrows=20
```

## Rename your character with `dst rename`

```sh
python -m uv run tools/dst.py rename brave_bea fearless_bea
```

This renames the folder, the files and the code names inside them, then rebuilds (add
`--no-build` to skip that). Worlds saved with the old name won't carry over, because the
game knows a character by their folder name. To change only the names players see, use
`dst set --full-name` (menus) or `--name` (in the world) instead.

If the old folder name is also part of a name the game or the tools use (like `skin` or
`ghost`), `rename` refuses, because renaming it everywhere would break those names. Make a
new character with `dst new` and copy your work over instead.

The game still has the old copy in its `mods` folder, so install the new one
(`dst install fearless_bea`) and turn the old one off in **Mods**.

It changes every place the id appears as a whole word. If your id is also an ordinary word
or an item's name (like `rose` or `ash`), check the speech file and starting items
afterwards, because those uses change too.

## What's in your folder

| File or folder | What it's for |
| --- | --- |
| `modinfo.lua` | The mod's name and description, shown in the game's **Mods** screen. |
| `modmain.lua` | Your character's name, story, stats and starting items. The game reads this first. |
| `scripts/prefabs/brave_bea.lua` | Your character's powers. |
| `scripts/prefabs/brave_bea_none.lua` | Connects your character to their art. You don't need to change it. |
| `scripts/speech_brave_bea.lua` | Lines your character says. |
| `anim/` | The character's builds: their art, ready for the game. Made by the tools. |
| `images/`, `bigportraits/`, `modicon.*` | Pictures for the menus, the map and the **Mods** screen. Made by the tools. |
| `exported/` | The sprites (body-part pictures) the builds are made from. |
| `tools/concept/brave_bea_figure.png` | The placeholder drawing the portraits are made from. |
| `character.json` | Settings for the art tools, the shared code and the add-ons. The tools keep it up to date. |
| `install.sh` | Installs your character into the game. |
| `README.md` | Instructions for players. You'll update it in guide 6. |

With a pet you'll also have `scripts/brave_bea_tallbird_def.lua` (the pet's stats, foods
and lines: change them there), `scripts/prefabs/brave_bea_tallbird.lua` (which loads it),
plus `scripts/brave_bea_petkit/` and `scripts/brave_bea_lines/`. Those two are
copies of the shared code in `common/lua/`, kept up to date by the tools. Don't edit them.

## Check your work

- [ ] `python -m uv run tools/dst.py doctor` shows your character as `[ok]`. If it says
  something is out of date, it names the command that fixes it.
- [ ] You can pick your character in the game.

Next: [3. Write the code](3-write-the-code.md)
