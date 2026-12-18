-- {{name}}'s stale baguette: its definition, used by its prefab
-- (scripts/prefabs/{{id}}_baguette.lua) and by the baguette block in modmain.lua, so the two
-- always agree. Made by `dst add item {{id}} baguette`.
--
-- A spear-like weapon: equip it and hit things. It's bread, but so stale it hits harder than
-- a spear. {{name}} starts with one, and only {{name}} can craft more.
-- Change its numbers with `dst add item {{id}} baguette --set damage=60 --set uses=100`.

local BAGUETTE = {
  name = "{{id}}_baguette",
  -- Only characters with this tag can craft it ({{name}}'s prefab adds it).
  owner_tag = "{{id}}",

  damage = {{damage}},
  uses = {{uses}},

  -- What crafting it takes: { item, how many }.
  recipe = { { "seeds", 3 }, { "ash", 1 } },

  -----------------------------------------------------------------------------------------
  -- ART: the one place the baguette's art is named. For now it borrows the game's Spear.
  -- To use your own art later:
  --   1. Put your anims in {{id}}/anim/ (say {{id}}_baguette.zip with the ground "idle"
  --      animation, and swap_{{id}}_baguette.zip with the held "swap_{{id}}_baguette" symbol)
  --      and your inventory picture in {{id}}/images/inventoryimages/{{id}}_baguette.tex/.xml.
  --   2. Change the names below to yours, list your files in `assets`, and set `atlas` to
  --      your .xml (nil means "the picture is in the game's own inventory atlases"). The
  --      lobby's starting-item picture uses `image` and `atlas` too.
  art = {
    assets = {
      { "ANIM", "anim/spear.zip" },
      { "ANIM", "anim/swap_spear.zip" },
      -- With your own picture, add: { "ATLAS", "images/inventoryimages/{{id}}_baguette.xml" },
      -- and { "IMAGE", "images/inventoryimages/{{id}}_baguette.tex" },
    },
    bank = "spear", -- on the ground
    build = "swap_spear",
    anim = "idle",
    swap_build = "swap_spear", -- in the hand
    swap_symbol = "swap_spear",
    image = "spear", -- inventory, crafting and lobby picture (its .tex name, without .tex)
    atlas = nil,
  },
}

-- Use the character's own inventory, ground and equipped art when supplied.
if "{{item_art_module}}" ~= "" then
  BAGUETTE.art = require("{{item_art_module}}").baguette
end

return BAGUETTE
