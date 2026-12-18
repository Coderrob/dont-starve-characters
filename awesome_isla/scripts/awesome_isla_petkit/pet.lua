-- Copied from common/lua/petkit/pet.lua by `dst build` and `dst add`. Edit that file, not this copy.
-- Makes one growth stage of a pet (a baby, teen or adult Tallbird, say) from its definition.
--
-- Every stage:
--   * follows its owner and finds them again after a reload or rejoin
--   * only gets hungry while it has a living owner, and eats only def.foods
--   * fights whatever goes after its owner (see guard.lua)
--   * grows into stage.next after stage.grow_time, keeping owner, hunger and health
--   * turns straight back into its egg when it dies, and drops nothing
--
-- The stage table (def.stages[name]) holds its stats and art. The game's stategraphs call
-- inst.userfunctions, so those are filled in below. README.md says what a stategraph needs.

local Owner = require "awesome_isla_petkit/owner"
local Guard = require "awesome_isla_petkit/guard"
local brain = require "awesome_isla_petkit/brain"

local Pet = {}

local BASE_TAGS = { "animal", "companion", "character", "notraptrigger", "trader" }

local function Leader(inst)
  return inst.components.follower:GetLeader()
end

-- T[KEY], or DEFAULT when the definition leaves it out.
local function Field(t, key, default)
  local value = t[key]
  if value == nil then
    return default
  end
  return value
end

-------------------------------------------------------------------------------------------
-- Hunger

-- Hunger bands, hungriest first, and what each one means for peeping and inspecting.
local HUNGER_BANDS = {
  { below = .25, level = "VERYHUNGRY" },
  { below = .5, level = "HUNGRY" },
}
local PEEP_CHANCE = { STARVING = 1, VERYHUNGRY = .9, HUNGRY = .75, FULL = .1 }
local STATUS = { STARVING = "STARVING", VERYHUNGRY = "HUNGRY", HUNGRY = "HUNGRY" }

local function LevelForPercent(percent)
  for _, band in ipairs(HUNGER_BANDS) do
    if percent < band.below then
      return band.level
    end
  end
  return "FULL"
end

local function HungerLevel(inst)
  local hunger = inst.components.hunger
  if hunger:IsStarving() then
    return "STARVING"
  end
  return LevelForPercent(hunger:GetPercent())
end

local function GetPeepChance(inst)
  return PEEP_CHANCE[HungerLevel(inst)]
end

local function GetStatus(inst)
  return STATUS[HungerLevel(inst)]
end

-------------------------------------------------------------------------------------------
-- Waiting: it only gets hungry and grows while it's with its living owner

-- def.leash_dist when the definition leaves it out.
local DEFAULT_LEASH_DIST = 30
-- How often (seconds) it checks whether its owner has gone out of reach, such as off on
-- a boat: it can't follow them onto one.
local LEASH_CHECK_PERIOD = 2

local WAIT_REASON = "petkit_owner_away"

local function IsWithOwner(inst, leader)
  return Owner.IsAlive(leader) and inst:IsNear(leader, Field(inst._petdef, "leash_dist", DEFAULT_LEASH_DIST))
end

local function Wait(inst)
  inst.components.hunger:Pause()
  if inst.components.growable ~= nil then
    inst.components.growable:Pause(WAIT_REASON)
  end
end

local function CarryOn(inst)
  inst.components.hunger:Resume()
  if inst.components.growable ~= nil then
    inst.components.growable:Resume(WAIT_REASON)
  end
end

-- It waits (no hunger, no growing) while its owner is logged out, on another shard, a
-- ghost (it keeps a dead owner as its leader), or more than def.leash_dist away.
local function SyncWaiting(inst)
  if IsWithOwner(inst, Leader(inst)) then
    CarryOn(inst)
  else
    Wait(inst)
  end
end

local LEADER_LIFE_EVENTS = { "ms_becameghost", "ms_respawnedfromghost" }

-- Listen to (how = "ListenForEvent") or stop listening to (how = "RemoveEventCallback")
-- LEADER dying and coming back.
local function WatchLeader(inst, leader, how)
  if leader == nil then
    return
  end
  for _, event in ipairs(LEADER_LIFE_EVENTS) do
    inst[how](inst, event, inst._sync_waiting, leader)
  end
