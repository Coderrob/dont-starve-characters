-- {{name}} can calm angry beefalo: every {{period}} seconds, each beefalo within {{radius}}
-- of {{name}} (4 is about one tile) that is fighting a player, or fighting anything while
-- in heat (mating season), stops and leaves that target alone for {{calm}} seconds.
-- Hitting a calmed beefalo ends the calm at once. {{name}} says ANNOUNCE_BEEFALO_CALMED
-- (at most once every 10 seconds). A tamed beefalo fighting a monster is left to it, and
-- a ghost calms nobody.
-- Change it with: dst add perk {{id}} beefalo_whisperer --set radius=14 --set calm=20
-- To change the line, set ANNOUNCE_BEEFALO_CALMED in scripts/speech_{{id}}.lua; the line
-- below only fills it in when the speech file leaves it out.
do
    local G = GLOBAL
    local Lines = G.require("{{id}}_lines/lines")
    local SPEECH, LINE = "{{ID}}", "ANNOUNCE_BEEFALO_CALMED"
    local RADIUS, PERIOD, CALM = {{radius}}, {{period}}, {{calm}}
    local SAY_GAP = 10
    local CALMS = "perk_beefalo_whisperer_{{id}}"
    local BEEFALO = { "beefalo" }
    local CANT = { "INLIMBO", "player" }

    local speech = G.STRINGS.CHARACTERS.{{ID}}
    if speech[LINE] == nil then
        speech[LINE] = { "There, there. Let it all out.", "Who's a big angry fluffball? You are." }
    end

    -- The calm adds the target to the game's own "don't fight this one" list on the beefalo's
    -- combat component. This perk keeps its own note of each calm it started (with the
    -- timer that ends it), so it only ever takes away what it added.
    local function StopCalm(beefalo, target)
        beefalo[CALMS][target] = nil
        local combat = beefalo.components.combat
        if combat ~= nil then
            combat:RemoveShouldAvoidAggro(target)
        end
    end

    local function AttackerOf(data)
        return data ~= nil and data.attacker or nil
    end

    local function CalmTimer(beefalo, attacker)
        return attacker ~= nil and beefalo[CALMS][attacker] or nil
    end

    -- Hit while calm: the calm toward that attacker ends and the beefalo fights back.
    local function OnAttacked(beefalo, data)
        local attacker = AttackerOf(data)
        local timer = CalmTimer(beefalo, attacker)
        if timer ~= nil then
            timer:Cancel()
            StopCalm(beefalo, attacker)
            beefalo.components.combat:SetTarget(attacker)
        end
    end

    local function CalmsOf(beefalo)
        if beefalo[CALMS] == nil then
            beefalo[CALMS] = {}
            beefalo:ListenForEvent("attacked", OnAttacked)
        end
        return beefalo[CALMS]
    end

    -- Calming again restarts the timer. The timer lives on the beefalo, so it goes away
    -- with it.
    local function Calm(beefalo, target)
        local calms = CalmsOf(beefalo)
        local combat = beefalo.components.combat
        if calms[target] ~= nil then
            calms[target]:Cancel()
        else
            combat:SetShouldAvoidAggro(target)
        end
        combat:DropTarget()
        calms[target] = beefalo:DoTaskInTime(CALM, StopCalm, target)
    end

    -- In heat, the whole herd is "in mood" (the beefalo prefab gives GetIsInMood).
    local function InHeat(beefalo)
        return beefalo.GetIsInMood ~= nil and beefalo:GetIsInMood()
    end

    local function IsAngry(beefalo, target)
        return target ~= nil and (target.isplayer or InHeat(beefalo))
    end

    local function TargetOf(beefalo)
        local combat = beefalo.components.combat
        return combat ~= nil and combat.target or nil
    end

    -- Returns whether this beefalo was calmed.
    local function Whisper(beefalo)
        local target = TargetOf(beefalo)
        if IsAngry(beefalo, target) then
            Calm(beefalo, target)
            return true
        end
        return false
    end

    local function HasntSpokenLately(inst, now)
        local said = inst.perk_beefalo_said
        return said == nil or now >= said + SAY_GAP
    end

    local function Soothe(inst, calmed)
        local now = G.GetTime()
        if calmed and HasntSpokenLately(inst, now) then
            inst.perk_beefalo_said = now
            Lines.Say(inst, SPEECH, LINE)
        end
    end

    local function CalmBeefalo(inst)
        local calmed = false
        local x, y, z = inst.Transform:GetWorldPosition()
        for _, beefalo in ipairs(G.TheSim:FindEntities(x, y, z, RADIUS, BEEFALO, CANT)) do
            calmed = Whisper(beefalo) or calmed
        end
        return calmed
    end

    local function WhisperNearby(inst)
        if not G.IsEntityDeadOrGhost(inst) then
            Soothe(inst, CalmBeefalo(inst))
        end
    end

    AddPrefabPostInit("{{id}}", function(inst)
        if G.TheWorld.ismastersim then
            inst:DoPeriodicTask(PERIOD, WhisperNearby, math.random() * PERIOD)
        end
    end)
end
