# 3. Write the code

Now you'll change the copied code so it describes **your** character. You'll edit four
files. Open your character's folder in your text editor.

**How to edit safely:**

- Change one thing at a time. Save the file. Then move on.
- Only change the words **inside quotes** (`"like this"`) or the **numbers**, unless a step
  tells you to change more.
- Keep every quote mark, comma and bracket. If you delete one by accident, the game can't
  read the file.
- Lines that start with `--` are notes for people. The game skips them.

## File 1: `modinfo.lua`: the mod's name

This is what players see in the game's **Mods** screen. Change:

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
has 150 of each.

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
favorite things. Change only the words in quotes:

```lua
STRINGS.CHARACTER_ABOUTME.brave_bea = "Bea is twelve and has never been scared of anything."
STRINGS.CHARACTER_BIOS.brave_bea = {
    { title = "Favorite Color", desc = "Green." },
    { title = "Favorite Thing", desc = "Her lucky boots." },
    { title = "Least Favorite Thing", desc = "Being told to wait." },
}
```

### Names in the game

Near the bottom:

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

### Remove Isla's powers you don't want

Isla's powers are set up near the bottom, in the part that starts with
`local master_postinit = function(inst)`. Each power has a note above it that starts
with `--`. To remove a power, delete the lines listed for it.

| To remove... | In `master_postinit`, delete... | In `onbecamehuman`, also delete... |
| --- | --- | --- |
| Never gets hungry | the lines under `-- Never starves`, down to `inst:ListenForEvent("hungerdelta", KeepFull)` | `KeepFull(inst)` |
| No sanity loss | the lines under `-- No sanity drain`, down to `inst:ListenForEvent("sanitydelta", KeepSane)` | `KeepSane(inst)` |
| Monsters can't hurt her | the 3 lines under `-- No damage from enemies` | nothing |
| Glows in the dark | nothing | `StartGlow(inst)` |

You can leave the functions they used (like `local function KeepFull`) in the file. They
don't do anything if nothing calls them.

### Add new powers

Put each new line inside `master_postinit`, just above the line `inst.OnLoad = onload`.

**Walk faster or slower.** In `onbecamehuman`, find this line and change the last number.
`1` is normal speed, `1.25` is a quarter faster, `0.9` is a bit slower:

```lua
inst.components.locomotor:SetExternalSpeedMultiplier(inst, "brave_bea_speed_mod", 1.25)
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
inst.soundsname = "wendy"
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

Change Isla's lines to sound like your character. You don't have to change them all at
once.

**About the other speech file:** `speech_brave_bea_more.lua` has thousands more lines, all
in Isla's voice. For now, either keep them, or make your character use the game's normal
lines instead. To use the normal lines, replace everything in `speech_brave_bea_more.lua`
with this one line:

```lua
return {}
```

Any line your character doesn't have, the game fills in with Wilson's line.

## Check your work

- [ ] `modinfo.lua` has your mod's name and description.
- [ ] `modmain.lua` has your character's names, story, stats and starting items.
- [ ] Your character's powers are the ones you planned.
- [ ] Every file still has all its quote marks, commas and brackets.

You'll see whether the code works when you test in guide 5. If the game shows an error,
it names the file and line number to look at.

Next: [4. Make the art](4-make-the-art.md)
