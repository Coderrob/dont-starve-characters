# petkit: give a character a pet

A pet that hatches from an egg its owner starts with, follows them like a chick
follows its mother, eats only the foods you choose, protects its owner, grows
through stages, and turns back into its egg when it dies. Awesome Isla's pet
Tallbird is built with it, from the preset in
[`common/addons/pet/tallbird/`](../../addons/pet/tallbird/).

## The quick way

```sh
python -m uv run tools/dst.py add pet brave_bea
```

This gives the character the Tallbird preset: its definition in
`scripts/brave_bea_tallbird_def.lua` (change its stats, foods and lines there), its
prefabs in `scripts/prefabs/brave_bea_tallbird.lua`, a marked block at the end of
`modmain.lua` (its starting egg, names and default lines), and the `lines` and `petkit`
libraries. The prefab file and the modmain block both `require` the one definition, so
they always agree. `remove pet` takes all of it out again. Owners get their egg in old
saves through [`starter.lua`](starter.lua).

## Add a pet to a character by hand

1. List the libraries in the character's `character.json`. `petkit` needs `lines`
   too, and `lines` gives the pet's `say` function (below):

   ```json
   { "id": "brave_bea", "lua": ["lines", "petkit"] }
   ```

2. Run `python -m uv run tools/dst.py build brave_bea`. This copies the kits to
   `brave_bea/scripts/brave_bea_petkit/` and `brave_bea/scripts/brave_bea_lines/`. Never
   edit those copies: `dst verify` fails if they differ from `common/lua`. Edit
   `common/lua` and rebuild.

3. Write the definition (below) as a module, for example
   `scripts/brave_bea_pet_def.lua`, that ends with `return PET`. One module means the
   prefab file and `modmain.lua` share one table and can't drift apart.

4. Write a prefab file, for example `scripts/prefabs/brave_bea_pet.lua`, that makes its
   prefabs:

   ```lua
   local PET = require "brave_bea_pet_def"
   local Egg = require "brave_bea_petkit/egg"
   local Pet = require "brave_bea_petkit/pet"

   return Egg.Make(PET), Pet.MakeStage(PET, "brave_bea_pup")
   ```

5. In `modmain.lua`, add the prefab file to `PrefabFiles`, put the egg in the
   character's starting items, and add `STRINGS.NAMES` for the egg and each stage.
   Give the character the speech lines named in `speech`. Then hook up the owner, which
   tags the character with `owner_tag` and gives old saves the egg once (their save
   remembers it as `<pet_tag>_egg_given`):

   ```lua
   local PET = GLOBAL.require("brave_bea_pet_def")
   AddPrefabPostInit("brave_bea", GLOBAL.require("brave_bea_petkit/starter").OwnerPostInit(PET))
   ```

## The definition

Every field is required unless it says otherwise. The kit only reads the definition
and never changes it, so one table can be shared by all of a pet's prefabs.

