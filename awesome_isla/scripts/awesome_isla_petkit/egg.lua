-- Copied from common/lua/petkit/egg.lua by `dst build` and `dst add`. Edit that file, not this copy.
-- Makes a pet's egg from its definition (def.egg).
--
-- The egg can't be eaten, cooked or spoiled, and never dies from cold or heat. Put it on
-- the ground and have its owner stay within def.egg.near_dist of it: after
-- def.egg.hatch_time seconds it hatches def.egg.hatches, which follows them. An egg nobody
-- owns yet belongs to the first player of the right character who picks it up (or loads in
-- holding it) and has no pet or egg of this kind yet, or else to the first one without a
-- pet who hatches it. It never hatches for an owner who already has a living pet of this
-- kind. It warms up on land or on a boat's deck. It's "irreplaceable", so the owner
-- drops it (never loses it) when they log out or change shards, like Chester's Eye Bone.

local Owner = require "awesome_isla_petkit/owner"

local Egg = {}

-------------------------------------------------------------------------------------------
-- How it looks: resting, or wobbling while it warms up

local function ShowResting(inst)
  inst.AnimState:PlayAnimation(inst._petdef.egg.anims.rest)
end

local function ShowWarming(inst)
  local anims = inst._petdef.egg.anims
  inst.AnimState:PlayAnimation(anims.start)
  inst.AnimState:PushAnimation(anims.warm, true)
end

local LOOKS = { rest = ShowResting, warm = ShowWarming }

local function LookFor(progress)
  return progress > 0 and "warm" or "rest"
end

local function ShowLook(inst, look)
  if inst._look ~= look then
    inst._look = look
    LOOKS[look](inst)
  end
end

