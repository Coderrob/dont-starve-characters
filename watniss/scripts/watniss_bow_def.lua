-- Watniss's bow, arrows and quiver: their definition, used by their prefabs
-- (scripts/prefabs/watniss_bow.lua) and by the bow block in modmain.lua, so the two always
-- agree. Made by `dst add item watniss bow`.
--
-- Wear the quiver (body slot, like a small backpack that only holds arrows), hold the bow,
-- and attack: Watniss shoots like with a blow dart, and each shot takes one arrow from the
-- quiver. With no arrows in a worn quiver the bow can't shoot; it's only good for a weak bash.
-- An arrow does `damage` at the bow's longest range, and up to `close_bonus` more the closer
-- the target was when it was shot.
-- Change the numbers with `dst add item watniss bow --set range=14 --set close_bonus=0.5`.

local BOW = {
  -- Only characters with this tag can craft them (Watniss's prefab adds it).
  owner_tag = "watniss",

  damage = 34,
  close_bonus = 0.25,
  range = 12,
  uses = 100,
  -- Damage of a bash with the bow when there's nothing to shoot (a bare fist does 10).
  bash_damage = TUNING.UNARMED_DAMAGE,
  shot_speed = 40,
  -- Pushed on the wearer when the quiver's arrows change, so the bow can check them.
  ammo_event = "watniss_quiver_changed",

  bow = {
    name = "watniss_bow",
    -- What crafting it takes: { item, how many }.
    recipe = { { "rope", 1 }, { "twigs", 3 } },
  },
  arrow = {
    name = "watniss_arrow",
    feathers = { "feather_crow", "feather_robin", "feather_robin_winter", "feather_canary" },
    makes = 4,
  },
  quiver = {
    name = "watniss_quiver",
    recipe = { { "pigskin", 1 }, { "rope", 1 } },
  },
  -- The arrow in flight (never in anyone's inventory).
  shot = { name = "watniss_arrow_shot" },

  -----------------------------------------------------------------------------------------
  -- ART: the one place their art is named. For now they borrow the game's: the
  -- houndstooth blowpipe for the bow, the Blow Dart for an arrow (and the dart in flight), and the
  -- Backpack for the quiver. To use your own art later:
  --   1. Put your anims in watniss/anim/ (a ground animation for each, a held symbol for the
  --      bow and a worn "swap_body" symbol for the quiver) and the inventory pictures in
  --      watniss/images/inventoryimages/ (.tex and .xml, one per item).
  --   2. Change the names below to yours, list your files in each `assets`, and set `atlas`
  --      to your .xml (nil means "the picture is in the game's own inventory atlases").
  -- The bow's held symbol replaces "swap_object"; the attack uses the blow dart animation.
  art = {
    bow = {
      assets = {
        { "ANIM", "anim/blow_dart.zip" },
        { "ANIM", "anim/swap_houndstooth_blowpipe.zip" },
      },
      bank = "blow_dart", -- on the ground
      build = "blow_dart",
      anim = "idle_houndstooth",
      swap_build = "swap_houndstooth_blowpipe", -- in the hand
      swap_symbol = "swap_blowdart_pipe",
      image = "houndstooth_blowpipe", -- inventory and crafting picture (.tex name, no .tex)
      atlas = nil,
    },
    arrow = {
      assets = { { "ANIM", "anim/blow_dart.zip" } },
      bank = "blow_dart",
      build = "blow_dart",
      anim = "idle_pipe",
      image = "blowdart_pipe",
      atlas = nil,
    },
    shot = {
      assets = { { "ANIM", "anim/blow_dart.zip" } },
      bank = "blow_dart",
      build = "blow_dart",
      anim = "dart_pipe",
    },
    quiver = {
      assets = {
        { "ANIM", "anim/backpack.zip" },
        { "ANIM", "anim/swap_backpack.zip" },
        { "ANIM", "anim/ui_icepack_2x3.zip" },
      },
      bank = "backpack1",
      build = "swap_backpack",
      anim = "anim",
      swap_build = "swap_backpack", -- worn on the body
      swap_symbol = "swap_body",
      image = "backpack",
      atlas = nil,
      -- Its window: six slots, like the Chef Pouch's.
      ui_bank = "ui_icepack_2x3",
      ui_build = "ui_icepack_2x3",
    },
  },
}

-- Use the character's own inventory, ground and equipped art when supplied.
if "watniss_item_art" ~= "" then
  BOW.art = require("watniss_item_art")
end

-- The quiver's window and what it holds (only arrows). modmain.lua gives this to the game's
-- container list, so the server and every client use the same one.
local function QuiverSlots()
  local slots = {}
  for y = 0, 2 do
    slots[#slots + 1] = Vector3(-162, -75 * y + 75, 0)
    slots[#slots + 1] = Vector3(-162 + 75, -75 * y + 75, 0)
  end
  return slots
end

BOW.quiver.container = {
  widget = {
    slotpos = QuiverSlots(),
    animbank = BOW.art.quiver.ui_bank,
    animbuild = BOW.art.quiver.ui_build,
    pos = Vector3(-5, -70, 0),
  },
  issidewidget = true,
  type = "pack",
  openlimit = 1,
  itemtestfn = function(container, item, slot)
    return item.prefab == BOW.arrow.name
  end,
}

return BOW
