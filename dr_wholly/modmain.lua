-- Dr Wholly Mod Main File
-- Registers prefabs, assets, and character information

PrefabFiles = {
    "dr_wholly",
    "dr_wholly_none",
}

Assets = {
    -- Saveslot portraits
    Asset("IMAGE", "images/saveslot_portraits/dr_wholly.tex"),
    Asset("ATLAS", "images/saveslot_portraits/dr_wholly.xml"),

    -- Select screen portraits
    Asset("IMAGE", "images/selectscreen_portraits/dr_wholly.tex"),
    Asset("ATLAS", "images/selectscreen_portraits/dr_wholly.xml"),

    Asset("IMAGE", "images/selectscreen_portraits/dr_wholly_silho.tex"),
    Asset("ATLAS", "images/selectscreen_portraits/dr_wholly_silho.xml"),

    -- Big portrait, and the oval portrait of the base skin (wardrobe / skins screens)
    Asset("IMAGE", "bigportraits/dr_wholly.tex"),
    Asset("ATLAS", "bigportraits/dr_wholly.xml"),

    Asset("IMAGE", "bigportraits/dr_wholly_none.tex"),
    Asset("ATLAS", "bigportraits/dr_wholly_none.xml"),

    -- Map icon
    Asset("IMAGE", "images/map_icons/dr_wholly.tex"),
    Asset("ATLAS", "images/map_icons/dr_wholly.xml"),

    -- Avatar icons
    Asset("IMAGE", "images/avatars/avatar_dr_wholly.tex"),
    Asset("ATLAS", "images/avatars/avatar_dr_wholly.xml"),

    Asset("IMAGE", "images/avatars/avatar_ghost_dr_wholly.tex"),
    Asset("ATLAS", "images/avatars/avatar_ghost_dr_wholly.xml"),

    Asset("IMAGE", "images/avatars/self_inspect_dr_wholly.tex"),
    Asset("ATLAS", "images/avatars/self_inspect_dr_wholly.xml"),

    -- Name plates
    Asset("IMAGE", "images/names_dr_wholly.tex"),
    Asset("ATLAS", "images/names_dr_wholly.xml"),

    Asset("IMAGE", "images/names_gold_dr_wholly.tex"),
    Asset("ATLAS", "images/names_gold_dr_wholly.xml"),
}

AddMinimapAtlas("images/map_icons/dr_wholly.xml")

local require = GLOBAL.require
local STRINGS = GLOBAL.STRINGS
local TUNING = GLOBAL.TUNING

-- Stats and starting inventory. Defined here (not in the prefab) so the lobby's
-- character select screen can show them. Wilson has 150 health, 150 hunger and 200 sanity.
TUNING.DR_WHOLLY_HEALTH = 150
TUNING.DR_WHOLLY_HUNGER = 150
TUNING.DR_WHOLLY_SANITY = 200

TUNING.GAMEMODE_STARTING_ITEMS.DEFAULT.DR_WHOLLY = {
    "torch",
}

-- Character select screen information
STRINGS.CHARACTER_TITLES.dr_wholly = "The Good Listener"
STRINGS.CHARACTER_NAMES.dr_wholly = "Dr Wholly"
STRINGS.CHARACTER_DESCRIPTIONS.dr_wholly = "*Fireside therapy: nearby friends regain sanity at night\n*Calms angry creatures and raging beefalo\n*Talks plants into growing faster\n*Terrified of spiders"
STRINGS.CHARACTER_QUOTES.dr_wholly = "\"And how does that make you feel?\""
STRINGS.CHARACTER_SURVIVABILITY.dr_wholly = "Grim"

-- Character info panel (lobby "about me" and bio entries)
STRINGS.CHARACTER_ABOUTME.dr_wholly = "Dr Wholly came to the Constant for a quiet retreat and stayed for the clients. She listens, she nods, she says \"uh, huh\" at exactly the right moments, and somehow everyone around her feels a little better. Except around spiders. Nobody feels better around spiders."
STRINGS.CHARACTER_BIOS.dr_wholly = {
    { title = "Favorite Color", desc = "Calming sage green" },
    { title = "Favorite Thing", desc = "A crackling fire and a good long talk" },
    { title = "Least Favorite Thing", desc = "Spiders. We don't need to discuss it." },
}

-- Speech: what Wholly says. Anything missing falls back to the game's default lines.
STRINGS.CHARACTERS.DR_WHOLLY = require "speech_dr_wholly"

