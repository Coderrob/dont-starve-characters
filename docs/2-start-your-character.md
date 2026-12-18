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
python -m uv run tools/dst.py new brave_bea --name "Brave Bea" --gender FEMALE
```

It takes a few seconds and ends with a line like
`Next: python -m uv run tools/dst.py install brave_bea, then see docs/3-write-the-code.md`.
Now there is a new folder, `brave_bea`, next to `awesome_isla`.

Two more options: `--author "Your Name"` puts your name on the **Mods** screen (without
it, the tool uses your Git name), and `--no-build` skips making the art for now.

The folder name must use lowercase letters, digits and `_`, and start with a letter. It
can't be a name the game already uses, like `wilson`. The in-game name is the last word of
the full name (`Bea`); you can change it with `dst set` (below).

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

| Option | What it changes |
| --- | --- |
| `--full-name` | The name on the select screen and the **Mods** screen. It also remakes the nameplate. Up to 30 letters, digits, spaces, `'` and `-`. |
| `--name` | The short name the game shows in the world, and in the pet's name. Same rules as `--full-name`. |
| `--title`, `--quote`, `--about` | The words on the select screen. |
| `--perk` | The lines about powers on the select screen. Use it once per line; together they replace the old lines. Don't type the `*` at the start: the tool adds it. They are only words: to give the power itself, add a perk (below) or write it (guide 3). |
| `--survivability` | How hard she is to play, like `Grim` or `Slim`. |
| `--health`, `--hunger`, `--sanity` | Her stats. Wilson has 150 health, 150 hunger and 200 sanity. |
| `--speed` | How fast she walks. 1 is normal; 1.1 is a little faster. |
| `--voice` | Whose voice she uses, like `wilson` or `willow`. |
| `--gender` | `FEMALE`, `MALE`, `ROBOT`, `NEUTRAL` or `PLURAL`. |
| `--author`, `--version`, `--bump` | For the **Mods** screen. `--bump patch` counts `1.0.0` up to `1.0.1`; `minor` gives `1.1.0` and `major` gives `2.0.0`. Use `--version` or `--bump`, not both. |

It only works on lines it recognizes. If you rewrote a line by hand, it shows the line it
was looking for and changes nothing, so edit that one by hand too (guide 3).

It changes only the line it names. Other text that mentions the name, like the "about me"
story, the skin description, `modinfo.lua`'s description and your `README.md`, keeps the
old name: change those by hand (guide 3).

## Change starting items with `dst items`

```sh
python -m uv run tools/dst.py items brave_bea --add flint --add spear --remove torch
```

Use the item's code name (its *prefab*), like `flint` or `spear`. With no `--add` or
`--remove`, it lists them.

## Add a pet or perks (optional)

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

Write numbers like `1.5` or `0.5`, not `.5`. There are several perks, so always name the
one you mean: `dst add perk brave_bea` alone asks you to choose.

The tool remembers your settings, so running `add` again keeps them. To change one, run
`add` again with a new `--set`. `remove` takes an add-on out again, like
`dst remove perk brave_bea damage`. If you changed one of an add-on's files, `remove`
leaves it in place; add `--force` to delete it anyway.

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
