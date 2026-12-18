-- {{name}}'s trap basket: its definition, used by its prefab
-- (scripts/prefabs/{{id}}_trap_basket.lua) and by the trap basket block in modmain.lua, so the
-- two always agree. Made by `dst add item {{id}} trap_basket`.
--
-- The game's Trap, but thrown. Hold it and attack a creature within range, and {{name}}
-- throws it like a boomerang. If it hits a creature the game's Trap can catch (Rabbits, say),
-- it springs on it there and then: harvest it as usual. If it misses,
-- or hits something no Trap could hold, it lands as a set Trap and works like one from then
-- on. It wears out like a Trap (one use per catch), not from being thrown; pick it up to
-- throw it again. Change its range with `dst add item {{id}} trap_basket --set range=10`.

local BASKET = {
  name = "{{id}}_trap_basket",
  -- Only characters with this tag can craft it ({{name}}'s prefab adds it).
  owner_tag = "{{id}}",

  range = {{range}},
  uses = TUNING.TRAP_USES,
  throw_speed = 15,
  -- What the game's Trap catches: creatures with this tag, unless they have one of the others.
  catches = "canbetrapped",
  never_catches = { "INLIMBO", "untrappable" },

  -- What crafting it takes: { item, how many }.
  recipe = { { "cutgrass", 6 }, { "twigs", 2 }, { "rope", 1 } },

  -----------------------------------------------------------------------------------------
  -- ART: the one place the basket's art is named. For now it is the game's Trap. The Trap
  -- has no art for being held, so in the hand it shows the Boomerang for now (swap_build
  -- and swap_symbol below): replace those first. To use your own art later:
  --   1. Put your anims in {{id}}/anim/. The ground anim needs the Trap's animations
  --      ("idle", "side", "trap_pre", "trap_loop": the Trap's stategraph plays them); the
  --      held one a "swap_{{id}}_trap_basket" symbol. Put the inventory picture in
  --      {{id}}/images/inventoryimages/{{id}}_trap_basket.tex/.xml.
  --   2. Change the names below to yours, list your files in `assets`, and set `atlas` to
  --      your .xml (nil means "the picture is in the game's own inventory atlases").
  art = {
    assets = {
      { "ANIM", "anim/trap.zip" },
      { "ANIM", "anim/swap_boomerang.zip" },
      -- With your own picture, add: { "ATLAS", "images/inventoryimages/{{id}}_trap_basket.xml" },
      -- and { "IMAGE", "images/inventoryimages/{{id}}_trap_basket.tex" },
    },
    bank = "trap", -- on the ground
    build = "trap",
    anim = "idle",
    flying_anim = "side", -- while thrown
    swap_build = "swap_boomerang", -- in the hand (a stand-in: the Trap has no held art)
    swap_symbol = "swap_boomerang",
    image = "trap", -- inventory and crafting picture (its .tex name, without .tex)
    atlas = nil,
    minimap = "rabbittrap.png",
  },
}

-- Use the character's own inventory, ground and equipped art when supplied.
if "{{item_art_module}}" ~= "" then
  BASKET.art = require("{{item_art_module}}").trap_basket
end

return BASKET
