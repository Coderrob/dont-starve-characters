-- Watniss Mod Main File
-- Registers prefabs, assets, and character information

PrefabFiles = {
    "watniss",
    "watniss_none",
}

Assets = {
    -- Saveslot portraits
    Asset("IMAGE", "images/saveslot_portraits/watniss.tex"),
    Asset("ATLAS", "images/saveslot_portraits/watniss.xml"),

    -- Select screen portraits
    Asset("IMAGE", "images/selectscreen_portraits/watniss.tex"),
    Asset("ATLAS", "images/selectscreen_portraits/watniss.xml"),

    Asset("IMAGE", "images/selectscreen_portraits/watniss_silho.tex"),
    Asset("ATLAS", "images/selectscreen_portraits/watniss_silho.xml"),

    -- Big portrait, and the oval portrait of the base skin (wardrobe / skins screens)
    Asset("IMAGE", "bigportraits/watniss.tex"),
    Asset("ATLAS", "bigportraits/watniss.xml"),

    Asset("IMAGE", "bigportraits/watniss_none.tex"),
    Asset("ATLAS", "bigportraits/watniss_none.xml"),

    -- Map icon
    Asset("IMAGE", "images/map_icons/watniss.tex"),
    Asset("ATLAS", "images/map_icons/watniss.xml"),

    -- Avatar icons
    Asset("IMAGE", "images/avatars/avatar_watniss.tex"),
    Asset("ATLAS", "images/avatars/avatar_watniss.xml"),

    Asset("IMAGE", "images/avatars/avatar_ghost_watniss.tex"),
    Asset("ATLAS", "images/avatars/avatar_ghost_watniss.xml"),

    Asset("IMAGE", "images/avatars/self_inspect_watniss.tex"),
    Asset("ATLAS", "images/avatars/self_inspect_watniss.xml"),

    -- Name plates
    Asset("IMAGE", "images/names_watniss.tex"),
    Asset("ATLAS", "images/names_watniss.xml"),

    Asset("IMAGE", "images/names_gold_watniss.tex"),
    Asset("ATLAS", "images/names_gold_watniss.xml"),
}

AddMinimapAtlas("images/map_icons/watniss.xml")

local require = GLOBAL.require
local STRINGS = GLOBAL.STRINGS
local TUNING = GLOBAL.TUNING

-- Stats and starting inventory. Defined here (not in the prefab) so the lobby's
-- character select screen can show them. Wilson has 150 health, 150 hunger and 200 sanity.
TUNING.WATNISS_HEALTH = 150
TUNING.WATNISS_HUNGER = 150
TUNING.WATNISS_SANITY = 150

TUNING.GAMEMODE_STARTING_ITEMS.DEFAULT.WATNISS = {
    "torch",
}

-- Character select screen information
STRINGS.CHARACTER_TITLES.watniss = "The Kindled"
STRINGS.CHARACTER_NAMES.watniss = "Watniss"
STRINGS.CHARACTER_DESCRIPTIONS.watniss = "*Shoots a bow from far away\n*Her arrows hit harder up close\n*Afraid of the dark, and of being alone at night\n*Tents give her nightmares"
STRINGS.CHARACTER_QUOTES.watniss = "\"Stay close. The dark has teeth.\""
STRINGS.CHARACTER_SURVIVABILITY.watniss = "Grim"

-- Character info panel (lobby "about me" and bio entries)
STRINGS.CHARACTER_ABOUTME.watniss = "Watniss grew up hunting in the woods to feed her family. Her aim never wavers, but the dark still finds her."
STRINGS.CHARACTER_BIOS.watniss = {
    { title = "Favorite Color", desc = "Still deciding." },
    { title = "Favorite Thing", desc = "Still deciding." },
    { title = "Least Favorite Thing", desc = "Being hungry." },
}

-- Speech: what Watniss says. Anything missing falls back to the game's default lines.
STRINGS.CHARACTERS.WATNISS = require "speech_watniss"

-- In-game names
STRINGS.NAMES.WATNISS = "Watniss"
STRINGS.SKIN_NAMES.watniss_none = "Watniss"
STRINGS.SKIN_QUOTES.watniss_none = "\"Stay close. The dark has teeth.\""
STRINGS.SKIN_DESCRIPTIONS.watniss_none = "Watniss's everyday look."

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

AddModCharacter("watniss", "FEMALE", skin_modes)