-- In-game names
STRINGS.NAMES.DR_WHOLLY = "Wholly"
STRINGS.SKIN_NAMES.dr_wholly_none = "Dr Wholly"
STRINGS.SKIN_QUOTES.dr_wholly_none = "\"And how does that make you feel?\""
STRINGS.SKIN_DESCRIPTIONS.dr_wholly_none = "Her cardigan of professional calm."

-- Skin modes for character select
local skin_modes = {
    {
        type = "ghost_skin",
        anim_bank = "ghost",
        idle_anim = "idle",
        scale = 0.75,
        offset = { 0, -25 }
    },
}

AddModCharacter("dr_wholly", "FEMALE", skin_modes)

-- [dst add-on: perk fireside_therapy] Added by `dst add`. Don't edit this block: `dst remove perk dr_wholly fireside_therapy` takes it out.
-- At night, when Wholly stands within 6 of a burning fire (a Campfire,
-- Fire Pit, Endothermic Fire, or anything else on fire), Wholly holds a therapy session:
-- every living player within 8 of Wholly (4 is about one tile), Wholly
-- included, gains 10 sanity a minute, and about every 8 seconds Wholly
-- says one of the ANNOUNCE_THERAPY_NOD lines. Night is the world's clock, in caves too.
-- Change it with: dst add perk dr_wholly fireside_therapy --set points=15 --set radius=10
-- To change the lines, set ANNOUNCE_THERAPY_NOD in scripts/speech_dr_wholly.lua; the lines
-- below only fill it in when the speech file leaves it out.
do
    local G = GLOBAL
    local Lines = G.require("dr_wholly_lines/lines")
    local SPEECH, LINE = "DR_WHOLLY", "ANNOUNCE_THERAPY_NOD"
    local RATE = 10 / 60
    local RADIUS_SQ = 8 * 8
    local FIRE_DISTANCE = 6
    local TALK_CHANCE = 1 / 8
    local KEY = "dr_wholly_perk_fireside_therapy"
    -- Anything burning has the "fire" tag. A player on fire is no cozy campfire.
    local FIRE = { "fire" }
    local NOT_FIRE = { "INLIMBO", "player" }

    local speech = G.STRINGS.CHARACTERS.DR_WHOLLY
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

    -- The gain is kept on each player as a modifier from Wholly, so it stops as soon as
    -- a session ends or the player walks away, and goes if Wholly leaves the game.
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
    -- daybreak or Wholly turning into a ghost all end the gain.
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

    AddPrefabPostInit("dr_wholly", function(inst)
        if G.TheWorld.ismastersim then
            inst:DoPeriodicTask(1, Session, math.random())
        end
    end)
end
-- [end add-on: perk fireside_therapy]

-- [dst add-on: perk calming_presence] Added by `dst add`. Don't edit this block: `dst remove perk dr_wholly calming_presence` takes it out.
-- Wholly calms creatures down: every 2 seconds, each creature within 8
-- of Wholly (4 is about one tile) that is fighting a player who is also within
-- 8 of Wholly (Wholly too) has a 0.25 chance (1 is always) to stop.
-- A calmed creature leaves that player alone for 6 seconds, unless the player
-- hits it, which ends the calm at once. Bosses (like Deerclops or the Spider Queen)
-- never calm down, and a ghost calms nobody.
-- Change it with: dst add perk dr_wholly calming_presence --set chance=0.5 --set calm=10
do
    local G = GLOBAL
    local RADIUS, PERIOD, CHANCE, CALM = 8, 2, 0.25, 6
    local RADIUS_SQ = RADIUS * RADIUS
    local CALMS = "perk_calming_presence_dr_wholly"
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

    AddPrefabPostInit("dr_wholly", function(inst)
        if G.TheWorld.ismastersim then
            inst:DoPeriodicTask(PERIOD, CalmNearby, math.random() * PERIOD)
        end
    end)
end
-- [end add-on: perk calming_presence]

-- [dst add-on: perk afraid_of_spiders] Added by `dst add`. Don't edit this block: `dst remove perk dr_wholly afraid_of_spiders` takes it out.
-- Wholly is afraid of spiders: while any spider (a Spider, Spider Warrior, Cave Spider,
-- Spider Queen...) or a spider den is within 8 (4 is about one tile), Wholly
-- loses 20 sanity a minute, and says ANNOUNCE_SPIDER_FEAR when one first comes
-- close. Dead spiders don't count, and a ghost isn't scared.
-- Change it with: dst add perk dr_wholly afraid_of_spiders --set points=30 --set radius=10
-- To change the line, set ANNOUNCE_SPIDER_FEAR in scripts/speech_dr_wholly.lua; the line
-- below only fills it in when the speech file leaves it out.
do
    local G = GLOBAL
    local Lines = G.require("dr_wholly_lines/lines")
    local SPEECH, LINE = "DR_WHOLLY", "ANNOUNCE_SPIDER_FEAR"
    local DRAIN = 20 / 60
    local RADIUS = 8
    local KEY = "dr_wholly_perk_afraid_of_spiders"
    local SPIDERS = { "spider", "spiderden" }
    local CANT = { "INLIMBO" }

    local speech = G.STRINGS.CHARACTERS.DR_WHOLLY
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

    AddPrefabPostInit("dr_wholly", function(inst)
        if G.TheWorld.ismastersim then
            inst:DoPeriodicTask(1, CheckSpiders, math.random())
        end
    end)
