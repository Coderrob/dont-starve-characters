-- {{name}} is a better, faster angler at ponds: while {{name}} holds a Fishing Rod, fish
-- bite after {{wait}} times the normal wait (0.5 is twice as fast), and each fish caught
-- has a {{bonus_chance}} chance (0.5 is half the time, 1 is always) of bringing a second
-- one, when {{name}} says ANNOUNCE_BONUS_FISH.
-- Ocean fishing (Sea Fishing Rod) is unchanged.
-- Change it with: dst add perk {{id}} fishing --set wait=0.25 --set bonus_chance=0.5
-- To change the line, set ANNOUNCE_BONUS_FISH in scripts/speech_{{id}}.lua; the line
-- below only fills it in when the speech file leaves it out.
do
    local G = GLOBAL
    local Lines = G.require("{{id}}_lines/lines")
    local SPEECH, KEY = "{{ID}}", "ANNOUNCE_BONUS_FISH"
    local WAIT, BONUS_CHANCE = {{wait}}, {{bonus_chance}}

    local speech = G.STRINGS.CHARACTERS.{{ID}}
    if speech[KEY] == nil then
        speech[KEY] = { "Two for one!", "Another one! They like me." }
    end

    -- The rod's own wait times (in seconds, before a nibble) are kept on the rod, so
    -- equipping it again never shortens them twice, and unequipping puts them back.
    local function Quicken(rod)
        local fishing = rod.components.fishingrod
        rod.perk_fishing_wait = { fishing.minwaittime, fishing.maxwaittime }
        fishing:SetWaitTimes(fishing.minwaittime * WAIT, fishing.maxwaittime * WAIT)
    end

    local function Restore(rod)
        local wait = rod.perk_fishing_wait
        rod.perk_fishing_wait = nil
        rod.components.fishingrod:SetWaitTimes(wait[1], wait[2])
    end

    local function OnEquip(_, data)
        local rod = data.item
        if rod.components.fishingrod ~= nil and rod.perk_fishing_wait == nil then
            Quicken(rod)
        end
    end

    local function OnUnequip(_, data)
        local rod = data.item
        if rod ~= nil and rod.perk_fishing_wait ~= nil then
            Restore(rod)
        end
    end

    -- A second fish of the same kind, landing beside the first.
    local function BonusFish(inst, fish)
        local bonus = G.SpawnPrefab(fish.prefab)
        bonus.Transform:SetPosition(fish.Transform:GetWorldPosition())
        if bonus.components.weighable ~= nil then
            bonus.components.weighable:SetPlayerAsOwner(inst)
        end
        Lines.Say(inst, SPEECH, KEY)
    end

    -- Only real fish: not the Wet Pouch an oasis sometimes gives instead.
    local function OnCatch(inst, data)
        if data.fish:HasTag("fish") and math.random() < BONUS_CHANCE then
            BonusFish(inst, data.fish)
        end
    end

    AddPrefabPostInit("{{id}}", function(inst)
        if G.TheWorld.ismastersim then
            inst:ListenForEvent("equip", OnEquip)
            inst:ListenForEvent("unequip", OnUnequip)
            inst:ListenForEvent("fishingcollect", OnCatch)
        end
    end)
end
