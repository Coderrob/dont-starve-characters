-- {{full_name}} Mod Main File
-- Registers prefabs, assets, and character information

PrefabFiles = {
    "{{id}}",
    "{{id}}_none",
}

Assets = {
    -- Saveslot portraits
    Asset("IMAGE", "images/saveslot_portraits/{{id}}.tex"),
    Asset("ATLAS", "images/saveslot_portraits/{{id}}.xml"),

    -- Select screen portraits
    Asset("IMAGE", "images/selectscreen_portraits/{{id}}.tex"),
    Asset("ATLAS", "images/selectscreen_portraits/{{id}}.xml"),

    Asset("IMAGE", "images/selectscreen_portraits/{{id}}_silho.tex"),
    Asset("ATLAS", "images/selectscreen_portraits/{{id}}_silho.xml"),

    -- Big portrait, and the oval portrait of the base skin (wardrobe / skins screens)
    Asset("IMAGE", "bigportraits/{{id}}.tex"),
    Asset("ATLAS", "bigportraits/{{id}}.xml"),

    Asset("IMAGE", "bigportraits/{{id}}_none.tex"),
    Asset("ATLAS", "bigportraits/{{id}}_none.xml"),

    -- Map icon
    Asset("IMAGE", "images/map_icons/{{id}}.tex"),
    Asset("ATLAS", "images/map_icons/{{id}}.xml"),

    -- Avatar icons
    Asset("IMAGE", "images/avatars/avatar_{{id}}.tex"),
    Asset("ATLAS", "images/avatars/avatar_{{id}}.xml"),

    Asset("IMAGE", "images/avatars/avatar_ghost_{{id}}.tex"),
    Asset("ATLAS", "images/avatars/avatar_ghost_{{id}}.xml"),

    Asset("IMAGE", "images/avatars/self_inspect_{{id}}.tex"),
    Asset("ATLAS", "images/avatars/self_inspect_{{id}}.xml"),

    -- Name plates
    Asset("IMAGE", "images/names_{{id}}.tex"),
    Asset("ATLAS", "images/names_{{id}}.xml"),

    Asset("IMAGE", "images/names_gold_{{id}}.tex"),
    Asset("ATLAS", "images/names_gold_{{id}}.xml"),
}

AddMinimapAtlas("images/map_icons/{{id}}.xml")

local require = GLOBAL.require
local STRINGS = GLOBAL.STRINGS
local TUNING = GLOBAL.TUNING

-- Stats and starting inventory. Defined here (not in the prefab) so the lobby's
-- character select screen can show them. Wilson has 150 health, 150 hunger and 200 sanity.
TUNING.{{ID}}_HEALTH = 150
TUNING.{{ID}}_HUNGER = 150
TUNING.{{ID}}_SANITY = 200

TUNING.GAMEMODE_STARTING_ITEMS.DEFAULT.{{ID}} = {
    "torch",
}

-- Character select screen information
STRINGS.CHARACTER_TITLES.{{id}} = "The Brand New"
STRINGS.CHARACTER_NAMES.{{id}} = "{{full_name}}"
STRINGS.CHARACTER_DESCRIPTIONS.{{id}} = "*Is brand new\n*Has powers coming soon"
STRINGS.CHARACTER_QUOTES.{{id}} = "\"Hello, Constant!\""
STRINGS.CHARACTER_SURVIVABILITY.{{id}} = "Grim"

-- Character info panel (lobby "about me" and bio entries)
STRINGS.CHARACTER_ABOUTME.{{id}} = "{{name}} just arrived in the Constant."
STRINGS.CHARACTER_BIOS.{{id}} = {
    { title = "Favorite Color", desc = "Still deciding." },
    { title = "Favorite Thing", desc = "Still deciding." },
    { title = "Least Favorite Thing", desc = "Being hungry." },
}

-- Speech: what {{name}} says. Anything missing falls back to the game's default lines.
STRINGS.CHARACTERS.{{ID}} = require "speech_{{id}}"

-- In-game names
STRINGS.NAMES.{{ID}} = "{{name}}"
STRINGS.SKIN_NAMES.{{id}}_none = "{{full_name}}"
STRINGS.SKIN_QUOTES.{{id}}_none = "\"Hello, Constant!\""
STRINGS.SKIN_DESCRIPTIONS.{{id}}_none = "{{name}}'s everyday look."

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

AddModCharacter("{{id}}", "{{gender}}", skin_modes)
