-- Wheeta's stale baguette: its definition, used by its prefab
-- (scripts/prefabs/wheeta_baguette.lua) and by the baguette block in modmain.lua, so the two
-- always agree. Made by `dst add item wheeta baguette`.
--
-- A spear-like weapon: equip it and hit things. It's bread, but so stale it hits harder than
-- a spear. Wheeta starts with one, and only Wheeta can craft more.
-- Change its numbers with `dst add item wheeta baguette --set damage=60 --set uses=100`.

local BAGUETTE = {
  name = "wheeta_baguette",
  -- Only characters with this tag can craft it (Wheeta's prefab adds it).
  owner_tag = "wheeta",

  damage = 51,
  uses = 150,

  -- What crafting it takes: { item, how many }.
  recipe = { { "seeds", 3 }, { "ash", 1 } },

  -----------------------------------------------------------------------------------------
  -- ART: the one place the baguette's art is named. For now it borrows the game's Spear.
  -- To use your own art later:
  --   1. Put your anims in wheeta/anim/ (say wheeta_baguette.zip with the ground "idle"
  --      animation, and swap_wheeta_baguette.zip with the held "swap_wheeta_baguette" symbol)
  --      and your inventory picture in wheeta/images/inventoryimages/wheeta_baguette.tex/.xml.
  --   2. Change the names below to yours, list your files in `assets`, and set `atlas` to
  --      your .xml (nil means "the picture is in the game's own inventory atlases"). The
  --      lobby's starting-item picture uses `image` and `atlas` too.
  art = {
    assets = {
      { "ANIM", "anim/spear.zip" },
      { "ANIM", "anim/swap_spear.zip" },
      -- With your own picture, add: { "ATLAS", "images/inventoryimages/wheeta_baguette.xml" },
      -- and { "IMAGE", "images/inventoryimages/wheeta_baguette.tex" },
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
if "wheeta_item_art" ~= "" then
  BAGUETTE.art = require("wheeta_item_art").baguette
end

return BAGUETTE
