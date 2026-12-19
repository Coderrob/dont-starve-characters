-- Copied from common/lua/calm/calm.lua by `dst build` and `dst add`. Edit that file, not this copy.
-- Calming a creature down toward one target for a while.
-- A calm adds the target to the game's own "don't fight this one" list on the creature's
-- combat component (SetShouldAvoidAggro). A plain DropTarget isn't enough: the creature's
-- next retarget, within a second, would pick the same target again.
-- Each perk makes its own calmer with Calm.New, under its own KEY, and keeps its own note
-- of the calms it started (with the timer that ends each one), so it only ever takes away
-- what it added, even when two perks calm the same creature.

local Calm = {}

-- Ends the calm toward TARGET: the creature may fight it again.
local function Stop(creature, target, key)
  creature[key][target] = nil
  local combat = creature.components.combat
  if combat ~= nil then
    combat:RemoveShouldAvoidAggro(target)
  end
end

local function AttackerOf(data)
  return data ~= nil and data.attacker or nil
end

local function TimerFor(creature, key, attacker)
  return attacker ~= nil and creature[key][attacker] or nil
end

-- Hit while calm: the calm toward that attacker ends and the creature fights back.
local function OnAttackedFor(key)
  return function(creature, data)
    local attacker = AttackerOf(data)
    local timer = TimerFor(creature, key, attacker)
    if timer ~= nil then
      timer:Cancel()
      Stop(creature, attacker, key)
      creature.components.combat:SetTarget(attacker)
    end
  end
end

local function CalmsOf(creature, key, on_attacked)
  if creature[key] == nil then
    creature[key] = {}
    creature:ListenForEvent("attacked", on_attacked)
  end
  return creature[key]
end

-- Returns a function (creature, target) that calms CREATURE toward TARGET for SECONDS.
-- Calming again restarts the time. The timer lives on the creature, so it goes away with
-- it. KEY names this calmer's note on each creature: make it unique to the perk and mod.
function Calm.New(key, seconds)
  local on_attacked = OnAttackedFor(key)
  return function(creature, target)
    local calms = CalmsOf(creature, key, on_attacked)
    local combat = creature.components.combat
    if calms[target] ~= nil then
      calms[target]:Cancel()
    else
      combat:SetShouldAvoidAggro(target)
    end
    combat:DropTarget()
    calms[target] = creature:DoTaskInTime(seconds, Stop, target, key)
  end
end

return Calm
