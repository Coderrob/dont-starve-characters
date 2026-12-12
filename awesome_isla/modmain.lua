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
"*Never, ever gets hungry\n*Monsters can't hurt her. At all.\n*Glows in the dark, like a little torch\n*Stays calm, even when it's spooky"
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
local function MergeSpeech(base, custom)
    for k, v in pairs(custom) do
        if type(v) == "table" and type(base[k]) == "table" and v[1] == nil then
            MergeSpeech(base[k], v)
        else
            base[k] = v
        end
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
