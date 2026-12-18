-- Copied from common/lua/petkit/brain.lua by `dst build` and `dst add`. Edit that file, not this copy.
-- Brain for every stage of a pet made by pet.lua.
-- In order: panic if on fire, look at its owner when they offer food, eat when starving,
-- fight whatever picks on its owner (without straying far), eat when hungry, and
-- otherwise stay close to its owner, like a chick with its mom.
-- How close it stays comes from its stage's `follow` (min, target, max), and how long and
-- how far it chases from def.chase.

require "behaviours/chaseandattack"
require "behaviours/wander"
require "behaviours/faceentity"
require "behaviours/follow"
require "behaviours/doaction"
local BrainCommon = require("brains/braincommon")

-- def.chase fields it leaves out.
local DEFAULT_CHASE = { max_time = 8, give_up_dist = 15 }
local SEE_FOOD_DIST = 10
local HUNGRY_PERCENT = .75
local WANDER_TIMES = { minwalktime = .5, randwalktime = .5, minwaittime = 6, randwaittime = 3 }

local EATFOOD_CANT_TAGS = { "INLIMBO", "outofreach", "FX", "NOCLICK" }

local function GetLeader(inst)
  return inst.components.follower:GetLeader()
end

local function IsHungry(inst)
  return inst.components.hunger:GetPercent() < HUNGRY_PERCENT
end

local function IsStarving(inst)
  return inst.components.hunger:IsStarving()
end

local function IsLoose(item)
  local inventoryitem = item.components.inventoryitem
  return inventoryitem ~= nil and not inventoryitem:IsHeld() and item:IsOnValidGround()
end

-- Edible things carry an "edible_<food type>" tag, so the search only looks at those.
local function FoodTags(def)
  local tags = {}
  for i, food_type in ipairs(def.food_types) do
    tags[i] = "edible_" .. food_type
  end
  return tags
end

-- Food lying on the ground nearby (the eater only accepts the pet's own foods).
local function FindFood(inst, food_tags)
  return FindEntity(inst, SEE_FOOD_DIST, function(item)
    return IsLoose(item) and inst.components.eater:CanEat(item)
  end, nil, EATFOOD_CANT_TAGS, food_tags)
end

local function EatFoodAction(inst, food_tags)
  local food = FindFood(inst, food_tags)
  return food ~= nil and BufferedAction(inst, food, ACTIONS.EAT) or nil
end

local function ChaseField(def, key)
  local chase = def.chase or DEFAULT_CHASE
  return chase[key] or DEFAULT_CHASE[key]
end

local function IsOfferingFood(inst, leader)
  return leader ~= nil and inst.components.trader:IsTryingToTradeWithMe(leader)
end

local function GetTraderFn(inst)
  local leader = GetLeader(inst)
  return IsOfferingFood(inst, leader) and leader or nil
end

local function KeepTraderFn(inst, target)
  return inst.components.trader:IsTryingToTradeWithMe(target)
end

local function GetFollowDist(inst, i)
  return inst._stage.follow[i]
end

local function GetLeaderPos(inst)
  local leader = GetLeader(inst)
  return leader ~= nil and leader:GetPosition() or nil
end

local PetBrain = Class(Brain, function(self, inst)
  Brain._ctor(self, inst)
end)

function PetBrain:OnStart()
  local inst = self.inst
  local def = inst._petdef
  local food_tags = FoodTags(def)
  local function EatFood()
    return EatFoodAction(inst, food_tags)
  end
  local follow = Follow(inst, function() return GetLeader(inst) end,
    function() return GetFollowDist(inst, 1) end,
    function() return GetFollowDist(inst, 2) end,
    function() return GetFollowDist(inst, 3) end)

  local root = PriorityNode({
    BrainCommon.PanicTrigger(inst),
    BrainCommon.ElectricFencePanicTrigger(inst),
    FaceEntity(inst, GetTraderFn, KeepTraderFn),

    IfNode(function() return IsStarving(inst) end, "Starving",
      DoAction(inst, EatFood, "EatFood", true)),

    WhileNode(function() return inst.components.combat.target ~= nil end, "ProtectOwner",
      ChaseAndAttack(inst, ChaseField(def, "max_time"), ChaseField(def, "give_up_dist"))),

    IfNode(function() return IsHungry(inst) end, "Hungry",
      DoAction(inst, EatFood, "EatFood", true)),

    follow,

    Wander(inst, function() return GetLeaderPos(inst) end,
      function() return GetFollowDist(inst, 3) - 1 end, WANDER_TIMES),
  }, .25)

  self.bt = BT(inst, root)
end

return PetBrain
