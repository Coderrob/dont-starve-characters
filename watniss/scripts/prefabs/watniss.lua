local MakePlayerCharacter = require "prefabs/player_common"

local assets = {
  Asset("SCRIPT", "scripts/prefabs/player_common.lua"),
}

-- Stats and starting inventory are defined in TUNING in modmain.lua, so the
-- lobby's character select screen can show them too.
local start_inv = {}
for mode, items in pairs(TUNING.GAMEMODE_STARTING_ITEMS) do
  start_inv[string.lower(mode)] = items.WATNISS
end
local prefabs = FlattenTree(start_inv, true)

-- How fast Watniss walks: 1 is normal, 1.25 is a quarter faster, 0.9 a bit slower.
local WALK_SPEED = 1.05

-- When the character is revived from a ghost
local function onbecamehuman(inst)
  inst.components.locomotor:SetExternalSpeedMultiplier(inst, "watniss_speed_mod", WALK_SPEED)
end

local function onbecameghost(inst)
  inst.components.locomotor:RemoveExternalSpeedMultiplier(inst, "watniss_speed_mod")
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
  inst.MiniMapEntity:SetIcon("watniss.tex")
  inst:AddTag("watniss")
end

-- This initializes for the server only. Components are added here.
local master_postinit = function(inst)
  inst.starting_inventory = start_inv[TheNet:GetServerGameMode()] or start_inv.default

  -- Choose which sounds this character will play
  inst.soundsname = "willow"

  -- Stats
  inst.components.health:SetMaxHealth(TUNING.WATNISS_HEALTH)
  inst.components.hunger:SetMax(TUNING.WATNISS_HUNGER)
  inst.components.sanity:SetMax(TUNING.WATNISS_SANITY)

  -- Powers go here. See docs/3-write-the-code.md for some to try.

  inst:ListenForEvent("ms_respawnedfromghost", onbecamehuman)
  inst:ListenForEvent("ms_becameghost", onbecameghost)
  inst.OnLoad = onload
  inst.OnNewSpawn = onload
end

return MakePlayerCharacter("watniss", prefabs, assets, common_postinit, master_postinit, prefabs)
