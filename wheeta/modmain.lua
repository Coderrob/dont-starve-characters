-- Wheeta Mod Main File
-- Registers prefabs, assets, and character information

PrefabFiles = {
    "wheeta",
    "wheeta_none",
}

Assets = {
    -- Saveslot portraits
    Asset("IMAGE", "images/saveslot_portraits/wheeta.tex"),
    Asset("ATLAS", "images/saveslot_portraits/wheeta.xml"),

    -- Select screen portraits
    Asset("IMAGE", "images/selectscreen_portraits/wheeta.tex"),
    Asset("ATLAS", "images/selectscreen_portraits/wheeta.xml"),

    Asset("IMAGE", "images/selectscreen_portraits/wheeta_silho.tex"),
    Asset("ATLAS", "images/selectscreen_portraits/wheeta_silho.xml"),

    -- Big portrait, and the oval portrait of the base skin (wardrobe / skins screens)
    Asset("IMAGE", "bigportraits/wheeta.tex"),
    Asset("ATLAS", "bigportraits/wheeta.xml"),

    Asset("IMAGE", "bigportraits/wheeta_none.tex"),
    Asset("ATLAS", "bigportraits/wheeta_none.xml"),

    -- Map icon
    Asset("IMAGE", "images/map_icons/wheeta.tex"),
    Asset("ATLAS", "images/map_icons/wheeta.xml"),

    -- Avatar icons
    Asset("IMAGE", "images/avatars/avatar_wheeta.tex"),
    Asset("ATLAS", "images/avatars/avatar_wheeta.xml"),

    Asset("IMAGE", "images/avatars/avatar_ghost_wheeta.tex"),
    Asset("ATLAS", "images/avatars/avatar_ghost_wheeta.xml"),

    Asset("IMAGE", "images/avatars/self_inspect_wheeta.tex"),
    Asset("ATLAS", "images/avatars/self_inspect_wheeta.xml"),

    -- Name plates
    Asset("IMAGE", "images/names_wheeta.tex"),
    Asset("ATLAS", "images/names_wheeta.xml"),

    Asset("IMAGE", "images/names_gold_wheeta.tex"),
    Asset("ATLAS", "images/names_gold_wheeta.xml"),
}

AddMinimapAtlas("images/map_icons/wheeta.xml")

local require = GLOBAL.require
local STRINGS = GLOBAL.STRINGS
local TUNING = GLOBAL.TUNING

-- Stats and starting inventory. Defined here (not in the prefab) so the lobby's
-- character select screen can show them. Wilson has 150 health, 150 hunger and 200 sanity.
TUNING.WHEETA_HEALTH = 200
TUNING.WHEETA_HUNGER = 175
TUNING.WHEETA_SANITY = 175

TUNING.GAMEMODE_STARTING_ITEMS.DEFAULT.WHEETA = {
    "torch",
}

-- Character select screen information
STRINGS.CHARACTER_TITLES.wheeta = "The Kneadful"
STRINGS.CHARACTER_NAMES.wheeta = "Wheeta"
STRINGS.CHARACTER_DESCRIPTIONS.wheeta = "*Fights with a rock-hard stale baguette\n*Hides as a rock (needs 3 rocks)\n*Enemies can't resist picking on him"
STRINGS.CHARACTER_QUOTES.wheeta = "\"Bread is the best defense.\""
STRINGS.CHARACTER_SURVIVABILITY.wheeta = "Grim"

-- Character info panel (lobby "about me" and bio entries)
STRINGS.CHARACTER_ABOUTME.wheeta = "Wheeta is a baker's son with gentle hands and a loaf that has gone dangerously stale."
STRINGS.CHARACTER_BIOS.wheeta = {
    { title = "Favorite Color", desc = "Still deciding." },
    { title = "Favorite Thing", desc = "Still deciding." },
    { title = "Least Favorite Thing", desc = "Being hungry." },
}

-- Speech: what Wheeta says. Anything missing falls back to the game's default lines.
STRINGS.CHARACTERS.WHEETA = require "speech_wheeta"

