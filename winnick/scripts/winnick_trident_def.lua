-- Winnick's trident: its definition, used by its prefab (scripts/prefabs/winnick_trident.lua)
-- and by the trident block in modmain.lua, so the two always agree.
-- Made by `dst add item winnick trident`.
--
-- A spear-like weapon: equip it and hit things. Only Winnick can craft it.
-- Change its numbers with `dst add item winnick trident --set damage=45 --set uses=250`.

local TRIDENT = {
  name = "winnick_trident",
  -- Only characters with this tag can craft it (Winnick's prefab adds it).
  owner_tag = "winnick",

  damage = 42.5,
  uses = 200,

  -- What crafting it takes: { item, how many }.
  recipe = { { "log", 1 }, { "flint", 3 }, { "rope", 1 } },

  -----------------------------------------------------------------------------------------
  -- ART: the one place the trident's art is named. For now it borrows the game's own
  -- Strident Trident. To use your own art later:
  --   1. Put your anims in winnick/anim/ (say winnick_trident.zip with the ground "idle"
  --      animation, and swap_winnick_trident.zip with the held "swap_winnick_trident" symbol)
  --      and your inventory picture in winnick/images/inventoryimages/winnick_trident.tex/.xml.
  --   2. Change the names below to yours, list your files in `assets`, and set `atlas` to
  --      your .xml (nil means "the picture is in the game's own inventory atlases").
  art = {
    assets = {
      { "ANIM", "anim/trident.zip" },
      { "ANIM", "anim/swap_trident.zip" },
      -- With your own picture, add: { "ATLAS", "images/inventoryimages/winnick_trident.xml" },
      -- and { "IMAGE", "images/inventoryimages/winnick_trident.tex" },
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
if "winnick_item_art" ~= "" then
  TRIDENT.art = require("winnick_item_art").trident
end

return TRIDENT
