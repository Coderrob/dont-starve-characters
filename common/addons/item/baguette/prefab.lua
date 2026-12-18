-- {{name}}'s stale baguette: a spear-like weapon (it's bread, but very stale). Its stats,
-- recipe and art are in scripts/{{id}}_baguette_def.lua. Made by `dst add item {{id}} baguette`.

local BAGUETTE = require "{{id}}_baguette_def"
local ART = BAGUETTE.art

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

-- Worn out: tell the holder (they say their "tool broke" line), then it crumbles away.
local function OnFinished(inst)
  local owner = inst.components.inventoryitem.owner
  if owner ~= nil then
    owner:PushEvent("toolbroke", { tool = inst })
  end
  inst:Remove()
end

local function AddWeapon(inst)
  inst:AddComponent("weapon")
  inst.components.weapon:SetDamage(BAGUETTE.damage)
  inst:AddComponent("finiteuses")
  inst.components.finiteuses:SetMaxUses(BAGUETTE.uses)
  inst.components.finiteuses:SetUses(BAGUETTE.uses)
  inst.components.finiteuses:SetOnFinished(OnFinished)
end

local function AddItem(inst)
  inst:AddComponent("inspectable")
  inst:AddComponent("inventoryitem")
  inst.components.inventoryitem:ChangeImageName(ART.image)
  inst.components.inventoryitem.atlasname = ART.atlas
  inst:AddComponent("equippable")
  inst.components.equippable:SetOnEquip(OnEquip)
  inst.components.equippable:SetOnUnequip(OnUnequip)
  MakeHauntableLaunch(inst)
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

  -- weapon (from the weapon component), added here for the client
  inst:AddTag("weapon")

  MakeInventoryFloatable(inst, "med", 0.05, { 1.1, 0.5, 1.1 }, true, -9, { sym_build = ART.swap_build, sym_name = ART.swap_symbol })

  inst.entity:SetPristine()
  if not TheWorld.ismastersim then
    return inst
  end

  AddWeapon(inst)
  AddItem(inst)
  return inst
end

return Prefab(BAGUETTE.name, fn, Assets())