end

local function OnLeaderChanged(inst, data)
  WatchLeader(inst, data.old, "RemoveEventCallback")
  WatchLeader(inst, data.new, "ListenForEvent")
  SyncWaiting(inst)
end

-------------------------------------------------------------------------------------------
-- Owner

local function NeedsOwner(inst)
  return not inst.components.health:IsDead() and Leader(inst) == nil
end

-- Called once it loads, when anyone joins, and by the stategraphs
-- (userfunctions.FollowLeader) while it has nobody to follow.
local function FollowOwner(inst)
  if NeedsOwner(inst) then
    inst.components.follower:SetLeader(Owner.Find(inst._petdef, Owner.Of(inst)))
  end
end

-------------------------------------------------------------------------------------------
-- Growing up

local function CopyPetState(from, to)
  to.Transform:SetPosition(from.Transform:GetWorldPosition())
  to.Transform:SetRotation(from.Transform:GetRotation())
  Owner.Set(to, Owner.Of(from))
  to.components.hunger:SetPercent(from.components.hunger:GetPercent())
  to.components.health:SetPercent(from.components.health:GetPercent())
end

local function IdleState(stage)
  return Field(stage, "idle_state", "idle")
end

-- Becomes its next stage. The stategraph calls this (as SpawnTeen / SpawnAdult) when the
-- grow-up animation ends; without a grow state, TryGrowUp calls it straight away.
local function GrowUp(inst)
  local grown = SpawnPrefab(inst._stage.next)
  CopyPetState(inst, grown)
  local leader = Leader(inst)
  inst:Remove()
  grown.components.follower:SetLeader(leader)
  grown.sg:GoToState(IdleState(grown._stage))
end

local function GrowState(stage)
  return Field(stage, "grow_state", "growup")
end

local function HasState(inst, name)
  return name and inst.sg.sg.states[name] ~= nil
end

local function GoGrowUp(inst)
  local state = GrowState(inst._stage)
  if HasState(inst, state) then
    inst.sg:GoToState(state)
  else
    GrowUp(inst)
  end
end

local function IsBusy(inst)
  return inst.components.health:IsDead() or inst.sg:HasStateTag("busy")
end

-- Tried every second once it's due, until it works: being hit or frozen interrupts the
-- grow state (and anything else busy has to finish first).
local function TryGrowUp(inst)
  if not IsBusy(inst) then
    GoGrowUp(inst)
  end
end

local function StartGrowUp(inst)
  if inst._growup_task == nil then
    inst._growup_task = inst:DoPeriodicTask(1, TryGrowUp, 0)
  end
end

local function NoChange() end

local function GrowthStages(stage)
  return {
    { name = "growing", time = function() return stage.grow_time end, fn = NoChange },
    { name = "grown", fn = StartGrowUp },
  }
end

local function AddGrowth(inst, stage)
  if stage.next == nil then
    return
  end
  inst:AddComponent("growable")
  inst.components.growable.stages = GrowthStages(stage)
  inst.components.growable:SetStage(1)
  inst.components.growable:StartGrowing()
end

-------------------------------------------------------------------------------------------
-- Dying: back into the egg

local function Mourner(inst)
  return Leader(inst) or Owner.Find(inst._petdef, Owner.Of(inst))
end

local function SpawnEgg(def, owner_userid, x, z)
  local egg = SpawnPrefab(def.egg.name)
  egg.Transform:SetPosition(x, 0, z)
  Owner.Set(egg, owner_userid)
  return egg
end

local function BecomeEgg(inst)
  local def = inst._petdef
  inst._became_egg = true
  inst.persists = false
  local x, y, z = inst.Transform:GetWorldPosition()
  SpawnEgg(def, Owner.Of(inst), x, z)
  SpawnPrefab(def.reborn_fx).Transform:SetPosition(x, y, z)
  def.say(Mourner(inst), def.speech.reborn)
  inst:DoTaskInTime(0, inst.Remove)
end

