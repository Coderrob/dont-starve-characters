-- At night {{name}} needs company: with no other living player within {{radius}} (4 is
-- about one tile), {{name}} loses {{points}} extra sanity a minute. With company, or by
-- day and at dusk, nothing extra. Night is the world's clock, in caves too.
-- Change it with: dst add perk {{id}} needs_company --set points=8 --set radius=16
do
    local G = GLOBAL
    local DRAIN = {{points}} / 60
    local RADIUS_SQ = {{radius}} * {{radius}}
    local KEY = "{{id}}_perk_needs_company"

    -- Another living player (not a ghost) close by. A friend asleep in a tent is hidden
    -- but still counts, so this doesn't use the game's IsAnyOtherPlayerNearInst.
    local function IsCompany(inst, other)
        return other ~= inst and not G.IsEntityDeadOrGhost(other) and inst:GetDistanceSqToInst(other) < RADIUS_SQ
    end

    local function HasCompany(inst)
        for _, other in ipairs(G.AllPlayers) do
            if IsCompany(inst, other) then
                return true
            end
        end
        return false
    end

    local function IsLonely(inst)
        return G.TheWorld.state.isnight and not HasCompany(inst)
    end

    -- Checked every second: a short walk over the player list.
    local function CheckCompany(inst)
        local drain = IsLonely(inst) and DRAIN or 0
        inst.components.sanity.externalmodifiers:SetModifier(inst, 0 - drain, KEY)
    end

    AddPrefabPostInit("{{id}}", function(inst)
        if G.TheWorld.ismastersim then
            inst:DoPeriodicTask(1, CheckCompany, math.random())
        end
    end)
end