end
-- [end add-on: perk afraid_of_spiders]

-- [dst add-on: perk plant_therapy] Added by `dst add`. Don't edit this block: `dst remove perk dr_wholly plant_therapy` takes it out.
-- Wholly gives farm crops therapy. Every second, each crop within 6 of Wholly
-- (4 is about one tile) that wants tending gets tended, just like talking to it: the crop
-- is happy (less stress, so a better harvest), and the rest of its current growth stage
-- goes 1.5 times as fast. Crops want tending once per stage, so Wholly only has
-- to drop by now and then. Ripe and rotten crops, weeds and burning crops are left alone,
-- so nothing rots sooner. Wholly says ANNOUNCE_PLANT_THERAPY while tending.
-- Each ripe crop Wholly harvests has a 0.5 chance (1 is always) of a second
-- one, when Wholly says ANNOUNCE_BONUS_HARVEST. Giant crops and rotten ones don't.
-- Change it with: dst add perk dr_wholly plant_therapy --set speed=2 --set bonus_chance=0.3
-- To change the lines, set them in scripts/speech_dr_wholly.lua; the lines below only fill
-- them in when the speech file leaves them out.
do
    local G = GLOBAL
    local Lines = G.require("dr_wholly_lines/lines")
    local SPEECH, TEND, BONUS = "DR_WHOLLY", "ANNOUNCE_PLANT_THERAPY", "ANNOUNCE_BONUS_HARVEST"
    local RADIUS, SPEED, BONUS_CHANCE = 6, 1.5, 0.5
    -- The game gives a crop this tag only while it wants tending.
    local TENDABLE = { "tendable_farmplant" }
    local CANT = { "INLIMBO", "fire" }
    local SAY_GAP = 10

    local speech = G.STRINGS.CHARACTERS.DR_WHOLLY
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

    -- Takes time off the stage so it ends 1.5 times sooner.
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

    AddPrefabPostInit("dr_wholly", function(inst)
        if G.TheWorld.ismastersim then
            inst:DoPeriodicTask(1, Therapy, math.random())
            inst:ListenForEvent("picksomething", OnPick)
        end
    end)
end
-- [end add-on: perk plant_therapy]

-- [dst add-on: perk beefalo_whisperer] Added by `dst add`. Don't edit this block: `dst remove perk dr_wholly beefalo_whisperer` takes it out.
-- Wholly can calm angry beefalo: every 1 seconds, each beefalo within 10
-- of Wholly (4 is about one tile) that is fighting a player, or fighting anything while
-- in heat (mating season), stops and leaves that target alone for 10 seconds.
-- Hitting a calmed beefalo ends the calm at once. Wholly says ANNOUNCE_BEEFALO_CALMED
-- (at most once every 10 seconds). A tamed beefalo fighting a monster is left to it, and
-- a ghost calms nobody.
-- Change it with: dst add perk dr_wholly beefalo_whisperer --set radius=14 --set calm=20
-- To change the line, set ANNOUNCE_BEEFALO_CALMED in scripts/speech_dr_wholly.lua; the line
-- below only fills it in when the speech file leaves it out.
do
    local G = GLOBAL
    local Lines = G.require("dr_wholly_lines/lines")
    local SPEECH, LINE = "DR_WHOLLY", "ANNOUNCE_BEEFALO_CALMED"
    local RADIUS, PERIOD, CALM = 10, 1, 10
    local SAY_GAP = 10
    local CALMS = "perk_beefalo_whisperer_dr_wholly"
    local BEEFALO = { "beefalo" }
    local CANT = { "INLIMBO", "player" }

    local speech = G.STRINGS.CHARACTERS.DR_WHOLLY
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

    AddPrefabPostInit("dr_wholly", function(inst)
        if G.TheWorld.ismastersim then
            inst:DoPeriodicTask(PERIOD, WhisperNearby, math.random() * PERIOD)
        end
    end)
end
-- [end add-on: perk beefalo_whisperer]
