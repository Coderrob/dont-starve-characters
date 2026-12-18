# 3. Write the code

Now you'll change the code `dst new` made so it describes **your** character. It already
has your character's names everywhere; you'll fill in the story, stats and powers. You'll
edit four files. Open your character's folder in your text editor.

**The quick way:** `dst set` changes the names, story, stats, speed and voice for you, and
`dst items` changes the starting items (see [guide 2](2-start-your-character.md)). Ready-made
powers come as perks: `dst add perk`. Use this guide for anything those don't cover, or to
see how it works.

**How to edit safely:**

- Change one thing at a time. Save the file. Then move on.
- Only change the words **inside quotes** (`"like this"`) or the **numbers**, unless a step
  tells you to change more.
- Keep every quote mark, comma and bracket. If you delete one by accident, the game can't
  read the file.
- Lines that start with `--` are notes for people. The game skips them.
- Don't change anything between a `-- [dst add-on: ...]` line and its `-- [end add-on: ...]`
  line. The tool writes that part and replaces it the next time it runs.

## File 1: `modinfo.lua`: the mod's name

This is what players see in the game's **Mods** screen. It already has the name you
picked. Change the description (or use `dst set brave_bea --description "..."`), and
anything else you like:

```lua
name = "Brave Bea"
description = "Play as Brave Bea, who is never afraid of anything!"
author = "your name or nickname"
version = "1.0.0"
```

Every time you share a new version, make the version number bigger, like `"1.0.1"`.

## File 2: `modmain.lua`: name, story and stats

### Stats

These numbers are the character's health, hunger and sanity. Wilson, the first character,
has 150 health, 150 hunger and 200 sanity.

```lua
TUNING.BRAVE_BEA_HEALTH = 150
TUNING.BRAVE_BEA_HUNGER = 150
TUNING.BRAVE_BEA_SANITY = 200
```

### Starting items

These are the items your character starts with. Each one is the game's name for the item,
in quotes, with a comma after it:

```lua
TUNING.GAMEMODE_STARTING_ITEMS.DEFAULT.BRAVE_BEA = {
    "torch",
    "carrot",
}
```

Some item names: `"torch"`, `"flint"`, `"twigs"`, `"cutgrass"`, `"carrot"`, `"berries"`,
`"axe"`, `"pickaxe"`, `"spear"`. The Don't Starve wiki shows the game name of every item.
Use `{}` for no starting items.

### The character select screen

Change the words inside the quotes:

```lua
STRINGS.CHARACTER_TITLES.brave_bea = "The Fearless"
STRINGS.CHARACTER_NAMES.brave_bea = "Brave Bea"
STRINGS.CHARACTER_DESCRIPTIONS.brave_bea = "*Never scared of the dark\n*Walks extra fast"
STRINGS.CHARACTER_QUOTES.brave_bea = "\"Nothing scares me!\""
STRINGS.CHARACTER_SURVIVABILITY.brave_bea = "Slim"
```

Two tricks:

- `\n` starts a new line. Each power in the description starts with `*` on its own line.
- To put a quote mark **inside** the words, type `\"`, like in the quote above.

### The "about me" panel

`CHARACTER_ABOUTME` is your short story. `CHARACTER_BIOS` has the favorite and least
favorite things. Change only the words in quotes, or let the tool do it:
`dst set brave_bea --about "..." --bio "Favorite Color: Green." --bio "Favorite Thing: ..."`.

```lua
STRINGS.CHARACTER_ABOUTME.brave_bea = "Bea is twelve and has never been scared of anything."
STRINGS.CHARACTER_BIOS.brave_bea = {
    { title = "Favorite Color", desc = "Green." },
    { title = "Favorite Thing", desc = "Her lucky boots." },
    { title = "Least Favorite Thing", desc = "Being told to wait." },
}
```

### Names in the game

Near the bottom. If you change `STRINGS.NAMES.BRAVE_BEA` by hand and your character has a
pet, run `dst add pet brave_bea` afterwards so the pet's name changes too (or use
`dst set brave_bea --name`, which does both).

```lua
STRINGS.NAMES.BRAVE_BEA = "Bea"
STRINGS.SKIN_NAMES.brave_bea_none = "Brave Bea"
STRINGS.SKIN_QUOTES.brave_bea_none = "\"Nothing scares me!\""
STRINGS.SKIN_DESCRIPTIONS.brave_bea_none = "Her green jacket and lucky boots."
```

