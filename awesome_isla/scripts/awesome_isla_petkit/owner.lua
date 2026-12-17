-- Copied from common/lua/petkit/owner.lua by `dst build` and `dst add`. Edit that file, not this copy.
-- Who a pet belongs to. A pet (or its egg) remembers its owner's userid, so it can find
-- them again after a reload or a rejoin.
--
-- `def` is the pet's definition (see README.md in this folder). Only
-- def.owner_tag and def.pet_tag are used here.

local Owner = {}

function Owner.Of(inst)
  return inst._owner_userid
end

function Owner.Set(inst, userid)
  inst._owner_userid = userid
end

-- PLAYER's userid, or nil while they don't have one yet (a player loading in gets theirs
-- on "setowner").
function Owner.UserId(player)
  local userid = player.userid
  return userid ~= "" and userid or nil
end

local function PlayerWithId(userid)
  for _, player in ipairs(AllPlayers) do
    if player.userid == userid then
      return player
    end
  end
end

local function IsPresent(ent)
  return ent ~= nil and ent:IsValid()
end

-- Whether PLAYER is the kind of character this pet belongs to (has def.owner_tag).
function Owner.IsOwnerType(def, player)
  return IsPresent(player) and player:HasTag(def.owner_tag) and player.components.leader ~= nil
end

local function IfOwnerType(def, player)
  return Owner.IsOwnerType(def, player) and player or nil
end

-- The player with USERID, if they are online and still the right character.
function Owner.Find(def, userid)
  if userid == nil then
    return nil
  end
  return IfOwnerType(def, PlayerWithId(userid))
end

function Owner.HasPet(def, player)
  return player.components.leader:CountFollowers(def.pet_tag) > 0
end

function Owner.CanAdopt(def, player)
  return Owner.IsOwnerType(def, player) and not Owner.HasPet(def, player)
end

local function IfCanAdopt(def, player)
  return Owner.CanAdopt(def, player) and player or nil
end

-- The player with USERID, if they are online, the right character, and have no pet yet.
function Owner.FindAdopter(def, userid)
  return IfCanAdopt(def, Owner.Find(def, userid))
end

-- A living player near INST who could adopt an unclaimed egg (right character, no pet yet).
function Owner.Adopter(def, inst, dist)
  local x, y, z = inst.Transform:GetWorldPosition()
  for _, player in ipairs(FindPlayersInRange(x, y, z, dist, true)) do
    if Owner.CanAdopt(def, player) then
      return player
    end
  end
end

return Owner
