-- Copied from common/lua/petkit/starter.lua by `dst build` and `dst add`. Edit that file, not this copy.
-- Gets the pet's egg to its owner. A new character gets it with their starting items.
-- A character from a world saved before they had a pet gets it once, the next time
-- they load in: from then on their save remembers it, so they never get a second one
-- (the pet turns back into its egg when it dies, so it's never lost).
--
-- Either way the egg belongs to them as soon as it's in their inventory (see egg.lua).
-- A player only ever has one: if their userid already owns a pet or egg of this kind in
-- this world (say they picked the character again after dying, or rerolled back to it),
-- the new egg is taken away again.
--
-- In modmain.lua:  AddPrefabPostInit("brave_bea", Starter.OwnerPostInit(def))
-- where def is the pet's definition (only owner_tag, pet_tag and egg.name are used). The
-- save remembers the egg under "<pet_tag>_egg_given".

local Owner = require "awesome_isla_petkit/owner"

local Starter = {}

local function EggsHeldBy(player, name)
  local eggs = {}
  player.components.inventory:ForEachItem(function(item)
    if item.prefab == name then
      eggs[#eggs + 1] = item
    end
  end)
  return eggs
end

local function RemoveIfExtra(def, userid, egg)
  if Owner.HasClaim(def, userid, egg) then
    egg:Remove()
  end
end

local function RemoveExtraEggs(player, def, userid)
  for _, egg in ipairs(EggsHeldBy(player, def.egg.name)) do
    RemoveIfExtra(def, userid, egg)
  end
end

-- A player loading in gets their userid on "setowner": check their eggs then.
local function TakeBackWhenNamed(player, def)
  local function OnNamed()
    player:RemoveEventCallback("setowner", OnNamed)
    RemoveExtraEggs(player, def, Owner.UserId(player))
  end
  player:ListenForEvent("setowner", OnNamed)
end

-- Takes back the eggs PLAYER holds if their userid already has another pet or egg.
local function TakeBackExtraEggs(player, def)
  local userid = Owner.UserId(player)
  if userid == nil then
    TakeBackWhenNamed(player, def)
    return
  end
  RemoveExtraEggs(player, def, userid)
end

local function GiveEgg(inst, def)
  inst.components.inventory:GiveItem(SpawnPrefab(def.egg.name))
  TakeBackExtraEggs(inst, def)
end

-- After a fresh spawn hands out the starting items (the egg among them).
local function CheckNewSpawnEgg(inst, def)
  local spawn = inst.OnNewSpawn
  inst.OnNewSpawn = function(player, ...)
    local result = spawn(player, ...)
    TakeBackExtraEggs(player, def)
    return result
  end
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

local function GiveEggToOldSaves(inst, flag, def)
  local load = inst.OnLoad
  inst.OnLoad = function(player, data)
    local result = load(player, data)
    if NeedsEgg(data, flag) then
      player:DoTaskInTime(0, GiveEgg, def)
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
  GiveEggToOldSaves(inst, flag, def)
  CheckNewSpawnEgg(inst, def)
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
