-- Copied from common/lua/petkit/guard.lua by `dst build` and `dst add`. Edit that file, not this copy.
-- Who a pet fights: anything going after its owner or one of the owner's pets. It never
-- fights its owner, the owner's followers, or other players (unless PvP is on), and never
-- chases anything far from its owner.
--
-- Uses def.owner_tag, def.pet_tag, def.guard.defend_dist and def.guard.give_up_dist.

local Guard = {}

local RETARGET_MUST_TAGS = { "_combat" }

-- Never other pets like itself. Built once per definition (keyed weakly, so the kit
-- never writes to the definition).
local cant_tags = setmetatable({}, { __mode = "k" })

local function CantTags(def)
  local tags = cant_tags[def]
  if tags == nil then
    tags = { "INLIMBO", "playerghost", "wall", def.pet_tag }
    cant_tags[def] = tags
  end
  return tags
end

local function Leader(inst)
  return inst.components.follower:GetLeader()
end

local function IsPeacefulPlayer(guy)
  return guy:HasTag("player") and not TheNet:GetPVPEnabled()
end

local function IsOnOwnersSide(guy, leader)
  return guy == leader or (leader ~= nil and leader.components.leader:IsFollower(guy))
end

function Guard.IsFriend(def, guy, leader)
  return guy:HasTag(def.owner_tag) or IsPeacefulPlayer(guy) or IsOnOwnersSide(guy, leader)
end

local function IsAfterOwner(def, guy, leader)
  local target = guy.components.combat.target
  return target ~= nil and (target == leader or target:HasTag(def.pet_tag))
end

local function IsBully(def, inst, guy, leader)
  return IsAfterOwner(def, guy, leader)
    and not Guard.IsFriend(def, guy, leader)
    and inst.components.combat:CanTarget(guy)
end

local function FindBully(def, inst, leader)
  return FindEntity(leader, def.guard.defend_dist, function(guy)
    return IsBully(def, inst, guy, leader)
  end, RETARGET_MUST_TAGS, CantTags(def))
end

-- The combat retarget: the nearest bully around the owner, if the pet has one.
function Guard.Retarget(def, inst)
  local leader = Leader(inst)
  if leader == nil then
    return nil
  end
  return FindBully(def, inst, leader)
end

-- Where the pet stands guard, and how far from there it will fight.
local function GuardPost(def, inst)
  local leader = Leader(inst)
  if leader ~= nil then
    return leader, def.guard.give_up_dist
  end
  return inst, def.guard.defend_dist
end

local function IsNearPost(def, inst, target)
  local post, dist = GuardPost(def, inst)
  return target:IsNear(post, dist)
end

function Guard.KeepTarget(def, inst, target)
  return not Guard.IsFriend(def, target, Leader(inst))
    and inst.components.combat:CanTarget(target)
    and IsNearPost(def, inst, target)
end

function Guard.ShouldFightBack(def, inst, attacker)
  return attacker ~= nil and not Guard.IsFriend(def, attacker, Leader(inst))
end

return Guard
