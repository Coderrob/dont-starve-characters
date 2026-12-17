-- Copied from common/lua/petkit/starter.lua by `dst build` and `dst add`. Edit that file, not this copy.
-- Gets the pet's egg to its owner. A new character gets it with their starting items.
-- A character from a world saved before they had a pet gets it once, the next time
-- they load in: from then on their save remembers it, so they never get a second one
-- (the pet turns back into its egg when it dies, so it's never lost).
--
-- Either way the egg belongs to them as soon as it's in their inventory (see egg.lua).
--
-- In modmain.lua:  AddPrefabPostInit("brave_bea", Starter.OwnerPostInit(def))
-- where def is the pet's definition (only owner_tag, pet_tag and egg.name are used). The
-- save remembers the egg under "<pet_tag>_egg_given".

local Starter = {}

local function GiveEgg(inst, egg)
  inst.components.inventory:GiveItem(SpawnPrefab(egg))
end

local function RememberEgg(inst, flag)
  local save = inst.OnSave
  inst.OnSave = function(player, data)
    data[flag] = true
    return save(player, data)
  end
end

local function NeedsEgg(data, flag)
  return data == nil or not data[flag]
end

local function GiveEggToOldSaves(inst, flag, egg)
  local load = inst.OnLoad
  inst.OnLoad = function(player, data)
    local result = load(player, data)
    if NeedsEgg(data, flag) then
      player:DoTaskInTime(0, GiveEgg, egg)
    end
    return result
  end
end

-- The owner's tag is what the pet looks for. Characters made by tools/dst.py already
-- have it; this covers any that don't.
local function TagOwner(inst, tag)
  if not inst:HasTag(tag) then
    inst:AddTag(tag)
  end
end

local function SetUpOwner(inst, def)
  local flag = def.pet_tag .. "_egg_given"
  TagOwner(inst, def.owner_tag)
  RememberEgg(inst, flag)
  GiveEggToOldSaves(inst, flag, def.egg.name)
end

-- A prefab post-init for the owner's character.
function Starter.OwnerPostInit(def)
  return function(inst)
    if TheWorld.ismastersim then
      SetUpOwner(inst, def)
    end
  end
end

return Starter
