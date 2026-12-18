-- Wheeta's rock disguise: its definition, used by its prefab
-- (scripts/prefabs/wheeta_rock_disguise.lua) and by the rock disguise block in modmain.lua,
-- so the two always agree. Made by `dst add item wheeta rock_disguise`.
--
-- Worn on the head. Using it hides Wheeta like the game's Bush Hat does: creatures that were
-- after Wheeta forget about them and move on, and new ones don't notice them. Moving (or
-- anything else that changes what Wheeta is doing) ends the disguise. Hiding behind rocks
-- needs rocks: with fewer than `rocks` Rocks in the inventory Wheeta only says so. The rocks
-- are never used up.
-- Change how many with `dst add item wheeta rock_disguise --set rocks=5` (0: none needed).

local DISGUISE = {
  name = "wheeta_rock_disguise",
  -- Only characters with this tag can craft it (Wheeta's prefab adds it).
  owner_tag = "wheeta",

  rocks = 3,
  rock_prefab = "rocks",
  -- The speech key said when there aren't enough rocks (modmain.lua gives it a default line).
  need_rocks_line = "ANNOUNCE_NEED_ROCKS",

  -- Creatures this close that are after Wheeta forget them, checked this often while hidden.
  forget_dist = 20,
  forget_period = 0.5,

  -- What crafting it takes: { item, how many }.
  recipe = { { "rocks", 4 }, { "rope", 1 } },

  -----------------------------------------------------------------------------------------
  -- ART: the one place the disguise's art is named. For now it borrows the game's Bush Hat,
  -- whose "swap_hat" symbol is also what the player's "hide" animation shows. To use your own
  -- art later (a rock with strange eyes and part of a face):
  --   1. Put your anim in wheeta/anim/ (say hat_wheeta_rock.zip, with the ground "anim"
  --      animation and the worn "swap_hat" symbol, drawn like the Bush Hat's) and your
  --      inventory picture in wheeta/images/inventoryimages/wheeta_rock_disguise.tex/.xml.
  --   2. Change the names below to yours, list your files in `assets`, and set `atlas` to
  --      your .xml (nil means "the picture is in the game's own inventory atlases").
  art = {
    assets = {
      { "ANIM", "anim/hat_bush.zip" },
      -- With your own picture, add: { "ATLAS", "images/inventoryimages/wheeta_rock_disguise.xml" },
      -- and { "IMAGE", "images/inventoryimages/wheeta_rock_disguise.tex" },
    },
    bank = "bushhat", -- on the ground
    build = "hat_bush",
    anim = "anim",
    swap_build = "hat_bush", -- worn, and when hiding
    swap_symbol = "swap_hat",
    image = "bushhat", -- inventory and crafting picture (its .tex name, without .tex)
    atlas = nil,
  },
}

-- Use the character's own inventory, ground and equipped art when supplied.
if "wheeta_item_art" ~= "" then
  DISGUISE.art = require("wheeta_item_art").rock_disguise
end

return DISGUISE
