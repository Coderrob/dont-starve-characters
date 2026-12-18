-- {{name}} calms creatures down: every {{period}} seconds, each creature within {{radius}}
-- of {{name}} (4 is about one tile) that is fighting a player who is also within
-- {{radius}} of {{name}} ({{name}} too) has a {{chance}} chance (1 is always) to stop.
-- A calmed creature leaves that player alone for {{calm}} seconds, unless the player
-- hits it, which ends the calm at once. Bosses (like Deerclops or the Spider Queen)
-- never calm down, and a ghost calms nobody.
-- Change it with: dst add perk {{id}} calming_presence --set chance=0.5 --set calm=10
do
    local G = GLOBAL
    local RADIUS, PERIOD, CHANCE, CALM = {{radius}}, {{period}}, {{chance}}, {{calm}}
    local RADIUS_SQ = RADIUS * RADIUS
    local CALMS = "perk_calming_presence_{{id}}"
    local MUST = { "_combat" }
    local CANT = {
        "player", "playerghost", "epic", "wall", "structure", "INLIMBO", "FX", "NOCLICK", "DECOR",
    }

    -- The calm adds the player to the game's own "don't fight this one" list on the creature's
    -- combat component. This perk keeps its own note of each calm it started (with the
    -- timer that ends it), so it only ever takes away what it added.
    local function StopCalm(creature, player)
        creature[CALMS][player] = nil
        local combat = creature.components.combat
        if combat ~= nil then
            combat:RemoveShouldAvoidAggro(player)
        end
    end

    local function AttackerOf(data)
        return data ~= nil and data.attacker or nil
    end

    local function CalmTimer(creature, attacker)
        return attacker ~= nil and creature[CALMS][attacker] or nil
    end

    -- Hit while calm: the calm toward that attacker ends and the creature fights back.
    local function OnAttacked(creature, data)
        local attacker = AttackerOf(data)
        local timer = CalmTimer(creature, attacker)
        if timer ~= nil then
            timer:Cancel()
            StopCalm(creature, attacker)
            creature.components.combat:SetTarget(attacker)
        end
    end

    local function CalmsOf(creature)
        if creature[CALMS] == nil then
            creature[CALMS] = {}
            creature:ListenForEvent("attacked", OnAttacked)
        end
        return creature[CALMS]
    end

    -- Calming again restarts the timer. The timer lives on the creature, so it goes away
    -- with it.
    local function Calm(creature, player)
        local calms = CalmsOf(creature)
        local combat = creature.components.combat
        if calms[player] ~= nil then
            calms[player]:Cancel()
        else
            combat:SetShouldAvoidAggro(player)
        end
        combat:DropTarget()
        calms[player] = creature:DoTaskInTime(CALM, StopCalm, player)
    end

    local function IsNearPlayer(inst, target)
        return target ~= nil and target.isplayer and target:GetDistanceSqToInst(inst) < RADIUS_SQ
    end

    -- Everything with the "_combat" tag has a combat component on the server.
    local function Soothe(inst, creature)
        local target = creature.components.combat.target
        if IsNearPlayer(inst, target) and math.random() < CHANCE then
            Calm(creature, target)
        end
    end

    local function CalmNearby(inst)
        if G.IsEntityDeadOrGhost(inst) then
            return
        end
        local x, y, z = inst.Transform:GetWorldPosition()
        for _, creature in ipairs(G.TheSim:FindEntities(x, y, z, RADIUS, MUST, CANT)) do
            Soothe(inst, creature)
        end
    end

    AddPrefabPostInit("{{id}}", function(inst)
        if G.TheWorld.ismastersim then
            inst:DoPeriodicTask(PERIOD, CalmNearby, math.random() * PERIOD)
        end
    end)
end
