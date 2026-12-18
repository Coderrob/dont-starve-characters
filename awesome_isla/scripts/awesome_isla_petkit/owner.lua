-- Copied from common/lua/petkit/owner.lua by `dst build` and `dst add`. Edit that file, not this copy.
-- Who a pet belongs to. A pet (or its egg) remembers its owner's userid, so it can find
-- them again after a reload or a rejoin.
--
-- `def` is the pet's definition (see README.md in this folder). Only
-- def.owner_tag and def.pet_tag are used here.

local Lines = require "awesome_isla_lines/lines"

local Owner = {}

-- Whether PLAYER is here and alive (not a ghost or a corpse).
Owner.IsAlive = Lines.IsAlive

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

-- Whether PLAYER may take EGG: they're the right character, with no pet following them
-- and no other pet or egg of this kind anywhere in the world (a player has only one).
function Owner.CanAdopt(def, player, egg)
  return Owner.IsOwnerType(def, player)
    and not Owner.HasPet(def, player)
    and Owner.HasNoOtherClaim(def, player, egg)
end

local function IfCanAdopt(def, player, egg)
  return Owner.CanAdopt(def, player, egg) and player or nil
end

-- The player with USERID, if they are online, the right character, and EGG is theirs to take.
function Owner.FindAdopter(def, userid, egg)
  return IfCanAdopt(def, Owner.Find(def, userid), egg)
end

-- A living player near EGG (an unclaimed one) who could adopt it.
function Owner.Adopter(def, egg, dist)
  local x, y, z = egg.Transform:GetWorldPosition()
  for _, player in ipairs(FindPlayersInRange(x, y, z, dist, true)) do
    if Owner.CanAdopt(def, player, egg) then
      return player
    end
  end
end

-------------------------------------------------------------------------------------------
-- Claims: every pet and egg of each kind in this world, to tell whether a player already
-- has one. Keyed by def.pet_tag; the server tracks them as they're made.

local claims = {}

local function Claims(def)
  local set = claims[def.pet_tag]
  if set == nil then
    set = {}
    claims[def.pet_tag] = set
  end
  return set
end

-- Count INST (a pet or an egg made from DEF) until it's removed.
function Owner.Track(def, inst)
  local set = Claims(def)
  set[inst] = true
  inst:ListenForEvent("onremove", function()
    set[inst] = nil
  end)
end

local function IsClaimOf(ent, userid, except)
  return userid ~= nil and ent ~= except and Owner.Of(ent) == userid
end

-- Whether USERID (nil: nobody) owns a pet or egg of this kind in this world, other than EXCEPT.
function Owner.HasClaim(def, userid, except)
  for ent in pairs(Claims(def)) do
    if IsClaimOf(ent, userid, except) then
      return true
    end
  end
  return false
end

-- Whether PLAYER has a userid (a player still loading in has none yet) and owns no pet or
-- egg of this kind other than EXCEPT.
function Owner.HasNoOtherClaim(def, player, except)
  local userid = Owner.UserId(player)
  return userid ~= nil and not Owner.HasClaim(def, userid, except)
end

return Owner