-- [dst add-on: item bow] Added by `dst add`. Don't edit this block: `dst remove item watniss bow` takes it out.
-- Watniss's bow, arrows and quiver, which only Watniss can craft. Wear the quiver, hold the
-- bow, and each shot takes one arrow from the quiver. Arrows hit harder up close.
-- Their stats, recipes and art: scripts/watniss_bow_def.lua.
-- Change them with: dst add item watniss bow --set range=14 --set close_bonus=0.5
do
    local STRINGS = GLOBAL.STRINGS
    local BOW = GLOBAL.require("watniss_bow_def")

    PrefabFiles[#PrefabFiles + 1] = "watniss_bow"

    -- The quiver's window and what it holds, for the server and every client.
    GLOBAL.require("containers").params[BOW.quiver.name] = BOW.quiver.container

    -- The game gives this list once on initial spawn and stacks identical arrows.
    local starting_items = GLOBAL.TUNING.GAMEMODE_STARTING_ITEMS.DEFAULT
    local start = starting_items.WATNISS or {}
    starting_items.WATNISS = start
    local function StartingItem(item, art, count)
        for _ = 1, count do
            start[#start + 1] = item.name
        end
        GLOBAL.TUNING.STARTING_ITEM_IMAGE_OVERRIDE[item.name] = {
            atlas = art.atlas or GLOBAL.GetInventoryItemAtlas(art.image .. ".tex"),
            image = art.image .. ".tex",
        }
    end

    StartingItem(BOW.bow, BOW.art.bow, 1)
    StartingItem(BOW.quiver, BOW.art.quiver, 1)
    StartingItem(BOW.arrow, BOW.art.arrow, 20)

    local function Ingredients(list)
        local ingredients = {}
        for _, entry in ipairs(list) do
            ingredients[#ingredients + 1] = GLOBAL.Ingredient(entry[1], entry[2])
        end
        return ingredients
    end

    -- In Watniss's own crafting tab (and the game's matching tabs): only characters with
    -- the owner tag can make them.
    local function Recipe(item, art, makes, filters, product)
        AddCharacterRecipe(item.name, Ingredients(item.recipe), GLOBAL.TECH.NONE, {
            builder_tag = BOW.owner_tag,
            product = product,
            numtogive = makes,
            image = art.image .. ".tex",
            atlas = art.atlas,
        }, filters)
    end

    Recipe(BOW.bow, BOW.art.bow, 1, { "WEAPONS" })
    -- Keep the original crow recipe ID for saved crafting shortcuts. Every variant
    -- produces the same stackable arrow accepted by the quiver.
    for index, feather in ipairs(BOW.arrow.feathers) do
        local variant = {
            name = index == 1 and BOW.arrow.name or BOW.arrow.name .. "_" .. feather,
            recipe = { { "twigs", 1 }, { feather, 1 }, { "flint", 1 } },
        }
        Recipe(variant, BOW.art.arrow, BOW.arrow.makes, { "WEAPONS" }, BOW.arrow.name)
    end
    Recipe(BOW.quiver, BOW.art.quiver, 1, { "CLOTHING", "CONTAINERS" })

    -- Characters made by tools/dst.py already have the owner tag; this covers any that don't.
    AddPrefabPostInit("watniss", function(inst)
        if GLOBAL.TheWorld.ismastersim and not inst:HasTag(BOW.owner_tag) then
            inst:AddTag(BOW.owner_tag)
        end
    end)

    -- Their names, what the crafting menu says, and what everyone says about them. To give
    -- Watniss lines of their own, add these keys to DESCRIBE in scripts/speech_watniss.lua.
    STRINGS.NAMES.WATNISS_BOW = "Watniss's Bow"
    STRINGS.NAMES.WATNISS_ARROW = "Watniss's Arrow"
    STRINGS.NAMES.WATNISS_QUIVER = "Watniss's Quiver"
    STRINGS.NAMES.WATNISS_ARROW_SHOT = "Watniss's Arrow"
    STRINGS.RECIPE_DESC.WATNISS_BOW = "Shoots arrows from a worn quiver."
    STRINGS.RECIPE_DESC.WATNISS_ARROW = "Sharp, straight and feathered."
    STRINGS.RECIPE_DESC.WATNISS_QUIVER = "Keeps arrows close at hand."

    local function Default(lines, key, value)
        if lines[key] == nil then
            lines[key] = value
        end
    end

    local generic = STRINGS.CHARACTERS.GENERIC.DESCRIBE
    Default(generic, "WATNISS_BOW", "It needs arrows in a quiver to be any use.")
    Default(generic, "WATNISS_ARROW", "Pointy at one end, feathery at the other.")
    Default(generic, "WATNISS_QUIVER", "A bag for arrows, and only arrows.")
end
-- [end add-on: item bow]

-- [dst add-on: perk afraid_of_dark] Added by `dst add`. Don't edit this block: `dst remove perk watniss afraid_of_dark` takes it out.
-- Watniss loses sanity 1.25 times as fast as normal in the dark: at dusk, at
-- night and in caves (light nearby still helps; 1 is normal). It multiplies the game's
-- own dark drain (the sanity component's night_drain_mult), so it adds to any change
-- made in the character's prefab file.
-- Change it with: dst add perk watniss afraid_of_dark --set multiplier=3
AddPrefabPostInit("watniss", function(inst)
    if GLOBAL.TheWorld.ismastersim then
        local sanity = inst.components.sanity
        sanity.night_drain_mult = sanity.night_drain_mult * 1.25
    end
end)
-- [end add-on: perk afraid_of_dark]

-- [dst add-on: perk needs_company] Added by `dst add`. Don't edit this block: `dst remove perk watniss needs_company` takes it out.
-- At night Watniss needs company: with no other living player within 12 (4 is
-- about one tile), Watniss loses 2 extra sanity a minute. With company, or by
-- day and at dusk, nothing extra. Night is the world's clock, in caves too.
-- Change it with: dst add perk watniss needs_company --set points=8 --set radius=16
do
    local G = GLOBAL
    local DRAIN = 2 / 60
    local RADIUS_SQ = 12 * 12
    local KEY = "watniss_perk_needs_company"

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

    AddPrefabPostInit("watniss", function(inst)
        if G.TheWorld.ismastersim then
            inst:DoPeriodicTask(1, CheckCompany, math.random())
        end
    end)
end
-- [end add-on: perk needs_company]

-- [dst add-on: perk tent_nightmares] Added by `dst add`. Don't edit this block: `dst remove perk watniss tent_nightmares` takes it out.
-- When Watniss sleeps in a tent (the Tent, or Walter's portable tent), a nightmare wakes
-- Watniss after 4 seconds: Watniss wakes up, loses 10 sanity and says
-- ANNOUNCE_TENT_NIGHTMARE. Sleeping on a bedroll is fine, and so is the Siesta Lean-to
-- (a daytime nap in the open air). Waking still uses up one of the tent's uses.
-- Change it with: dst add perk watniss tent_nightmares --set seconds=6 --set sanity=15
-- To change the line, set ANNOUNCE_TENT_NIGHTMARE in scripts/speech_watniss.lua; the line
-- below only fills it in when the speech file leaves it out.
do
    local G = GLOBAL
    local Lines = G.require("watniss_lines/lines")
    local SPEECH, KEY = "WATNISS", "ANNOUNCE_TENT_NIGHTMARE"

    local speech = G.STRINGS.CHARACTERS.WATNISS
    if speech[KEY] == nil then
        speech[KEY] = { "Not again! The walls were closing in!", "Too dark in there. Too close." }
    end

    local function IsTent(bed)
        return bed:HasTag("tent") and not bed:HasTag("siestahut")
    end

    -- Only if Watniss is still asleep in this bed: waking first and sleeping again starts over.
    local function Nightmare(inst, bed)
        inst.perk_tent_nightmare = nil
        if inst.sleepingbag == bed then
            bed.components.sleepingbag:DoWakeUp()
            inst.components.sanity:DoDelta(0 - 10)
            Lines.Say(inst, SPEECH, KEY)
        end
    end

    local function CancelNightmare(inst)
        if inst.perk_tent_nightmare ~= nil then
            inst.perk_tent_nightmare:Cancel()
        end
        inst.perk_tent_nightmare = nil
    end

    local function StartNightmare(inst, bed)
        CancelNightmare(inst)
        if IsTent(bed) then
            inst.perk_tent_nightmare = inst:DoTaskInTime(4, Nightmare, bed)
        end
    end

    -- Nothing announces falling asleep, so this watches Watniss's own sleepingbaguser: the
    -- game calls its DoSleep (from the bed's sleepingbag) once Watniss is in bed.
    local function WatchSleep(inst)
        local user = inst.components.sleepingbaguser
        local DoSleep, DoWakeUp = user.DoSleep, user.DoWakeUp
        user.DoSleep = function(self, bed, ...)
            DoSleep(self, bed, ...)
            StartNightmare(self.inst, bed)
        end
        user.DoWakeUp = function(self, ...)
            CancelNightmare(self.inst)
            return DoWakeUp(self, ...)
        end
    end

    AddPrefabPostInit("watniss", function(inst)
        if G.TheWorld.ismastersim then
            WatchSleep(inst)
        end
    end)
end
-- [end add-on: perk tent_nightmares]
