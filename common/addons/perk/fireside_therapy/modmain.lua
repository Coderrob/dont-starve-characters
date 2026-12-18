-- At night, when {{name}} stands within {{fire_distance}} of a burning fire (a Campfire,
-- Fire Pit, Endothermic Fire, or anything else on fire), {{name}} holds a therapy session:
-- every living player within {{radius}} of {{name}} (4 is about one tile), {{name}}
-- included, gains {{points}} sanity a minute, and about every {{talk}} seconds {{name}}
-- says one of the ANNOUNCE_THERAPY_NOD lines. Night is the world's clock, in caves too.
-- Change it with: dst add perk {{id}} fireside_therapy --set points=15 --set radius=10
-- To change the lines, set ANNOUNCE_THERAPY_NOD in scripts/speech_{{id}}.lua; the lines
-- below only fill it in when the speech file leaves it out.
do
    local G = GLOBAL
    local Lines = G.require("{{id}}_lines/lines")
    local SPEECH, LINE = "{{ID}}", "ANNOUNCE_THERAPY_NOD"
    local RATE = {{points}} / 60
    local RADIUS_SQ = {{radius}} * {{radius}}
    local FIRE_DISTANCE = {{fire_distance}}
    local TALK_CHANCE = 1 / {{talk}}
    local KEY = "{{id}}_perk_fireside_therapy"
    -- Anything burning has the "fire" tag. A player on fire is no cozy campfire.
    local FIRE = { "fire" }
    local NOT_FIRE = { "INLIMBO", "player" }

    local speech = G.STRINGS.CHARACTERS.{{ID}}
    if speech[LINE] == nil then
        speech[LINE] = {
            "Uh, huh.",
            "Mm-hmm.",
            "And how does that make you feel?",
            "Go on...",
            "I hear you. I really do.",
            "Interesting. Very interesting.",
            "Let's unpack that.",
        }
    end

    local function FireNear(inst)
        local x, y, z = inst.Transform:GetWorldPosition()
        return #G.TheSim:FindEntities(x, y, z, FIRE_DISTANCE, FIRE, NOT_FIRE) > 0
    end

    local function InSession(inst)
        return G.TheWorld.state.isnight and Lines.IsAlive(inst) and FireNear(inst)
    end

    local function IsPatient(inst, player)
        return Lines.IsAlive(player) and player:GetDistanceSqToInst(inst) < RADIUS_SQ
    end

    -- The gain is kept on each player as a modifier from {{name}}, so it stops as soon as
    -- a session ends or the player walks away, and goes if {{name}} leaves the game.
    local function GainFor(inst, player, rate)
        return IsPatient(inst, player) and rate or 0
    end

    local function Treat(inst, player, rate)
        local sanity = player.components.sanity
        if sanity ~= nil then
            sanity.externalmodifiers:SetModifier(inst, GainFor(inst, player, rate), KEY)
        end
    end

    local function Nod(inst, rate)
        if rate > 0 and math.random() < TALK_CHANCE then
            Lines.Say(inst, SPEECH, LINE)
        end
    end

    -- Checked every second, for every player, so leaving the circle, a dying fire,
    -- daybreak or {{name}} turning into a ghost all end the gain.
    local function SessionRate(inst)
        return InSession(inst) and RATE or 0
    end

    local function Session(inst)
        local rate = SessionRate(inst)
        for _, player in ipairs(G.AllPlayers) do
            Treat(inst, player, rate)
        end
        Nod(inst, rate)
    end

    AddPrefabPostInit("{{id}}", function(inst)
        if G.TheWorld.ismastersim then
            inst:DoPeriodicTask(1, Session, math.random())
        end
    end)
end