local function OnDeath(inst)
  if not inst._became_egg then
    BecomeEgg(inst)
  end
end

-------------------------------------------------------------------------------------------
-- Food

local function IsListedFood(def, item)
  return def.foods ~= nil and def.foods[item.prefab] == true
end

local function HasFoodTag(def, item)
  return def.food_tags ~= nil and item:HasAnyTag(def.food_tags)
end

-- One of def.foods, or anything with one of def.food_tags.
local function IsFood(inst, item)
  return item ~= nil and (IsListedFood(inst._petdef, item) or HasFoodTag(inst._petdef, item))
end

-- Whether it would eat ITEM at all: a food (above), and edible as def.food_types.
local function WouldEat(inst, item)
  return item ~= nil and inst.components.eater:PrefersToEat(item)
end

local function NeedsFood(inst)
  return inst.components.hunger:GetPercent() < 1 or inst.components.health:GetPercent() < 1
end

local function ShouldAcceptItem(inst, item)
  return WouldEat(inst, item) and NeedsFood(inst)
end

local function RemoveIfLeft(item)
  if item:IsValid() then
    item:Remove()
  end
end

-- The trader hands the food over without deleting it; eating it is what removes it.
local function OnGetItemFromPlayer(inst, giver, item)
  inst.components.eater:Eat(item, giver)
  RemoveIfLeft(item)
end

-- Its leader, or its owner if it has lost its leader.
local function IsOwnerOrLeader(inst, player)
  return player == Leader(inst) or player == Owner.Find(inst._petdef, Owner.Of(inst))
end

-- Only its owner says it's full: anyone else offering food gets no line.
local function OnRefuseItem(inst, giver, item)
  if WouldEat(inst, item) and IsOwnerOrLeader(inst, giver) then
    inst._petdef.say(giver, inst._petdef.speech.full)
  end
end

-- What one bite does for this pet, whatever the food normally does (rot normally hurts).
local function FoodStats(inst)
  local stage = inst._stage
  return inst.components.health.maxhealth * stage.food_heal, stage.food_hunger, 0
end

local function OnEat(inst)
  inst.components.combat:SetTarget(nil)
end

-- The eater's food types are broad (rot is "GENERIC", like lots of things), so it also
-- checks the exact foods (or food tags) the pet eats.
local function OnlyFoods(inst, eater_fn)
  return function(eater, food)
    return IsFood(inst, food) and eater_fn(eater, food)
  end
end

local function AddDiet(inst, def)
  inst:AddComponent("eater")
  local eater = inst.components.eater
  eater:SetDiet(def.food_types, def.food_types)
  eater.custom_stats_mod_fn = FoodStats
  eater:SetOnEatFn(OnEat)
  eater.CanEat = OnlyFoods(inst, eater.CanEat)
  eater.PrefersToEat = OnlyFoods(inst, eater.PrefersToEat)
end

local function AddTrading(inst)
  inst:AddComponent("trader")
  inst.components.trader:SetAcceptTest(ShouldAcceptItem)
  inst.components.trader.onaccept = OnGetItemFromPlayer
  inst.components.trader.onrefuse = OnRefuseItem
  inst.components.trader.deleteitemonaccept = false
end

-------------------------------------------------------------------------------------------
-- Fighting

local function Retarget(inst)
  return Guard.Retarget(inst._petdef, inst)
end

local function KeepTarget(inst, target)
  return Guard.KeepTarget(inst._petdef, inst, target)
end

local function OnAttacked(inst, data)
  if Guard.ShouldFightBack(inst._petdef, inst, data.attacker) then
    inst.components.combat:SetTarget(data.attacker)
  end
end

-- Like the game's Smallbird. Its owner's Leader component also hands it the owner's
-- attackers and the owner's own new target, so it doesn't need to look more often.
local RETARGET_PERIOD = 3

local function AddCombat(inst, stage)
  inst:AddComponent("combat")
  local combat = inst.components.combat
  combat.hiteffectsymbol = Field(stage, "hit_symbol", "head")
  combat:SetDefaultDamage(stage.damage)
  combat:SetAttackPeriod(stage.attack_period)
  combat:SetRange(stage.range)
  combat:SetRetargetFunction(RETARGET_PERIOD, Retarget)
  combat:SetKeepTargetFunction(KeepTarget)
  inst:ListenForEvent("attacked", OnAttacked)