| Field | What it is |
| --- | --- |
| `owner_tag` | Tag the owner's character has (the character's prefab adds it) |
| `pet_tag` | Tag for this kind of pet. The owner's pets never fight each other |
| `say(player, key)` | Function that makes `player` say one line for `key`. The `lines` library makes one: `Lines.Sayer("BRAVE_BEA")`. A speech key may hold a list of lines (one is picked at random) or a single line |
| `speech.hatch`, `speech.reborn`, `speech.full` | Keys passed to `say` when it hatches, turns back into an egg, or won't eat |
| `foods` | Optional. Set of food prefabs it eats, like `{ spoiled_food = true }` |
| `food_tags` | Optional. Item tags it eats anything with, like `{ "spoiledfood" }` (Rot, Rotten Eggs and spoiled fish). Give `foods`, `food_tags` or both |
| `food_types` | Eater food types that include those foods, like `{ FOODTYPE.GENERIC }` |
| `reborn_fx` | Effect prefab played when it turns back into an egg, like `"small_puff"` |
| `guard.defend_dist` | How far around its owner it looks for things attacking them |
| `guard.give_up_dist` | How far from its owner it chases before giving up |
| `leash_dist` | Optional. Farther than this from its owner (who may be on a boat, where it can't follow), it waits: no hunger, no growing. Default `30` |
| `chase.max_time`, `chase.give_up_dist` | Optional. How many seconds it chases one target, and how far from where the chase started it gives up. Default `8` and `15` |
| `egg` | The egg (below) |
| `stages` | Each growth stage, keyed by prefab name (below) |

### `egg`

| Field | What it is |
| --- | --- |
| `name` | Egg prefab name |
| `hatches` | Stage prefab it hatches into |
| `hatch_state` | Stategraph state the new pet starts in, like `"hatch"` |
| `hatch_time` | Seconds the owner must stay near it, on the ground, to hatch it |
| `near_dist` | How near the owner has to be |
| `bank`, `build`, `image` | Its animation bank and build, and inventory image name |
| `anims.rest`, `anims.start`, `anims.warm` | Resting, starting to hatch, and hatching (looped) animations |
| `float_offset`, `float_scale` | How it floats on water |
| `deps` | Prefabs it needs loaded, like the first stage and the game prefab whose art it uses |

### Each stage

| Field | What it is |
| --- | --- |
| `art(inst)` | Sets physics, animation bank and build, and shadow (runs on clients too) |
| `master(inst)` | Server-only extras, like burnable and freezable |
| `tags` | Extra tags, like `"smallcreature"` |
| `stategraph` | Stategraph name. See "What the stategraph needs" below |
| `idle_state` | Optional. The state a pet starts in when it grows into this stage. Default `"idle"` |
| `grow_state` | Optional. The state that plays the grow-up animation and then calls `inst.userfunctions.SpawnTeen` or `SpawnAdult`. Default `"growup"`. If the stategraph has no such state, or this is `false`, the pet grows straight away |
| `hit_symbol` | Optional. Animation symbol where hit effects show. Default `"head"` |
| `health`, `damage`, `attack_period`, `range` | Combat stats |
| `hunger`, `starve_time`, `starve_kill_time` | Max hunger, seconds to go from full to starving, and seconds of starving that kill it |
| `food_hunger`, `food_heal` | Hunger one bite fills, and the share of max health one bite heals |
| `walkspeed` | Walking speed |
| `follow` | `{ min, target, max }` distance it keeps from its owner |
| `next`, `grow_time` | Optional. The stage it grows into, and after how many seconds. Leave both out on the last stage |
| `deps` | Prefabs it needs loaded: the egg, `next`, `reborn_fx`, and any game prefab whose art it uses |

### What the stategraph needs

The game's `SGsmallbird` and `SGtallbird` have all of this. A stategraph of your own
needs:

- the `egg.hatch_state` state (on the first stage) and each stage's `idle_state`;
- a `grow_state` that tags itself `"busy"` and calls `inst.userfunctions.SpawnTeen(inst)`
  or `inst.userfunctions.SpawnAdult(inst)` when it ends (both grow the pet). If it's
  interrupted the kit tries again once the pet isn't busy, so it always grows. Leave it
  out (or set `grow_state = false`) and the pet grows without an animation;
- a `"busy"` tag on any state that mustn't be cut short by growing up (being hit,
  frozen, dying).

It may also call `inst.userfunctions.FollowLeader(inst)` and
`inst.userfunctions.GetPeepChance(inst)`, which the kit provides.

## What every pet does

- **Hatching.** The egg can't be eaten, cooked or spoiled. It belongs to the first
  player with `owner_tag` who picks it up (or loads in holding it) and doesn't already
  own a pet or egg of this kind; an egg nobody owns goes to the first one without a pet
  who stays near it. It only hatches for its owner, and never while they already have a
  pet of this kind. It only counts down on land or a boat's deck, not in an inventory
  or container.
- **One each.** A player who spawns fresh as the character (picking it again after
  dying, or rerolling back to it) while their account already owns a pet or egg of this
  kind in this world doesn't keep the new starting egg. Old saves get the egg once.
- **Following.** It follows its owner, and finds them again when the world loads or
  they join.
- **Leaving.** The egg is "irreplaceable", so the owner drops it, never loses it, when
  they log out or travel to the caves or back. A grown pet doesn't travel either: it
  stays where it was, waits (without getting hungry or growing), and follows again when
  its owner comes back to that world.
- **Boats.** It can't hop onto a boat (the game's Smallbird and Tallbird stategraphs
  have no hop states). While its owner is more than `leash_dist` away it waits, as above.
- **Food.** It only gets hungry while its owner is with it and alive: not while they
  are logged out, in another world, a ghost, or out of `leash_dist`. It eats only
  `foods` and `food_tags` (and only ones its `food_types` let it eat), from its owner's
  hand or off the ground when hungry. If it's full, only its owner says so.
- **Guarding.** It fights anything going after its owner or the owner's pets, and joins
  any fight its owner starts. It never fights its owner, their followers, or other
  players unless PvP is on.
- **Growing.** It grows into `next`, keeping its owner, hunger and share of health.
  Growing pauses whenever hunger does.
- **Dying.** It drops nothing and turns straight back into its egg, owner kept.

## Known limits

- If its owner changes character at the Celestial Portal, the pet and egg are left
  without anyone to follow until a player of the old character with the same account
  comes back.
- The pet has no minimap icon.
- It can't follow its owner onto a boat; it waits on shore instead.
- "One each" only sees this world: a pet or egg left on the other shard (caves or
  surface) isn't counted.
