local MakePlayerCharacter = require "prefabs/player_common"
local Lines = require "awesome_isla_lines/lines"

local assets = {
  Asset("SCRIPT", "scripts/prefabs/player_common.lua"),
}

-- How often (seconds) Isla may quip after shrugging off a hit.
local BLOCKED_QUIP_COOLDOWN = 8

-- Stats and starting inventory are defined in TUNING in modmain.lua, so the
-- lobby's character select screen can show them too.
local start_inv = {}
for k, v in pairs(TUNING.GAMEMODE_STARTING_ITEMS) do
  start_inv[string.lower(k)] = v.AWESOME_ISLA
end
local start_prefabs = FlattenTree(start_inv, true)

-- Everything she can spawn: her starting items plus her glow.
local prefabs = FlattenTree(start_inv, true)
table.insert(prefabs, "awesome_isla_light")

-- Her glow: about as bright and warm as a hand-held torch, so she always has her own
-- little light at night and Charlie never gets a chance.
local GLOW_RADIUS = 2.5
local GLOW_FALLOFF = 0.6
local GLOW_INTENSITY = 0.75
local GLOW_COLOUR = { 255 / 255, 214 / 255, 150 / 255 }

-- Never starves: hunger does not drain, and anything that lowers it
-- (spoiled or negative-hunger food) is topped straight back up.
local function KeepFull(inst)
  local hunger = inst.components.hunger
  if hunger ~= nil and hunger:GetPercent() < 1 then
    hunger:SetPercent(1)
  end
end

-- Never loses her mind: passive drains (night, darkness, monster auras) are switched
-- off, and any instant loss (monster meat, scary events, ...) is topped straight back
-- up, so shadow creatures never come for her. Lunacy mode (the lunar island and
-- Lunar Grotto) is left alone, because "full" there means full enlightenment, which
-- attracts gestalts instead.
local function IsSanityLeftAlone(inst)
  return inst:HasTag("playerghost") or inst.components.sanity:IsLunacyMode() or inst._isla_refilling
end

local function CanRefillSanity(inst)
  return inst.components.sanity ~= nil and not IsSanityLeftAlone(inst)
end

-- GetPercent can stay at zero under induced insanity, so measure against the cap.
local function MissingSanity(sanity)
  return sanity:GetMaxWithPenalty() - sanity.current
end

-- DoDelta fires sanitydelta again (even at the penalty cap), so guard against
-- refilling from inside the refill.
local function RefillSanity(inst, amount)
  inst._isla_refilling = true
  inst.components.sanity:DoDelta(amount, false)
  inst._isla_refilling = nil
end

local function TopUpSanity(inst)
  local missing = MissingSanity(inst.components.sanity)
  if missing > 0 then
    RefillSanity(inst, missing)
  end
end

local function KeepSane(inst)
  if CanRefillSanity(inst) then
    TopUpSanity(inst)
  end
end

local function UpdateSanityMode(inst)
  local sanity = inst.components.sanity
  local immune = not sanity:IsLunacyMode()
  sanity:SetNegativeAuraImmunity(immune, "awesome_isla")
  sanity:SetLightDrainImmune(immune, "awesome_isla")
end

-- Enemies can't hurt her: any health loss caused by another entity
-- (monsters, other players, traps) or by Charlie in the dark is ignored.
-- Healing still works.
local function IsFromSomeoneElse(inst, cause, afflicter)
  return cause == "darkness" or (afflicter ~= nil and afflicter ~= inst)
end

local function IsBlockedDamage(inst, amount, cause, afflicter)
  return amount < 0 and IsFromSomeoneElse(inst, cause, afflicter)
end

-- Whatever redirect the health component had before hers (if any) still gets its say.
local function OldRedirect(inst, ...)
  local old = inst._awesome_isla_old_redirect
  return old ~= nil and old(inst, ...) or false
end

local function BlockEnemyDamage(inst, amount, overtime, cause, ignore_invincible, afflicter, ignore_absorb)
  return IsBlockedDamage(inst, amount, cause, afflicter)
    or OldRedirect(inst, amount, overtime, cause, ignore_invincible, afflicter, ignore_absorb)
end

local function QuipCooledDown(inst, now)
  local last = inst._awesome_isla_last_quip
  return last == nil or now - last >= BLOCKED_QUIP_COOLDOWN
end

