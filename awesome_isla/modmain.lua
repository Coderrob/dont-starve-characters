-- Awesome Isla Mod Main File
-- Registers prefabs, assets, and character information

PrefabFiles = {
    "awesome_isla",
    "awesome_isla_none",
}

Assets = {
    -- Saveslot portraits
    Asset("IMAGE", "images/saveslot_portraits/awesome_isla.tex"),
    Asset("ATLAS", "images/saveslot_portraits/awesome_isla.xml"),

    -- Select screen portraits
    Asset("IMAGE", "images/selectscreen_portraits/awesome_isla.tex"),
    Asset("ATLAS", "images/selectscreen_portraits/awesome_isla.xml"),

    Asset("IMAGE", "images/selectscreen_portraits/awesome_isla_silho.tex"),
    Asset("ATLAS", "images/selectscreen_portraits/awesome_isla_silho.xml"),

    -- Big portrait, and the oval portrait of her base skin (wardrobe / skins screens)
    Asset("IMAGE", "bigportraits/awesome_isla.tex"),
    Asset("ATLAS", "bigportraits/awesome_isla.xml"),

    Asset("IMAGE", "bigportraits/awesome_isla_none.tex"),
    Asset("ATLAS", "bigportraits/awesome_isla_none.xml"),

    -- Map icon
    Asset("IMAGE", "images/map_icons/awesome_isla.tex"),
    Asset("ATLAS", "images/map_icons/awesome_isla.xml"),

    -- Avatar icons
    Asset("IMAGE", "images/avatars/avatar_awesome_isla.tex"),
    Asset("ATLAS", "images/avatars/avatar_awesome_isla.xml"),

    Asset("IMAGE", "images/avatars/avatar_ghost_awesome_isla.tex"),
    Asset("ATLAS", "images/avatars/avatar_ghost_awesome_isla.xml"),

    Asset("IMAGE", "images/avatars/self_inspect_awesome_isla.tex"),
    Asset("ATLAS", "images/avatars/self_inspect_awesome_isla.xml"),

    -- Name plates
    Asset("IMAGE", "images/names_awesome_isla.tex"),
    Asset("ATLAS", "images/names_awesome_isla.xml"),

    Asset("IMAGE", "images/names_gold_awesome_isla.tex"),
    Asset("ATLAS", "images/names_gold_awesome_isla.xml"),
}

AddMinimapAtlas("images/map_icons/awesome_isla.xml")

local require = GLOBAL.require
local STRINGS = GLOBAL.STRINGS
local TUNING = GLOBAL.TUNING

-- Stats and starting inventory. Defined here (not in the prefab) so the lobby's
-- character select screen can show her health/hunger/sanity and starting items.
TUNING.AWESOME_ISLA_HEALTH = 150
TUNING.AWESOME_ISLA_HUNGER = 150
TUNING.AWESOME_ISLA_SANITY = 200

TUNING.GAMEMODE_STARTING_ITEMS.DEFAULT.AWESOME_ISLA = {
    "torch",
}

-- Character select screen information
STRINGS.CHARACTER_TITLES.awesome_isla = "The Awesome One"
STRINGS.CHARACTER_NAMES.awesome_isla = "Awesome Isla"
STRINGS.CHARACTER_DESCRIPTIONS.awesome_isla =
"*Never, ever gets hungry\n*Monsters can't hurt her. At all.\n*Glows in the dark, like a little torch\n*Stays calm, even when it's spooky\n*Raises a pet Tallbird that guards her"
STRINGS.CHARACTER_QUOTES.awesome_isla = "\"This is literally the best day ever!\""
STRINGS.CHARACTER_SURVIVABILITY.awesome_isla = "Totally Awesome"

-- Character info panel (lobby "about me" and bio entries)
STRINGS.CHARACTER_ABOUTME.awesome_isla = "Isla is ten, kind to everyone and everything, and so excited about the Constant she can barely stand still. She shares her snacks, her torch and her very best rocks with anybody who asks. Monsters can't lay a finger on her and she never gets hungry here. The dark, though... the dark is a little bit scary. Good thing she glows."
STRINGS.CHARACTER_BIOS.awesome_isla = {
    { title = "Favorite Color", desc = "Purple. The purplest purple. Obviously." },
    { title = "Favorite Thing", desc = "Her fluffy purple bow headband, which she will NOT take off." },
    { title = "Least Favorite Thing", desc = "The dark. And bedtime, which is basically the dark." },
}

-- Speech: her versions of all the game's everyday lines, with her hand-written lines on top.
-- A hand-written list (like her battle cries) replaces the whole list; anything else is
-- merged key by key, so a hand-written line always wins.
local function IsTable(value)
    return type(value) == "table"
end

-- A keyed table (not a list) on both sides is merged key by key; anything else is replaced.
local function ShouldMerge(base_value, value)
    return IsTable(value) and IsTable(base_value) and value[1] == nil
end

local MergeSpeech

local function MergeEntry(base, key, value)
    if ShouldMerge(base[key], value) then
        MergeSpeech(base[key], value)
    else
        base[key] = value
    end
end

MergeSpeech = function(base, custom)
    for key, value in pairs(custom) do
        MergeEntry(base, key, value)
    end
    return base
end
STRINGS.CHARACTERS.AWESOME_ISLA = MergeSpeech(require "speech_awesome_isla_more", require "speech_awesome_isla")

