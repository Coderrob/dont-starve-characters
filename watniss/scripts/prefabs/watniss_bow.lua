-- Watniss's bow, arrows and quiver, and the arrow in flight. Their stats, recipes and art are
-- in scripts/watniss_bow_def.lua. Made by `dst add item watniss bow`.
--
-- How the bow works: while it's held and the wearer's quiver has an arrow, it's "loaded": it
-- has a projectile and a range, and the "blowpipe" tag that makes the player shoot it like a
-- blow dart (as the game's houndstooth blowpipe does). Each shot takes one arrow from the
-- quiver and wears the bow by one use. With no arrow (or no quiver) it isn't loaded, and an
-- attack is just a weak bash.

local BOW = require "watniss_bow_def"
local ART = BOW.art

local function Assets(art)
  local assets = {}
  for _, asset in ipairs(art.assets) do
    assets[#assets + 1] = Asset(asset[1], asset[2])
  end
  return assets
end

local function Look(inst, art)
  inst.AnimState:SetBank(art.bank)
  inst.AnimState:SetBuild(art.build)
  inst.AnimState:PlayAnimation(art.anim)
end

local function Picture(inst, art)
  inst.components.inventoryitem:ChangeImageName(art.image)
  inst.components.inventoryitem.atlasname = art.atlas
end

local function NewItem(art)
  local inst = CreateEntity()
  inst.entity:AddTransform()
  inst.entity:AddAnimState()
  inst.entity:AddNetwork()
  MakeInventoryPhysics(inst)
  Look(inst, art)
  return inst
end

-------------------------------------------------------------------------------------------
-- The quiver and its arrows

local function IsArrow(item)
  return item.prefab == BOW.arrow.name
end

local function IsQuiver(item)
  return item ~= nil and item.prefab == BOW.quiver.name
end

-- The quiver OWNER wears, or nil.
local function WornQuiver(owner)
  local body = owner.components.inventory:GetEquippedItem(EQUIPSLOTS.BODY)
  return IsQuiver(body) and body or nil
end

-- The next arrow in OWNER's worn quiver, and the quiver; nil when there isn't one.
local function NextArrow(owner)
  local quiver = WornQuiver(owner)
  return quiver ~= nil and quiver.components.container:FindItem(IsArrow) or nil, quiver
end

-------------------------------------------------------------------------------------------
-- The bow

local function Load(bow)
  bow.components.weapon:SetProjectile(BOW.shot.name)
  bow.components.weapon:SetRange(BOW.range, BOW.range + 2)
  bow:AddTag("blowpipe") -- shoots with the blow dart animation
  bow:AddTag("rangedweapon")
end

local function Unload(bow)
  bow.components.weapon:SetProjectile(nil)
  bow.components.weapon:SetRange(nil)
  bow:RemoveTag("blowpipe")
  bow:RemoveTag("rangedweapon")
end

local LOAD = { [true] = Load, [false] = Unload }

-- The holder of BOW, while it's held in the hand; nil otherwise.
local function Holder(bow)
  local owner = bow.components.inventoryitem.owner
  return bow.components.equippable:IsEquipped() and owner or nil
end

local function HasArrow(owner)
  return owner ~= nil and owner.components.inventory ~= nil and NextArrow(owner) ~= nil
end

-- Loads BOW if its holder has an arrow to shoot, and unloads it if not.
local function Refresh(bow)
  LOAD[HasArrow(Holder(bow))](bow)
end

local WATCHED = { "equip", "unequip", BOW.ammo_event }

local function OnBowEquip(bow, owner)
  owner.AnimState:OverrideSymbol("swap_object", ART.bow.swap_build, ART.bow.swap_symbol)
  owner.AnimState:Show("ARM_carry")
  owner.AnimState:Hide("ARM_normal")
  for _, event in ipairs(WATCHED) do
    bow:ListenForEvent(event, bow._refresh, owner)
  end
  Refresh(bow)
end

local function OnBowUnequip(bow, owner)
  owner.AnimState:ClearOverrideSymbol("swap_object")
  owner.AnimState:Hide("ARM_carry")
  owner.AnimState:Show("ARM_normal")
  for _, event in ipairs(WATCHED) do
    bow:RemoveEventCallback(event, bow._refresh, owner)
  end
  Refresh(bow)
end

local function TakeArrow(arrow, quiver)
  if arrow ~= nil then
    quiver.components.container:RemoveItem(arrow, false):Remove()
  end
end

-- After each shot: one arrow less, one use less.
local function OnShot(bow, attacker)
  TakeArrow(NextArrow(attacker))
  Refresh(bow)
  bow.components.finiteuses:Use(1)
end

local function OnBowBroke(bow)
  local owner = bow.components.inventoryitem.owner
  if owner ~= nil then
    owner:PushEvent("toolbroke", { tool = bow })
  end
  bow:Remove()
end

local function BowServer(bow)
  bow._refresh = function()
    Refresh(bow)
  end
  bow:AddComponent("weapon")
  bow.components.weapon:SetDamage(BOW.bash_damage)
  bow.components.weapon:SetOnProjectileLaunched(OnShot)
  bow:AddComponent("finiteuses")
  bow.components.finiteuses:SetMaxUses(BOW.uses)
  bow.components.finiteuses:SetUses(BOW.uses)
  bow.components.finiteuses:SetOnFinished(OnBowBroke)
  bow:AddComponent("inspectable")
  bow:AddComponent("inventoryitem")
  Picture(bow, ART.bow)
  bow:AddComponent("equippable")
  bow.components.equippable:SetOnEquip(OnBowEquip)
  bow.components.equippable:SetOnUnequip(OnBowUnequip)
  MakeHauntableLaunch(bow)
end

local function BowFn()
  local bow = NewItem(ART.bow)
  -- weapon (from the weapon component), added here for the client
  bow:AddTag("weapon")
  MakeInventoryFloatable(bow, "small", 0.05, { 0.75, 0.5, 0.75 })
  bow.entity:SetPristine()
  if not TheWorld.ismastersim then
    return bow
  end
  BowServer(bow)
  return bow
end

-------------------------------------------------------------------------------------------
-- An arrow in flight. It hits harder the closer its target was when it was shot.

-- The archer, not the bow, shoots the arrow: it flies from where they stand and its hit is
-- theirs, even if the bow broke on this shot.
local function OnLoosed(shot, bow, target, attacker)
  shot.launch_pos = attacker:GetPosition()
  shot.components.projectile.owner = attacker
  shot.components.projectile.start = shot.launch_pos
end

-- 1 at point blank, falling to 0 at the bow's range (and beyond).
local function Closeness(shot, target)
  local from = shot.launch_pos or target:GetPosition()
  local distance = math.sqrt(distsq(from, target:GetPosition()))
  return math.max(0, 1 - distance / BOW.range)
end

local function ShotDamage(shot, attacker, target)
  return BOW.damage * (1 + BOW.close_bonus * Closeness(shot, target))
end

local function OnShotHit(shot, attacker, target)
  local impact = SpawnPrefab("impact")
  impact.Transform:SetPosition(target.Transform:GetWorldPosition())
  shot:Remove()
end

local function ShotServer(shot)
  shot.persists = false
  shot:AddComponent("weapon")
  shot.components.weapon:SetDamage(ShotDamage)
  shot:AddComponent("projectile")
  shot.components.projectile:SetSpeed(BOW.shot_speed)
  shot.components.projectile:SetOnThrownFn(OnLoosed)
  shot.components.projectile:SetOnHitFn(OnShotHit)
  shot.components.projectile:SetOnMissFn(shot.Remove)
  shot.components.projectile.range = BOW.range * 2
  -- Its own damage, not the bow's (the bow only bashes).
  shot.components.projectile.has_damage_set = true
end

local function ShotFn()
  local shot = CreateEntity()
  shot.entity:AddTransform()
  shot.entity:AddAnimState()
  shot.entity:AddNetwork()
  MakeProjectilePhysics(shot)
  Look(shot, ART.shot)
  shot.AnimState:SetOrientation(ANIM_ORIENTATION.OnGround)
  shot:AddTag("weapon")
  shot:AddTag("projectile")
  shot:AddTag("NOCLICK")
  shot:AddTag("NOBLOCK")
  shot.entity:SetPristine()
  if not TheWorld.ismastersim then
    return shot
  end
  ShotServer(shot)
  return shot
end

-------------------------------------------------------------------------------------------
-- An arrow, in the inventory or the quiver

local function ArrowFn()
  local arrow = NewItem(ART.arrow)
  MakeInventoryFloatable(arrow, "small", 0.05, { 0.75, 0.5, 0.75 })
  arrow.entity:SetPristine()
  if not TheWorld.ismastersim then
    return arrow
  end
  arrow:AddComponent("inspectable")
  arrow:AddComponent("inventoryitem")
  Picture(arrow, ART.arrow)
  arrow:AddComponent("stackable")
  MakeHauntableLaunch(arrow)
  return arrow
end

-------------------------------------------------------------------------------------------
-- The quiver: worn on the body; holds only arrows.

local function OnQuiverEquip(quiver, owner)
  owner.AnimState:OverrideSymbol("swap_body", ART.quiver.swap_build, ART.quiver.swap_symbol)
  quiver.components.container:Open(owner)
end

local function OnQuiverUnequip(quiver, owner)
  owner.AnimState:ClearOverrideSymbol("swap_body")
  quiver.components.container:Close(owner)
end

local function OnQuiverToModel(quiver, owner)
  quiver.components.container:Close(owner)
end

-- Arrows went in or out: tell whoever has it, so their bow can check.
local function TellOwner(quiver)
  local owner = quiver.components.inventoryitem.owner
  if owner ~= nil then
    owner:PushEvent(BOW.ammo_event)
  end
end

local function QuiverServer(quiver)
  quiver:AddComponent("inspectable")
  quiver:AddComponent("inventoryitem")
  quiver.components.inventoryitem.cangoincontainer = false
  Picture(quiver, ART.quiver)
  quiver:AddComponent("equippable")
  quiver.components.equippable.equipslot = EQUIPSLOTS.BODY
  quiver.components.equippable:SetOnEquip(OnQuiverEquip)
  quiver.components.equippable:SetOnUnequip(OnQuiverUnequip)
  quiver.components.equippable:SetOnEquipToModel(OnQuiverToModel)
  quiver:AddComponent("container")
  quiver.components.container:WidgetSetup(BOW.quiver.name)
  quiver:ListenForEvent("itemget", TellOwner)
  quiver:ListenForEvent("itemlose", TellOwner)
  MakeHauntableLaunchAndDropFirstItem(quiver)
end

local function QuiverFn()
  local quiver = NewItem(ART.quiver)
  quiver.entity:AddSoundEmitter()
  quiver.foleysound = "dontstarve/movement/foley/backpack"
  MakeInventoryFloatable(quiver, "small", 0.2)
  quiver.entity:SetPristine()
  if not TheWorld.ismastersim then
    return quiver
  end
  QuiverServer(quiver)
  return quiver
end

return Prefab(BOW.bow.name, BowFn, Assets(ART.bow), { BOW.shot.name }),
  Prefab(BOW.arrow.name, ArrowFn, Assets(ART.arrow)),
  Prefab(BOW.quiver.name, QuiverFn, Assets(ART.quiver)),
  Prefab(BOW.shot.name, ShotFn, Assets(ART.shot), { "impact" })