-- In-game names
STRINGS.NAMES.WHEETA = "Wheeta"
STRINGS.SKIN_NAMES.wheeta_none = "Wheeta"
STRINGS.SKIN_QUOTES.wheeta_none = "\"Bread is the best defense.\""
STRINGS.SKIN_DESCRIPTIONS.wheeta_none = "Wheeta's everyday look."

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

AddModCharacter("wheeta", "MALE", skin_modes)

-- [dst add-on: item baguette] Added by `dst add`. Don't edit this block: `dst remove item wheeta baguette` takes it out.
-- Wheeta's stale baguette, a spear-like weapon Wheeta starts with (1) and only Wheeta can craft.
-- Its stats, recipe and art: scripts/wheeta_baguette_def.lua.
-- Change it with: dst add item wheeta baguette --set damage=60 --set uses=100
do
    local STRINGS = GLOBAL.STRINGS
    local BAGUETTE = GLOBAL.require("wheeta_baguette_def")
    local ART = BAGUETTE.art

    PrefabFiles[#PrefabFiles + 1] = "wheeta_baguette"

    -- 1 in the starting items (a new character gets them when they first spawn),
    -- and its picture in the lobby.
    local starting_items = GLOBAL.TUNING.GAMEMODE_STARTING_ITEMS.DEFAULT
    local start = starting_items.WHEETA or {}
    starting_items.WHEETA = start
    for _ = 1, 1 do
        start[#start + 1] = BAGUETTE.name
    end
    GLOBAL.TUNING.STARTING_ITEM_IMAGE_OVERRIDE[BAGUETTE.name] = {
        atlas = ART.atlas or GLOBAL.GetInventoryItemAtlas(ART.image .. ".tex"),
        image = ART.image .. ".tex",
    }

    local function Ingredients(list)
        local ingredients = {}
        for _, entry in ipairs(list) do
            ingredients[#ingredients + 1] = GLOBAL.Ingredient(entry[1], entry[2])
        end
        return ingredients
    end

    -- In Wheeta's own crafting tab (and the game's matching tab): only characters with the
    -- owner tag can make it.
    AddCharacterRecipe(BAGUETTE.name, Ingredients(BAGUETTE.recipe), GLOBAL.TECH.NONE, {
        builder_tag = BAGUETTE.owner_tag,
        image = ART.image .. ".tex",
        atlas = ART.atlas,
    }, { "WEAPONS" })

    -- Characters made by tools/dst.py already have the owner tag; this covers any that don't.
    AddPrefabPostInit("wheeta", function(inst)
        if GLOBAL.TheWorld.ismastersim and not inst:HasTag(BAGUETTE.owner_tag) then
            inst:AddTag(BAGUETTE.owner_tag)
        end
    end)

    -- Its name, what the crafting menu says, and what everyone says about it. To give
    -- Wheeta a line of their own, add WHEETA_BAGUETTE to DESCRIBE in scripts/speech_wheeta.lua.
    STRINGS.NAMES.WHEETA_BAGUETTE = "Wheeta's Stale Baguette"
    STRINGS.RECIPE_DESC.WHEETA_BAGUETTE = "Bread so stale it's a weapon."
    if STRINGS.CHARACTERS.GENERIC.DESCRIBE.WHEETA_BAGUETTE == nil then
        STRINGS.CHARACTERS.GENERIC.DESCRIBE.WHEETA_BAGUETTE = "Hard as a rock. Don't try to eat it."
    end
end
-- [end add-on: item baguette]

-- [dst add-on: item rock_disguise] Added by `dst add`. Don't edit this block: `dst remove item wheeta rock_disguise` takes it out.
-- Wheeta's rock disguise: a hat only Wheeta can craft. Using it hides its wearer, like the
-- Bush Hat, as long as they carry 3 Rocks (they aren't used up).
-- Its settings, recipe and art: scripts/wheeta_rock_disguise_def.lua.
-- Change it with: dst add item wheeta rock_disguise --set rocks=5
do
    local STRINGS = GLOBAL.STRINGS
    local DISGUISE = GLOBAL.require("wheeta_rock_disguise_def")

    PrefabFiles[#PrefabFiles + 1] = "wheeta_rock_disguise"

    -- 0 in the starting items (a new character gets them when they first spawn),
    -- and its picture in the lobby.
    local starting_items = GLOBAL.TUNING.GAMEMODE_STARTING_ITEMS.DEFAULT
    local start = starting_items.WHEETA or {}
    starting_items.WHEETA = start
    for _ = 1, 0 do
        start[#start + 1] = DISGUISE.name
    end
    GLOBAL.TUNING.STARTING_ITEM_IMAGE_OVERRIDE[DISGUISE.name] = {
        atlas = DISGUISE.art.atlas or GLOBAL.GetInventoryItemAtlas(DISGUISE.art.image .. ".tex"),
        image = DISGUISE.art.image .. ".tex",
    }

    local function Ingredients(list)
        local ingredients = {}
        for _, entry in ipairs(list) do
            ingredients[#ingredients + 1] = GLOBAL.Ingredient(entry[1], entry[2])
        end
        return ingredients
    end

    -- In Wheeta's own crafting tab (and the game's matching tab): only characters with the
    -- owner tag can make it.
    AddCharacterRecipe(DISGUISE.name, Ingredients(DISGUISE.recipe), GLOBAL.TECH.NONE, {
        builder_tag = DISGUISE.owner_tag,
        image = DISGUISE.art.image .. ".tex",
        atlas = DISGUISE.art.atlas,
    }, { "CLOTHING" })

    -- Characters made by tools/dst.py already have the owner tag; this covers any that don't.
    AddPrefabPostInit("wheeta", function(inst)
        if GLOBAL.TheWorld.ismastersim and not inst:HasTag(DISGUISE.owner_tag) then
            inst:AddTag(DISGUISE.owner_tag)
        end
    end)

    -- Its name, what the crafting menu says, and what everyone says about it.
    STRINGS.NAMES.WHEETA_ROCK_DISGUISE = "Wheeta's Rock Disguise"
    STRINGS.RECIPE_DESC.WHEETA_ROCK_DISGUISE = "Nothing to see here. Just a rock."

    local function Default(lines, key, value)
        if lines[key] == nil then
            lines[key] = value
        end
    end

    Default(STRINGS.CHARACTERS.GENERIC.DESCRIBE, "WHEETA_ROCK_DISGUISE", "That rock is looking at me.")
    -- Said when trying to hide without enough Rocks. To change Wheeta's line, set
    -- ANNOUNCE_NEED_ROCKS in scripts/speech_wheeta.lua; this only fills it in if it's missing.
    Default(STRINGS.CHARACTERS.GENERIC, DISGUISE.need_rocks_line, "I need 3 rocks to hide behind.")
    Default(STRINGS.CHARACTERS.WHEETA, DISGUISE.need_rocks_line, "I need 3 rocks to hide behind.")
end
-- [end add-on: item rock_disguise]

-- [dst add-on: perk enemy_magnet] Added by `dst add`. Don't edit this block: `dst remove perk wheeta enemy_magnet` takes it out.
-- Creatures can't leave Wheeta alone: every 2 seconds, any creature within
-- 8 (4 is about one tile) that can fight and isn't already fighting something
-- turns on Wheeta. Players, structures and walls never do, and neither do players'
-- followers, pets and companions (Chester, Glommer, Abigail, tamed beefalo, Bernie...).
-- Creatures that can't target Wheeta right now (a ghost, hidden, or tagged notarget)
-- leave Wheeta alone too.
-- Change it with: dst add perk wheeta enemy_magnet --set radius=12 --set period=1
do
    local G = GLOBAL
    local RADIUS, PERIOD = 8, 2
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

    AddPrefabPostInit("wheeta", function(inst)
        if G.TheWorld.ismastersim then
            inst:DoPeriodicTask(PERIOD, Attract, math.random() * PERIOD)
        end
    end)
end
-- [end add-on: perk enemy_magnet]