end

-------------------------------------------------------------------------------------------
-- Building the prefab

-- The game's stategraphs call these.
local USERFUNCTIONS = {
  FollowLeader = FollowOwner,
  GetPeepChance = GetPeepChance,
  SpawnTeen = GrowUp,
  SpawnAdult = GrowUp,
}

local function OnSave(inst, data)
  data.owner = Owner.Of(inst)
end

local function OnLoad(inst, data)
  if data ~= nil then
    Owner.Set(inst, data.owner)
  end
end

local function AddTags(inst, tags)
  for _, tag in ipairs(tags) do
    inst:AddTag(tag)
  end
end

local function AddBody(inst, stage)
  inst:AddComponent("health")
  inst.components.health:SetMaxHealth(stage.health)

  inst:AddComponent("hunger")
  inst.components.hunger:SetMax(stage.hunger)
  inst.components.hunger:SetRate(stage.hunger / stage.starve_time)
  inst.components.hunger:SetKillRate(stage.health / stage.starve_kill_time)
end

local function AddFollowing(inst)
  inst:AddComponent("follower")
  inst.components.follower:KeepLeaderOnAttacked()
  inst.components.follower.keepdeadleader = true
  inst._sync_waiting = function()
    SyncWaiting(inst)
  end
  inst:ListenForEvent("leaderchanged", OnLeaderChanged)
  -- Its owner comes back by joining (a rejoin, or back from another shard).
  inst:ListenForEvent("ms_playerjoined", function()
    FollowOwner(inst)
  end, TheWorld)
  inst:DoTaskInTime(0, FollowOwner)
  inst:DoPeriodicTask(LEASH_CHECK_PERIOD, SyncWaiting, 0)
end

-- What clients and the server both build.
local function CreatePetEntity(def, stage)
  local inst = CreateEntity()

  inst.entity:AddTransform()
  inst.entity:AddAnimState()
  inst.entity:AddSoundEmitter()
  inst.entity:AddDynamicShadow()
  inst.entity:AddNetwork()

  stage.art(inst)

  inst.Physics:SetCollisionGroup(COLLISION.CHARACTERS)
  inst.Physics:SetCollisionMask(COLLISION.WORLD, COLLISION.OBSTACLES, COLLISION.CHARACTERS)
  inst.Transform:SetFourFaced()

  AddTags(inst, BASE_TAGS)
  AddTags(inst, stage.tags)
  inst:AddTag(def.pet_tag)

  inst.entity:SetPristine()
  return inst
end

-- What only the server adds.
local function SetUpPet(inst, def, stage)
  inst._petdef = def
  inst._stage = stage
  Owner.Track(def, inst)
  inst.userfunctions = USERFUNCTIONS

  inst:AddComponent("locomotor") -- must come before the stategraph
  inst.components.locomotor.walkspeed = stage.walkspeed
  inst:SetStateGraph(stage.stategraph)
  inst:SetBrain(brain)

  AddBody(inst, stage)
  AddCombat(inst, stage)
  AddFollowing(inst)
  AddDiet(inst, def)
  AddTrading(inst)
  AddGrowth(inst, stage)

  inst:AddComponent("inspectable")
  inst.components.inspectable.getstatus = GetStatus
  inst:AddComponent("lootdropper") -- empty: it turns back into its egg instead

  stage.master(inst)
  MakeHauntablePanic(inst)

  inst:ListenForEvent("death", OnDeath)
  inst.OnSave = OnSave
  inst.OnLoad = OnLoad
end

-- The prefab for stage NAME of the pet defined by DEF.
function Pet.MakeStage(def, name)
  local stage = def.stages[name]
  local function fn()
    local inst = CreatePetEntity(def, stage)
    if TheWorld.ismastersim then
      SetUpPet(inst, def, stage)
    end
    return inst
  end
  return Prefab(name, fn, nil, stage.deps)
end

return Pet