-- In-game names
STRINGS.NAMES.AWESOME_ISLA = "Isla"
STRINGS.SKIN_NAMES.awesome_isla_none = "Awesome Isla"
STRINGS.SKIN_QUOTES.awesome_isla_none = "\"This is literally the best day ever!\""
STRINGS.SKIN_DESCRIPTIONS.awesome_isla_none = "Her ISLA tee with purple sleeves, purple shoes and the fluffiest bow in the Constant."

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

AddModCharacter("awesome_isla", "FEMALE", skin_modes)

-- [dst add-on: pet tallbird] Added by `dst add`. Don't edit this block: `dst remove pet awesome_isla tallbird` takes it out.
-- Isla's pet Tallbird. It eats only rot, guards Isla, and turns back into
-- its egg if it dies. Its definition: scripts/awesome_isla_tallbird_def.lua.
-- To change what Isla says about it, set these keys in scripts/speech_awesome_isla.lua;
-- the lines below only fill in keys the speech file leaves out.
do
    local STRINGS, TUNING, require = GLOBAL.STRINGS, GLOBAL.TUNING, GLOBAL.require
    local TALLBIRD = require("awesome_isla_tallbird_def")
    local EGG = TALLBIRD.egg.name

    PrefabFiles[#PrefabFiles + 1] = "awesome_isla_tallbird"

    -- The egg, and a little rot to feed the baby until food starts spoiling. A player
    -- who already has a pet or egg doesn't keep the new egg (see starter.lua).
    local starting_items = TUNING.GAMEMODE_STARTING_ITEMS.DEFAULT
    local start = starting_items.AWESOME_ISLA or {}
    starting_items.AWESOME_ISLA = start
    for _, item in ipairs({ EGG, "spoiled_food", "spoiled_food", "spoiled_food", "spoiled_food" }) do
        start[#start + 1] = item
    end
    -- The egg's picture in the lobby: the game's own Tallbird Egg.
    TUNING.STARTING_ITEM_IMAGE_OVERRIDE[EGG] = {
        atlas = GLOBAL.GetInventoryItemAtlas("tallbirdegg.tex", true) or "images/inventoryimages3.xml",
        image = "tallbirdegg.tex",
    }

    -- Old saves get the egg once; the owner gets the tag the pet looks for.
    AddPrefabPostInit("awesome_isla", require("awesome_isla_petkit/starter").OwnerPostInit(TALLBIRD))

    -- Names, and what everyone says about it.
    STRINGS.NAMES.AWESOME_ISLA_TALLBIRDEGG = "Isla's Tallbird Egg"
    STRINGS.NAMES.AWESOME_ISLA_SMALLBIRD = "Isla's Baby Tallbird"
    STRINGS.NAMES.AWESOME_ISLA_TEENBIRD = "Isla's Teen Tallbird"
    STRINGS.NAMES.AWESOME_ISLA_TALLBIRD = "Isla's Tallbird"

    local function Default(lines, key, value)
        if lines[key] == nil then
            lines[key] = value
        end
    end

    local generic = STRINGS.CHARACTERS.GENERIC.DESCRIBE
    Default(generic, "AWESOME_ISLA_TALLBIRDEGG", {
        GENERIC = "It's Isla's. It only hatches for Isla.",
        HATCHING = "Something's moving in there.",
    })
    Default(generic, "AWESOME_ISLA_SMALLBIRD", {
        GENERIC = "It thinks Isla is its parent.",
        HUNGRY = "It's peeping for rot.",
        STARVING = "That bird needs rot, and fast.",
    })
    Default(generic, "AWESOME_ISLA_TEENBIRD", {
        GENERIC = "It still follows Isla everywhere.",
        HUNGRY = "It's peeping for rot.",
        STARVING = "That bird needs rot, and fast.",
    })
    Default(generic, "AWESOME_ISLA_TALLBIRD", {
        GENERIC = "A full-grown Tallbird, and Isla's bodyguard.",
        HUNGRY = "It's peeping for rot.",
        STARVING = "That bird needs rot, and fast.",
    })

    local speech = STRINGS.CHARACTERS.AWESOME_ISLA
    Default(speech, "ANNOUNCE_PET_HATCH", { "It hatched! Hello, little one!" })
    Default(speech, "ANNOUNCE_PET_EGG", { "Back in your egg. I'll keep you warm." })
    Default(speech, "ANNOUNCE_PET_FULL", { "Full already? I'll save it for later." })
    Default(speech, "DESCRIBE", {})
    local mine = speech.DESCRIBE
    Default(mine, "AWESOME_ISLA_TALLBIRDEGG", {
        GENERIC = "My pet's egg. If I stay next to it, it'll hatch.",
        HATCHING = "It's wiggling! Almost there!",
    })
    Default(mine, "AWESOME_ISLA_SMALLBIRD", {
        GENERIC = "My baby Tallbird. It follows me everywhere.",
        HUNGRY = "It's hungry. It only eats rot.",
        STARVING = "It's starving! I need to find rot, quick.",
    })
    Default(mine, "AWESOME_ISLA_TEENBIRD", {
        GENERIC = "My Tallbird is growing up fast.",
        HUNGRY = "It's hungry. Time to find some rot.",
        STARVING = "It's starving! I need to find rot, quick.",
    })
    Default(mine, "AWESOME_ISLA_TALLBIRD", {
        GENERIC = "My Tallbird, all grown up. It still looks out for me.",
        HUNGRY = "It's hungry. Time to find some rot.",
        STARVING = "It's starving! I need to find rot, quick.",
    })
end
-- [end add-on: pet tallbird]
