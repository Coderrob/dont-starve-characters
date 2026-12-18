-- {{name}} gives farm crops therapy. Every second, each crop within {{radius}} of {{name}}
-- (4 is about one tile) that wants tending gets tended, just like talking to it: the crop
-- is happy (less stress, so a better harvest), and the rest of its current growth stage
-- goes {{speed}} times as fast. Crops want tending once per stage, so {{name}} only has
-- to drop by now and then. Ripe and rotten crops, weeds and burning crops are left alone,
-- so nothing rots sooner. {{name}} says ANNOUNCE_PLANT_THERAPY while tending.
-- Each ripe crop {{name}} harvests has a {{bonus_chance}} chance (1 is always) of a second
-- one, when {{name}} says ANNOUNCE_BONUS_HARVEST. Giant crops and rotten ones don't.
-- Change it with: dst add perk {{id}} plant_therapy --set speed=2 --set bonus_chance=0.3
-- To change the lines, set them in scripts/speech_{{id}}.lua; the lines below only fill
-- them in when the speech file leaves them out.
do
    local G = GLOBAL
    local Lines = G.require("{{id}}_lines/lines")
    local SPEECH, TEND, BONUS = "{{ID}}", "ANNOUNCE_PLANT_THERAPY", "ANNOUNCE_BONUS_HARVEST"
    local RADIUS, SPEED, BONUS_CHANCE = {{radius}}, {{speed}}, {{bonus_chance}}
    -- The game gives a crop this tag only while it wants tending.
    local TENDABLE = { "tendable_farmplant" }
    local CANT = { "INLIMBO", "fire" }
    local SAY_GAP = 10

    local speech = G.STRINGS.CHARACTERS.{{ID}}
    if speech[TEND] == nil then
        speech[TEND] = {
            "And how does that make you feel, little sprout?",
            "You're growing so much. I'm proud of you.",
        }
    end
    if speech[BONUS] == nil then
        speech[BONUS] = { "All that therapy paid off!", "Look at you, overachiever." }
    end

    -- Seconds left in the crop's growth stage: paused at night, or counting down.
    local function TimeLeft(growable)
        if growable.pausedremaining ~= nil then
            return growable.pausedremaining
        elseif growable.targettime ~= nil then
            return growable.targettime - G.GetTime()
        end
        return 0
    end

    -- Takes time off the stage so it ends {{speed}} times sooner.
    local function Hurry(crop)
        local growable = crop.components.growable
        if growable ~= nil then
            local left = math.max(0, TimeLeft(growable))
            growable:ExtendGrowTime(left / SPEED - left)
        end
    end

    -- Only real crops (they have a plant_def), not weeds. TendTo says whether it worked,
    -- so a crop someone else already talked to this stage isn't hurried twice.
    local function IsCrop(crop)
        return crop.plant_def ~= nil and crop.components.farmplanttendable ~= nil
    end

    local function Tend(inst, crop)
        if IsCrop(crop) and crop.components.farmplanttendable:TendTo(inst) then
            Hurry(crop)
            return true
        end
        return false
    end

    local function TendNearby(inst)
        local tended = false
        local x, y, z = inst.Transform:GetWorldPosition()
        for _, crop in ipairs(G.TheSim:FindEntities(x, y, z, RADIUS, TENDABLE, CANT)) do
            tended = Tend(inst, crop) or tended
        end
        return tended
    end

    local function HasntSpokenLately(inst, now)
        local said = inst.perk_plant_therapy_said
        return said == nil or now >= said + SAY_GAP
    end

    -- Talks while tending, at most once every 10 seconds.
    local function Chat(inst)
        local now = G.GetTime()
        if HasntSpokenLately(inst, now) then
            inst.perk_plant_therapy_said = now
            Lines.Say(inst, SPEECH, TEND)
        end
    end

    local function Therapy(inst)
        if Lines.IsAlive(inst) and TendNearby(inst) then
            Chat(inst)
        end
    end

    -- Whether the harvest holds the crop's normal product (so not spoiled food, and not
    -- the giant version).
    local function HasProduct(loot, product)
        for _, item in ipairs(loot) do
            if item.prefab == product then
                return true
            end
        end
        return false
    end

    -- A farm crop's harvest comes as a list; other plants (berry bushes...) are skipped.
    local function CropDef(data)
        return data.object ~= nil and data.object.plant_def or nil
    end

    local function CropProduct(data)
        local def = CropDef(data)
        return def ~= nil and def.product or nil
    end

    local function IsRipeCrop(data, product)
        return product ~= nil and type(data.loot) == "table" and HasProduct(data.loot, product)
    end

    local function GiveBonus(inst, data, product)
        local bonus = G.SpawnPrefab(product)
        if bonus ~= nil then
            inst.components.inventory:GiveItem(bonus, nil, data.object:GetPosition())
            Lines.Say(inst, SPEECH, BONUS)
        end
    end

    local function OnPick(inst, data)
        local product = CropProduct(data)
        if IsRipeCrop(data, product) and math.random() < BONUS_CHANCE then
            GiveBonus(inst, data, product)
        end
    end

    AddPrefabPostInit("{{id}}", function(inst)
        if G.TheWorld.ismastersim then
            inst:DoPeriodicTask(1, Therapy, math.random())
            inst:ListenForEvent("picksomething", OnPick)
        end
    end)
end