local function ReadyToQuip(inst, now)
  return Lines.CanTalk(inst) and QuipCooledDown(inst, now)
end

local function Quip(inst, line, now)
  if line ~= nil then
    inst._awesome_isla_last_quip = now
    inst.components.talker:Say(line)
  end
end

local function OnAttacked(inst)
  local now = GetTime()
  if ReadyToQuip(inst, now) then
    Quip(inst, Lines.Random(Lines.Get("AWESOME_ISLA", "ANNOUNCE_ISLA_BLOCKED")), now)
  end
end

-- She glows while alive. (Ghosts already have their own light.)
local function StartGlow(inst)
  if inst._awesome_isla_light == nil or not inst._awesome_isla_light:IsValid() then
    inst._awesome_isla_light = SpawnPrefab("awesome_isla_light")
    inst:AddChild(inst._awesome_isla_light)
  end
end

local function StopGlow(inst)
  if inst._awesome_isla_light ~= nil then
    if inst._awesome_isla_light:IsValid() then
      inst._awesome_isla_light:Remove()
    end
    inst._awesome_isla_light = nil
  end
end

-- When the character is revived from a ghost
local function onbecamehuman(inst)
  inst.components.locomotor:SetExternalSpeedMultiplier(inst, "awesome_isla_speed_mod", 1)
  KeepFull(inst)
  KeepSane(inst)
  StartGlow(inst)
end

local function onbecameghost(inst)
  inst.components.locomotor:RemoveExternalSpeedMultiplier(inst, "awesome_isla_speed_mod")
  StopGlow(inst)
end

-- When loading or spawning the character
local function onload(inst)
  if inst:HasTag("playerghost") then
    onbecameghost(inst)
  else
    onbecamehuman(inst)
  end
end

-- This initializes for both the server and client. Tags can be added here.
local common_postinit = function(inst)
  inst.MiniMapEntity:SetIcon("awesome_isla.tex")
  inst:AddTag("awesome_isla")
end

-- This initializes for the server only. Components are added here.
local master_postinit = function(inst)
  inst.starting_inventory = start_inv[TheNet:GetServerGameMode()] or start_inv.default

  -- Choose which sounds this character will play
  inst.soundsname = "wendy"

  -- Stats
  inst.components.health:SetMaxHealth(TUNING.AWESOME_ISLA_HEALTH)
  inst.components.hunger:SetMax(TUNING.AWESOME_ISLA_HUNGER)
  inst.components.sanity:SetMax(TUNING.AWESOME_ISLA_SANITY)

  -- Never starves
  inst.components.hunger:SetRate(0)
  if inst.components.hunger.burnratemodifiers ~= nil then
    inst.components.hunger.burnratemodifiers:SetModifier(inst, 0, "awesome_isla_never_hungry")
  end
  inst:ListenForEvent("hungerdelta", KeepFull)

  -- No sanity drain
  UpdateSanityMode(inst)
  inst:ListenForEvent("sanitymodechanged", UpdateSanityMode)
  inst:ListenForEvent("sanitydelta", KeepSane)

  -- No damage from enemies
  inst._awesome_isla_old_redirect = inst.components.health.redirect
  inst.components.health.redirect = BlockEnemyDamage
  inst:ListenForEvent("attacked", OnAttacked)

  inst:ListenForEvent("ms_respawnedfromghost", onbecamehuman)
  inst:ListenForEvent("ms_becameghost", onbecameghost)
  inst.OnLoad = onload
  inst.OnNewSpawn = onload
end

-- The light she carries around: a tiny networked entity with no art, parented to her,
-- so every player sees the glow.
local function lightfn()
  local inst = CreateEntity()

  inst.entity:AddTransform()
  inst.entity:AddLight()
  inst.entity:AddNetwork()

  inst:AddTag("FX")
  inst:AddTag("NOCLICK")

  inst.Light:SetRadius(GLOW_RADIUS)
  inst.Light:SetFalloff(GLOW_FALLOFF)
  inst.Light:SetIntensity(GLOW_INTENSITY)
  inst.Light:SetColour(unpack(GLOW_COLOUR))
  inst.Light:Enable(true)

  inst.entity:SetPristine()
  if not TheWorld.ismastersim then
    return inst
  end

  inst.persists = false
  return inst
end

return MakePlayerCharacter("awesome_isla", prefabs, assets, common_postinit, master_postinit, start_prefabs),
  Prefab("awesome_isla_light", lightfn)
