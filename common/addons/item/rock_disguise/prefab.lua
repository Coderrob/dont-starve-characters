-- {{name}}'s rock disguise: a hat that hides its wearer, like the game's Bush Hat, if they carry
-- enough Rocks. Its settings, recipe and art are in scripts/{{id}}_rock_disguise_def.lua.
-- Made by `dst add item {{id}} rock_disguise`.

local DISGUISE = require "{{id}}_rock_disguise_def"
local ART = DISGUISE.art
local COMBAT_TAGS = { "_combat" }

local function Assets()
  local assets = {}
  for _, asset in ipairs(ART.assets) do
    assets[#assets + 1] = Asset(asset[1], asset[2])
  end
  return assets
end

-------------------------------------------------------------------------------------------
-- Wearing it, like any hat

local function HatHead(owner)
  if owner.isplayer then
    owner.AnimState:Hide("HEAD")
    owner.AnimState:Show("HEAD_HAT")
    owner.AnimState:Show("HEAD_HAT_NOHELM")
    owner.AnimState:Hide("HEAD_HAT_HELM")
  end
end

local function BareHead(owner)
  if owner.isplayer then
    owner.AnimState:Show("HEAD")
    owner.AnimState:Hide("HEAD_HAT")
    owner.AnimState:Hide("HEAD_HAT_NOHELM")
    owner.AnimState:Hide("HEAD_HAT_HELM")
  end
end

local function OnEquip(inst, owner)
  owner.AnimState:OverrideSymbol("swap_hat", ART.swap_build, ART.swap_symbol)
  owner.AnimState:Show("HAT")
  owner.AnimState:Show("HAIR_HAT")
  owner.AnimState:Hide("HAIR_NOHAT")
  owner.AnimState:Hide("HAIR")
  HatHead(owner)
  inst:ListenForEvent("newstate", inst._onnewstate, owner)
end

local function OnUnequip(inst, owner)
  owner.AnimState:ClearOverrideSymbol("swap_hat")
  owner.AnimState:Hide("HAT")
  owner.AnimState:Hide("HAIR_HAT")
  owner.AnimState:Show("HAIR_NOHAT")
  owner.AnimState:Show("HAIR")
  BareHead(owner)
  inst:RemoveEventCallback("newstate", inst._onnewstate, owner)
  -- Taken off while hiding: the disguise is over.
  inst.components.useableitem:StopUsingItem()
end

-------------------------------------------------------------------------------------------
-- Hiding

-- CREATURE stops chasing OWNER, if it was.
local function Forget(creature, owner)
  local combat = creature.components.combat
  if combat ~= nil and combat:TargetIs(owner) then
    combat:DropTarget()
  end
end

-- Everything nearby that was after OWNER forgets them. (While OWNER is in the "hide" state,
-- the game already stops new creatures from picking them as a target.)
local function ForgetOwner(owner)
  local x, y, z = owner.Transform:GetWorldPosition()
  for _, creature in ipairs(TheSim:FindEntities(x, y, z, DISGUISE.forget_dist, COMBAT_TAGS)) do
    Forget(creature, owner)
  end
end

local function StopForgetting(inst)
  if inst._hidetask ~= nil then
    inst._hidetask:Cancel()
    inst._hidetask = nil
  end
end

local function Hide(inst, owner)
  owner.sg:GoToState("hide")
  ForgetOwner(owner)
  StopForgetting(inst)
  inst._hidetask = owner:DoPeriodicTask(DISGUISE.forget_period, ForgetOwner)
end

local function StopUsing(inst)
  inst.components.useableitem:StopUsingItem()
end

-- Not enough rocks: say so, and don't hide. The use still counts as done (so the game doesn't
-- add its own "I can't do that"), and the disguise is ready again on the next tick.
local function NeedRocks(inst, owner)
  owner.components.talker:Say(GetString(owner, DISGUISE.need_rocks_line))
  inst:DoTaskInTime(0, StopUsing)
end

local function HasRocks(owner)
  return (owner.components.inventory:Has(DISGUISE.rock_prefab, DISGUISE.rocks))
end

local ON_USE = { [true] = Hide, [false] = NeedRocks }

local function OnUse(inst)
  local owner = inst.components.inventoryitem.owner
  if owner ~= nil then
    ON_USE[HasRocks(owner)](inst, owner)
  end
end

-- Doing anything but hiding (moving, say) ends the disguise.
local function WatchOwner(inst)
  return function(owner, data)
    if data.statename ~= "hide" then
      inst.components.useableitem:StopUsingItem()
    end
  end
end

-------------------------------------------------------------------------------------------

local function AddItem(inst)
  inst:AddComponent("inspectable")
  inst:AddComponent("inventoryitem")
  inst.components.inventoryitem:ChangeImageName(ART.image)
  inst.components.inventoryitem.atlasname = ART.atlas
  inst:AddComponent("tradable")
  inst:AddComponent("equippable")
  inst.components.equippable.equipslot = EQUIPSLOTS.HEAD
  inst.components.equippable:SetOnEquip(OnEquip)
  inst.components.equippable:SetOnUnequip(OnUnequip)
  MakeHauntableLaunch(inst)
end

local function AddUse(inst)
  inst._onnewstate = WatchOwner(inst)
  inst:AddComponent("useableitem")
  inst.components.useableitem:SetOnUseFn(OnUse)
  inst.components.useableitem:SetOnStopUseFn(StopForgetting)
end

local function fn()
  local inst = CreateEntity()
  inst.entity:AddTransform()
  inst.entity:AddAnimState()
  inst.entity:AddNetwork()
  MakeInventoryPhysics(inst)

  inst.AnimState:SetBank(ART.bank)
  inst.AnimState:SetBuild(ART.build)
  inst.AnimState:PlayAnimation(ART.anim)

  inst:AddTag("hat")
  inst:AddTag("hide")

  MakeInventoryFloatable(inst, "med", nil, 0.65)

  inst.entity:SetPristine()
  if not TheWorld.ismastersim then
    return inst
  end

  AddItem(inst)
  AddUse(inst)
  return inst
end

return Prefab(DISGUISE.name, fn, Assets())
