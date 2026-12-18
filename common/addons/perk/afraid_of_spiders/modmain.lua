-- {{name}} is afraid of spiders: while any spider (a Spider, Spider Warrior, Cave Spider,
-- Spider Queen...) or a spider den is within {{radius}} (4 is about one tile), {{name}}
-- loses {{points}} sanity a minute, and says ANNOUNCE_SPIDER_FEAR when one first comes
-- close. Dead spiders don't count, and a ghost isn't scared.
-- Change it with: dst add perk {{id}} afraid_of_spiders --set points=30 --set radius=10
-- To change the line, set ANNOUNCE_SPIDER_FEAR in scripts/speech_{{id}}.lua; the line
-- below only fills it in when the speech file leaves it out.
do
    local G = GLOBAL
    local Lines = G.require("{{id}}_lines/lines")
    local SPEECH, LINE = "{{ID}}", "ANNOUNCE_SPIDER_FEAR"
    local DRAIN = {{points}} / 60
    local RADIUS = {{radius}}
    local KEY = "{{id}}_perk_afraid_of_spiders"
    local SPIDERS = { "spider", "spiderden" }
    local CANT = { "INLIMBO" }

    local speech = G.STRINGS.CHARACTERS.{{ID}}
    if speech[LINE] == nil then
        speech[LINE] = { "Eight legs! Why does it need EIGHT legs?", "Nope. Nope, nope, nope." }
    end

    -- A living spider or den close by (a den has no "dead", so it always counts).
    local function SpiderNear(inst)
        local x, y, z = inst.Transform:GetWorldPosition()
        for _, spider in ipairs(G.TheSim:FindEntities(x, y, z, RADIUS, nil, CANT, SPIDERS)) do
            if not G.IsEntityDead(spider) then
                return true
            end
        end
        return false
    end

    local function IsScared(inst)
        return Lines.IsAlive(inst) and SpiderNear(inst)
    end

    -- Says the line only when the first spider comes close, not every second.
    local function Shriek(inst, scared)
        if scared and not inst.perk_spiders_scared then
            Lines.Say(inst, SPEECH, LINE)
        end
        inst.perk_spiders_scared = scared
    end

    -- Checked every second. A modifier of 0 takes the drain away.
    local function CheckSpiders(inst)
        local scared = IsScared(inst)
        local drain = scared and DRAIN or 0
        inst.components.sanity.externalmodifiers:SetModifier(inst, 0 - drain, KEY)
        Shriek(inst, scared)
    end

    AddPrefabPostInit("{{id}}", function(inst)
        if G.TheWorld.ismastersim then
            inst:DoPeriodicTask(1, CheckSpiders, math.random())
        end
    end)
end