### Boy, girl or neither

The last line says what kind of character this is:

```lua
AddModCharacter("brave_bea", "FEMALE", skin_modes)
```

Use `"FEMALE"`, `"MALE"`, `"ROBOT"`, `"NEUTRAL"` or `"PLURAL"`.

## File 3: `scripts/prefabs/brave_bea.lua`: powers

This file is where the powers live. It's the hardest file, so go slowly.

### Add powers

For a common power, try a perk first: `dst add perk brave_bea damage --set multiplier=1.25`
does the "hit harder" power below, and `dst list` shows the others. For anything else,
write it here.

A perk and a hand-written power for the same thing multiply together: the `damage` perk
with `damagemultiplier = 1.25` below hits 1.25 × 1.25 times as hard. Use one or the other.

Powers are set up near the bottom, in the part that starts with
`local master_postinit = function(inst)`. Put each new line just under the note
`-- Powers go here.`

**Walk faster or slower.** Near the top, change this number. `1` is normal speed, `1.25`
is a quarter faster, `0.9` is a bit slower:

```lua
local WALK_SPEED = 1.25
```

**Get hungry faster or slower.** `1` is normal, `1.5` is hungrier, `0.75` is less hungry:

```lua
inst.components.hunger.hungerrate = 1.5 * TUNING.WILSON_HUNGER_RATE
```

**Hit harder.** `1` is normal, `1.25` is a quarter harder:

```lua
inst.components.combat.damagemultiplier = 1.25
```

**Lose sanity faster at night.** `1` is normal, `2` is twice as fast:

```lua
inst.components.sanity.night_drain_mult = 2
```

### Voice sounds

This line picks which character's grunts and mumbles yours uses when talking:

```lua
inst.soundsname = "wilson"
```

Try `"wilson"`, `"willow"`, `"wendy"`, `"wolfgang"`, `"wickerbottom"`, `"woodie"` or
`"webber"`.

## File 4: `scripts/speech_brave_bea.lua`: what they say

When your character looks at something, they say a line about it. This file holds those
lines. It looks like this:

```lua
return {
  ANNOUNCE_HUNGRY = "My tummy's rumbling!",
  DESCRIBE = {
    EVERGREEN = "A tree! I could climb that.",
    CARROT = "Crunchy!",
  },
}
```

- The word on the left (like `CARROT`) is the game's name for the thing, in CAPITALS.
- The words on the right, in quotes, are what your character says.
- Every line ends with a comma.

Change these lines and add more to make them sound like your character. You don't have
to write them all at once: any line your character doesn't have, the game fills in with
Wilson's line.

**Add-ons say things too.** A pet says a line when it hatches (`ANNOUNCE_PET_HATCH`), the
bow has a description (`DESCRIBE.BRAVE_BEA_BOW`), the fishing perk cheers a bonus fish
(`ANNOUNCE_BONUS_FISH`), and so on. Each add-on fills in its own line until you write
yours here:

```lua
  ANNOUNCE_PET_HATCH = { "Hello, little one!" },
  DESCRIBE = {
    BRAVE_BEA_BOW = "Never misses. Well, hardly ever.",
  },
```

To see how much your character says in its own words, and which add-on lines are still
the add-on's:

```sh
python -m uv run tools/dst.py speech brave_bea
python -m uv run tools/dst.py speech brave_bea --game-dir "C:/Program Files (x86)/Steam/steamapps/common/Don't Starve Together" --missing
```

With `--game-dir` (the game's folder, the one with `data/` in it) it also counts how many
of Wilson's lines your character has, by group (`DESCRIBE`, `ANNOUNCE`, `ACTIONFAIL`, ...),
and `--missing` lists the ones it doesn't have yet, so you can pick some to write. One
line for a thing (`EVERGREEN = "A tree!"`) covers all its states (burnt, chopped, ...).

## Check your work

- [ ] `modinfo.lua` has your mod's name and description.
- [ ] `dst next brave_bea` lists no "write its own text" or speech step.
- [ ] `modmain.lua` has your character's names, story, stats and starting items.
- [ ] Your character's powers are the ones you planned.
- [ ] Every file still has all its quote marks, commas and brackets.

You'll see whether the code works when you test in guide 5. If the game shows an error,
it names the file and line number to look at.

Next: [4. Make the art](4-make-the-art.md)
