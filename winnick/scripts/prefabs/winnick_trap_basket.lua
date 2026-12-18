-- Winnick's trap basket: the game's Trap, but thrown. Its settings, recipe and art are in
-- scripts/winnick_trap_basket_def.lua. Made by `dst add item winnick trap_basket`.
--
-- It's the game's Trap (its trap component and stategraph) with a weapon and a projectile
-- added, thrown like the Boomerang. On the ground it is exactly a Trap: the trap component
-- sets it when it's dropped and resets it when it's picked up.

local BASKET = require "winnick_trap_basket_def"
local ART = BASKET.art

local SOUNDS = {
  close = "dontstarve/common/trap_close",
  rustle = "dontstarve/common/trap_rustle",
}

local function Assets()
  local assets = {}
  for _, asset in ipairs(ART.assets) do
    assets[#assets + 1] = Asset(asset[1], asset[2])
  end
  return assets
end

local function OnEquip(inst, owner)
  owner.AnimState:OverrideSymbol("swap_object", ART.swap_build, ART.swap_symbol)
  owner.AnimState:Show("ARM_carry")
  owner.AnimState:Hide("ARM_normal")
end

local function OnUnequip(inst, owner)
  owner.AnimState:ClearOverrideSymbol("swap_object")
  owner.AnimState:Hide("ARM_carry")
  owner.AnimState:Show("ARM_normal")
end

-------------------------------------------------------------------------------------------
-- Throwing it

-- Thrown from the hand, the game drops it first, which sets the trap: it isn't set while it
-- flies.
local function OnThrown(inst)
  inst.components.trap:Reset()
  inst.components.inventoryitem.pushlandedevents = false
  inst.AnimState:PlayAnimation(ART.flying_anim)
end

-- It comes down at X, Z as a set trap.
local function Land(inst, x, z)
  inst.Physics:Stop()
  inst.Physics:Teleport(x, 0, z)
  inst.components.inventoryitem.pushlandedevents = true
  inst:PushEvent("on_landed")
  inst.components.trap:Set()
  inst.sg:GoToState("idle")
end

local function IsAlive(target)
  return target.components.health == nil or not target.components.health:IsDead()
end

-- Whether the game's Trap would catch TARGET.
local function CanCatch(target)
  return target:HasTag(BASKET.catches) and not target:HasOneOfTags(BASKET.never_catches) and IsAlive(target)
end

-- Springs on TARGET just as a Trap does when something walks into it.
local function CatchIfTrappable(inst, target)
  if target:IsValid() and CanCatch(target) then
    inst.components.trap:DoTriggerOn(target)
  end
end

local function OnHit(inst, attacker, target)
  local x, _, z = target.Transform:GetWorldPosition()
  Land(inst, x, z)
  CatchIfTrappable(inst, target)
end

local function OnMiss(inst)
  local x, _, z = inst.Transform:GetWorldPosition()
  Land(inst, x, z)
end

-------------------------------------------------------------------------------------------
-- As a Trap

local function OnHarvested(inst)
  inst.components.finiteuses:Use(1)
end

local function OnUsedUp(inst)
  inst.components.inventoryitem:RemoveFromOwner()
  inst:Remove()
end

local function OnFloat(inst)
  inst.AnimState:PlayAnimation("side")
end

local function OnLand(inst)
  inst.AnimState:PlayAnimation("idle")
end

local function AddTrap(inst)
  inst.sounds = SOUNDS
  inst:AddComponent("finiteuses")
  inst.components.finiteuses:SetMaxUses(BASKET.uses)
  inst.components.finiteuses:SetUses(BASKET.uses)
  inst.components.finiteuses:SetOnFinished(OnUsedUp)
  -- Thrown hits don't wear it; catches do, as for a Trap.
  inst.components.finiteuses:SetIgnoreCombatDurabilityLoss(true)
  inst:AddComponent("trap")
  inst.components.trap.targettag = BASKET.catches
  inst.components.trap:SetOnHarvestFn(OnHarvested)
  inst.components.trap.baitsortorder = 1
  inst:ListenForEvent("floater_startfloating", OnFloat)
  inst:ListenForEvent("floater_stopfloating", OnLand)
  inst:SetStateGraph("SGtrap")
end

local function AddThrow(inst)
  inst:AddComponent("weapon")
  inst.components.weapon:SetDamage(0)
  inst.components.weapon:SetRange(BASKET.range, BASKET.range + 2)
  inst:AddComponent("projectile")
  inst.components.projectile:SetSpeed(BASKET.throw_speed)
  inst.components.projectile:SetOnThrownFn(OnThrown)
  inst.components.projectile:SetOnHitFn(OnHit)
  inst.components.projectile:SetOnMissFn(OnMiss)
  inst:AddComponent("equippable")
  inst.components.equippable:SetOnEquip(OnEquip)
  inst.components.equippable:SetOnUnequip(OnUnequip)
end

local function AddItem(inst)
  inst:AddComponent("inspectable")
  inst:AddComponent("inventoryitem")
  inst.components.inventoryitem:ChangeImageName(ART.image)
  inst.components.inventoryitem.atlasname = ART.atlas
  MakeHauntableLaunch(inst)
end

local function fn()
  local inst = CreateEntity()
  inst.entity:AddTransform()
  inst.entity:AddAnimState()
  inst.entity:AddSoundEmitter()
  inst.entity:AddMiniMapEntity()
  inst.entity:AddNetwork()
  MakeInventoryPhysics(inst)
  RemovePhysicsColliders(inst)

  inst.MiniMapEntity:SetIcon(ART.minimap)
  inst.AnimState:SetBank(ART.bank)
  inst.AnimState:SetBuild(ART.build)
  inst.AnimState:PlayAnimation(ART.anim)

  inst:AddTag("trap")
  -- thrown: the player throws it like a Boomerang
  inst:AddTag("thrown")
  -- weapon and projectile (from their components), added here for the client
  inst:AddTag("weapon")
  inst:AddTag("projectile")

  MakeInventoryFloatable(inst, "med", 0.05, { 0.8, 0.5, 0.8 }, nil, nil, { bank = ART.bank, anim = "side" })

  inst.entity:SetPristine()
  if not TheWorld.ismastersim then
    return inst
  end

  AddItem(inst)
  AddTrap(inst)
  AddThrow(inst)
  return inst
end

return Prefab(BASKET.name, fn, Assets())
