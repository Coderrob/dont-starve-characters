-- {{name}}'s trident: its definition, used by its prefab (scripts/prefabs/{{id}}_trident.lua)
-- and by the trident block in modmain.lua, so the two always agree.
-- Made by `dst add item {{id}} trident`.
--
-- A spear-like weapon: equip it and hit things. Only {{name}} can craft it.
-- Change its numbers with `dst add item {{id}} trident --set damage=45 --set uses=250`.

local TRIDENT = {
  name = "{{id}}_trident",
  -- Only characters with this tag can craft it ({{name}}'s prefab adds it).
  owner_tag = "{{id}}",

  damage = {{damage}},
  uses = {{uses}},

  -- What crafting it takes: { item, how many }.
  recipe = { { "log", 1 }, { "flint", 3 }, { "rope", 1 } },

  -----------------------------------------------------------------------------------------
  -- ART: the one place the trident's art is named. For now it borrows the game's own
  -- Strident Trident. To use your own art later:
  --   1. Put your anims in {{id}}/anim/ (say {{id}}_trident.zip with the ground "idle"
  --      animation, and swap_{{id}}_trident.zip with the held "swap_{{id}}_trident" symbol)
  --      and your inventory picture in {{id}}/images/inventoryimages/{{id}}_trident.tex/.xml.
  --   2. Change the names below to yours, list your files in `assets`, and set `atlas` to
  --      your .xml (nil means "the picture is in the game's own inventory atlases").
  art = {
    assets = {
      { "ANIM", "anim/trident.zip" },
      { "ANIM", "anim/swap_trident.zip" },
      -- With your own picture, add: { "ATLAS", "images/inventoryimages/{{id}}_trident.xml" },
      -- and { "IMAGE", "images/inventoryimages/{{id}}_trident.tex" },
    },
    bank = "trident", -- on the ground
    build = "trident",
    anim = "idle",
    swap_build = "swap_trident", -- in the hand
    swap_symbol = "swap_trident",
    image = "trident", -- inventory and crafting picture (its .tex name, without .tex)
    atlas = nil,
  },
}

-- Use the character's own inventory, ground and equipped art when supplied.
if "{{item_art_module}}" ~= "" then
  TRIDENT.art = require("{{item_art_module}}").trident
end

return TRIDENT
