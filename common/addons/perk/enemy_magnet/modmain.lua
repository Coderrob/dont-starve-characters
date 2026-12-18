-- Creatures can't leave {{name}} alone: every {{period}} seconds, any creature within
-- {{radius}} (4 is about one tile) that can fight and isn't already fighting something
-- turns on {{name}}. Players, structures and walls never do, and neither do players'
-- followers, pets and companions (Chester, Glommer, Abigail, tamed beefalo, Bernie...).
-- Creatures that can't target {{name}} right now (a ghost, hidden, or tagged notarget)
-- leave {{name}} alone too.
-- Change it with: dst add perk {{id}} enemy_magnet --set radius=12 --set period=1
do
    local G = GLOBAL
    local RADIUS, PERIOD = {{radius}}, {{period}}
    local MUST = { "_combat" }
    local CANT = {
        "player", "playerghost", "companion", "abigail", "player_aligned", "domesticated",
        "wall", "structure", "INLIMBO", "FX", "NOCLICK", "DECOR", "notarget",
    }

    local function LeaderOf(creature)
        local follower = creature.components.follower
        return follower ~= nil and follower:GetLeader() or nil
    end

    -- A player, or a player's item (Chester's Eye Bone, a Beefalo Bell...).
    local function IsPlayers(leader)
        return leader ~= nil and (leader.isplayer or leader.components.inventoryitem ~= nil)
    end

    local function IsDead(creature)
        local health = creature.components.health
        return health ~= nil and health:IsDead()
    end

    local function IsFree(creature)
        return not (IsDead(creature) or IsPlayers(LeaderOf(creature)))
    end

    -- Everything with the "_combat" tag has a combat component on the server.
    -- SuggestTarget does nothing to a creature that already has a target.
    local function Lure(creature, inst)
        if IsFree(creature) and creature.components.combat:CanTarget(inst) then
            creature.components.combat:SuggestTarget(inst)
        end
    end

    local function Attract(inst)
        local x, y, z = inst.Transform:GetWorldPosition()
        for _, creature in ipairs(G.TheSim:FindEntities(x, y, z, RADIUS, MUST, CANT)) do
            Lure(creature, inst)
        end
    end

    AddPrefabPostInit("{{id}}", function(inst)
        if G.TheWorld.ismastersim then
            inst:DoPeriodicTask(PERIOD, Attract, math.random() * PERIOD)
        end
    end)
end