-- Play its look from the start (after it's dropped or loaded).
local function RefreshLook(inst)
  inst._look = nil
  ShowLook(inst, LookFor(inst._progress))
end

-------------------------------------------------------------------------------------------
-- Hatching

-- Land, or a boat's deck.
local function IsSolidAt(x, z)
  local map = TheWorld.Map
  return map:IsVisualGroundAtPoint(x, 0, z) or map:GetPlatformAtPoint(x, z) ~= nil
end

local function IsResting(inst)
  local x, _, z = inst.Transform:GetWorldPosition()
  return not inst.components.inventoryitem:IsHeld() and IsSolidAt(x, z)
end

-- Its owner (if they have no pet yet), or, if nobody owns it, a player nearby who could
-- adopt it.
local function Keeper(inst)
  local def = inst._petdef
  local userid = Owner.Of(inst)
  if userid ~= nil then
    return Owner.FindAdopter(def, userid, inst)
  end
  return Owner.Adopter(def, inst, def.egg.near_dist)
end

local function IsWarmedBy(inst, player)
  return Owner.IsAlive(player) and inst:IsNear(player, inst._petdef.egg.near_dist)
end

local function IfWarmedBy(inst, player)
  return IsWarmedBy(inst, player) and player or nil
end

-- The player keeping it warm right now, if any.
local function Warmer(inst)
  if not IsResting(inst) then
    return nil
  end
  return IfWarmedBy(inst, Keeper(inst))
end

local function Hatch(inst, player)
  local def = inst._petdef
  local pet = SpawnPrefab(def.egg.hatches)
  pet.Transform:SetPosition(inst.Transform:GetWorldPosition())
  Owner.Set(pet, player.userid)
  inst:Remove()
  pet.components.follower:SetLeader(player)
  pet.sg:GoToState(def.egg.hatch_state)
  def.say(player, def.speech.hatch)
end

local function Warm(inst, player)
  inst._progress = inst._progress + 1
  ShowLook(inst, "warm")
  if inst._progress >= inst._petdef.egg.hatch_time then
    Hatch(inst, player)
  end
end

local function EggTick(inst)
  local player = Warmer(inst)
  if player ~= nil then
    Warm(inst, player)
  end
end

-- It only counts down while it's out of every inventory and container.
local function StartTicking(inst)
  if inst._tick == nil then
    inst._tick = inst:DoPeriodicTask(1, EggTick, math.random())
  end
end

local function StopTicking(inst)
  if inst._tick ~= nil then
    inst._tick:Cancel()
    inst._tick = nil
  end
end

-------------------------------------------------------------------------------------------
-- Claiming: an unowned egg belongs to the first owner-type player who holds it

local function Holder(inst)
  return inst.components.inventoryitem:GetGrandOwner()
end

local function IsClaimable(inst, holder)
  return Owner.Of(inst) == nil and Owner.IsOwnerType(inst._petdef, holder)
end

-- A player has one pet or egg at a time: one who already has one leaves this egg unowned.
local function ClaimFor(inst, holder)
  local userid = Owner.UserId(holder)
  if not Owner.HasClaim(inst._petdef, userid, inst) then
    Owner.Set(inst, userid)
  end
end

local function TryClaim(inst)
  local holder = Holder(inst)
  if IsClaimable(inst, holder) then
    ClaimFor(inst, holder)
  end
end

-- A player loading in holds their items before they get their userid, on "setowner".
-- Both inventory events can call this, so it only waits once.
local function ClaimWhenNamed(inst, holder)
  if inst._claim_pending then
    return
  end
  inst._claim_pending = true
  local function OnNamed()
    inst._claim_pending = nil
    inst:RemoveEventCallback("setowner", OnNamed, holder)
    TryClaim(inst)
  end
  inst:ListenForEvent("setowner", OnNamed, holder)
end

local function NeedsHolderName(inst, holder)
  return IsClaimable(inst, holder) and Owner.UserId(holder) == nil
end

local function OnHeld(inst)
  StopTicking(inst)
  local holder = Holder(inst)
  if NeedsHolderName(inst, holder) then
    ClaimWhenNamed(inst, holder)
  end
  TryClaim(inst)
end

local function OnDropped(inst)
  StartTicking(inst)
  RefreshLook(inst)
end

-------------------------------------------------------------------------------------------
-- Building the prefab

local function GetStatus(inst)
  return inst._progress > 0 and "HATCHING" or nil
end

local function OnSave(inst, data)
  data.owner = Owner.Of(inst)
  data.progress = inst._progress
end

local function OnLoad(inst, data)
  if data ~= nil then
    Owner.Set(inst, data.owner)
    inst._progress = data.progress or 0
    RefreshLook(inst)
  end
end

-- What clients and the server both build.
local function CreateEggEntity(egg)
  local inst = CreateEntity()

  inst.entity:AddTransform()
  inst.entity:AddAnimState()
  inst.entity:AddSoundEmitter()
  inst.entity:AddNetwork()

  MakeInventoryPhysics(inst)

  inst.AnimState:SetBank(egg.bank)
  inst.AnimState:SetBuild(egg.build)
  inst.AnimState:PlayAnimation(egg.anims.rest)

  inst:AddTag("irreplaceable")
  inst:AddTag("nonpotatable")

  MakeInventoryFloatable(inst)

  inst.entity:SetPristine()
  return inst
end

-- What only the server adds.
local function SetUpEgg(inst, def)
  inst._petdef = def
  inst._progress = 0
  Owner.Track(def, inst)

  inst:AddComponent("inspectable")
  inst.components.inspectable.getstatus = GetStatus

  inst:AddComponent("inventoryitem")
  inst.components.inventoryitem:ChangeImageName(def.egg.image)
  inst.components.inventoryitem:SetOnDroppedFn(OnDropped)
  inst:ListenForEvent("onputininventory", OnHeld)
  inst:ListenForEvent("onownerputininventory", OnHeld)

  inst.components.floater:SetVerticalOffset(def.egg.float_offset)
  inst.components.floater:SetScale(def.egg.float_scale)

  MakeHauntableLaunch(inst)

  StartTicking(inst)
  inst.OnSave = OnSave
  inst.OnLoad = OnLoad
end

-- The egg prefab for the pet defined by DEF.
function Egg.Make(def)
  local function fn()
    local inst = CreateEggEntity(def.egg)
    if TheWorld.ismastersim then
      SetUpEgg(inst, def)
    end
    return inst
  end
  return Prefab(def.egg.name, fn, nil, def.egg.deps)
end

return Egg
