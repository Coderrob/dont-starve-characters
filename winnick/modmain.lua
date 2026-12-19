-- Winnick Mod Main File
-- Registers prefabs, assets, and character information

PrefabFiles = {
    "winnick",
    "winnick_none",
}

Assets = {
    -- Saveslot portraits
    Asset("IMAGE", "images/saveslot_portraits/winnick.tex"),
    Asset("ATLAS", "images/saveslot_portraits/winnick.xml"),

    -- Select screen portraits
    Asset("IMAGE", "images/selectscreen_portraits/winnick.tex"),
    Asset("ATLAS", "images/selectscreen_portraits/winnick.xml"),

    Asset("IMAGE", "images/selectscreen_portraits/winnick_silho.tex"),
    Asset("ATLAS", "images/selectscreen_portraits/winnick_silho.xml"),

    -- Big portrait, and the oval portrait of the base skin (wardrobe / skins screens)
    Asset("IMAGE", "bigportraits/winnick.tex"),
    Asset("ATLAS", "bigportraits/winnick.xml"),

    Asset("IMAGE", "bigportraits/winnick_none.tex"),
    Asset("ATLAS", "bigportraits/winnick_none.xml"),

    -- Map icon
    Asset("IMAGE", "images/map_icons/winnick.tex"),
    Asset("ATLAS", "images/map_icons/winnick.xml"),

    -- Avatar icons
    Asset("IMAGE", "images/avatars/avatar_winnick.tex"),
    Asset("ATLAS", "images/avatars/avatar_winnick.xml"),

    Asset("IMAGE", "images/avatars/avatar_ghost_winnick.tex"),
    Asset("ATLAS", "images/avatars/avatar_ghost_winnick.xml"),

    Asset("IMAGE", "images/avatars/self_inspect_winnick.tex"),
    Asset("ATLAS", "images/avatars/self_inspect_winnick.xml"),

    -- Name plates
    Asset("IMAGE", "images/names_winnick.tex"),
    Asset("ATLAS", "images/names_winnick.xml"),

    Asset("IMAGE", "images/names_gold_winnick.tex"),
    Asset("ATLAS", "images/names_gold_winnick.xml"),
}

AddMinimapAtlas("images/map_icons/winnick.xml")

local require = GLOBAL.require
local STRINGS = GLOBAL.STRINGS
local TUNING = GLOBAL.TUNING

-- Stats and starting inventory. Defined here (not in the prefab) so the lobby's
-- character select screen can show them. Wilson has 150 health, 150 hunger and 200 sanity.
TUNING.WINNICK_HEALTH = 150
TUNING.WINNICK_HUNGER = 150
TUNING.WINNICK_SANITY = 200

TUNING.GAMEMODE_STARTING_ITEMS.DEFAULT.WINNICK = {
    "torch",
}

-- Character select screen information
STRINGS.CHARACTER_TITLES.winnick = "The Charming Catch"
STRINGS.CHARACTER_NAMES.winnick = "Winnick"
STRINGS.CHARACTER_DESCRIPTIONS.winnick = "*Fights with a trident\n*Catches fish faster, and sometimes two\n*Loves to eat fish"
STRINGS.CHARACTER_QUOTES.winnick = "\"The sea always gives back.\""
STRINGS.CHARACTER_SURVIVABILITY.winnick = "Grim"

-- Character info panel (lobby "about me" and bio entries)
STRINGS.CHARACTER_ABOUTME.winnick = "Winnick grew up on the docks, where he learned to throw a net, a smile and a trident."
STRINGS.CHARACTER_BIOS.winnick = {
    { title = "Favorite Color", desc = "Still deciding." },
    { title = "Favorite Thing", desc = "Still deciding." },
    { title = "Least Favorite Thing", desc = "Being hungry." },
}

-- Speech: what Winnick says. Anything missing falls back to the game's default lines.
STRINGS.CHARACTERS.WINNICK = require "speech_winnick"

-- In-game names
STRINGS.NAMES.WINNICK = "Winnick"
STRINGS.SKIN_NAMES.winnick_none = "Winnick"
STRINGS.SKIN_QUOTES.winnick_none = "\"The sea always gives back.\""
STRINGS.SKIN_DESCRIPTIONS.winnick_none = "Winnick's everyday look."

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

AddModCharacter("winnick", "MALE", skin_modes)

-- [dst add-on: item trident] Added by `dst add`. Don't edit this block: `dst remove item winnick trident` takes it out.
-- Winnick's trident, a spear-like weapon only Winnick can craft.
-- Its stats, recipe and art: scripts/winnick_trident_def.lua.
-- Change it with: dst add item winnick trident --set damage=45 --set uses=250
do
    local STRINGS = GLOBAL.STRINGS
    local TRIDENT = GLOBAL.require("winnick_trident_def")

    PrefabFiles[#PrefabFiles + 1] = "winnick_trident"

    -- 1 in the starting items (a new character gets them when they first spawn),
    -- and its picture in the lobby.
    local starting_items = GLOBAL.TUNING.GAMEMODE_STARTING_ITEMS.DEFAULT
    local start = starting_items.WINNICK or {}
    starting_items.WINNICK = start
    for _ = 1, 1 do
        start[#start + 1] = TRIDENT.name
    end
    GLOBAL.TUNING.STARTING_ITEM_IMAGE_OVERRIDE[TRIDENT.name] = {
        atlas = TRIDENT.art.atlas or GLOBAL.GetInventoryItemAtlas(TRIDENT.art.image .. ".tex"),
        image = TRIDENT.art.image .. ".tex",
    }

    local function Ingredients(list)
        local ingredients = {}
        for _, entry in ipairs(list) do
            ingredients[#ingredients + 1] = GLOBAL.Ingredient(entry[1], entry[2])
        end
        return ingredients
    end

    -- In Winnick's own crafting tab (and the game's matching tab): only characters with the
    -- owner tag can make it.
    AddCharacterRecipe(TRIDENT.name, Ingredients(TRIDENT.recipe), GLOBAL.TECH.NONE, {
        builder_tag = TRIDENT.owner_tag,
        image = TRIDENT.art.image .. ".tex",
        atlas = TRIDENT.art.atlas,
    }, { "WEAPONS" })

    -- Characters made by tools/dst.py already have the owner tag; this covers any that don't.
    AddPrefabPostInit("winnick", function(inst)
        if GLOBAL.TheWorld.ismastersim and not inst:HasTag(TRIDENT.owner_tag) then
            inst:AddTag(TRIDENT.owner_tag)
        end
    end)

    -- Its name, what the crafting menu says, and what everyone says about it. To give
    -- Winnick a line of their own, add WINNICK_TRIDENT to DESCRIBE in scripts/speech_winnick.lua.
    STRINGS.NAMES.WINNICK_TRIDENT = "Winnick's Trident"
    STRINGS.RECIPE_DESC.WINNICK_TRIDENT = "Three points are better than one."
    if STRINGS.CHARACTERS.GENERIC.DESCRIBE.WINNICK_TRIDENT == nil then
        STRINGS.CHARACTERS.GENERIC.DESCRIBE.WINNICK_TRIDENT = "A sturdy trident. Good for poking things."
    end
end
-- [end add-on: item trident]

-- [dst add-on: item trap_basket] Added by `dst add`. Don't edit this block: `dst remove item winnick trap_basket` takes it out.
-- Winnick's trap basket: the game's Trap, but thrown. Only Winnick can craft it.
-- Its stats, recipe and art: scripts/winnick_trap_basket_def.lua.
-- Change it with: dst add item winnick trap_basket --set range=10
do
    local STRINGS = GLOBAL.STRINGS
    local BASKET = GLOBAL.require("winnick_trap_basket_def")

    PrefabFiles[#PrefabFiles + 1] = "winnick_trap_basket"
    if BASKET.art.minimap_atlas then
        AddMinimapAtlas(BASKET.art.minimap_atlas)
    end

    -- 0 in the starting items (a new character gets them when they first spawn),
    -- and its picture in the lobby.
    local starting_items = GLOBAL.TUNING.GAMEMODE_STARTING_ITEMS.DEFAULT
    local start = starting_items.WINNICK or {}
    starting_items.WINNICK = start
    for _ = 1, 0 do
        start[#start + 1] = BASKET.name
    end
    GLOBAL.TUNING.STARTING_ITEM_IMAGE_OVERRIDE[BASKET.name] = {
        atlas = BASKET.art.atlas or GLOBAL.GetInventoryItemAtlas(BASKET.art.image .. ".tex"),
        image = BASKET.art.image .. ".tex",
    }

    local function Ingredients(list)
        local ingredients = {}
        for _, entry in ipairs(list) do
            ingredients[#ingredients + 1] = GLOBAL.Ingredient(entry[1], entry[2])
        end
        return ingredients
    end

    -- In Winnick's own crafting tab (and the game's matching tab): only characters with the
    -- owner tag can make it.
    AddCharacterRecipe(BASKET.name, Ingredients(BASKET.recipe), GLOBAL.TECH.NONE, {
        builder_tag = BASKET.owner_tag,
        image = BASKET.art.image .. ".tex",
        atlas = BASKET.art.atlas,
    }, { "TOOLS", "GARDENING" })

    -- Characters made by tools/dst.py already have the owner tag; this covers any that don't.
    AddPrefabPostInit("winnick", function(inst)
        if GLOBAL.TheWorld.ismastersim and not inst:HasTag(BASKET.owner_tag) then
            inst:AddTag(BASKET.owner_tag)
        end
    end)

    -- Its name, what the crafting menu says, and what everyone says about it. To give
    -- Winnick a line of their own, add WINNICK_TRAP_BASKET to DESCRIBE in scripts/speech_winnick.lua.
    STRINGS.NAMES.WINNICK_TRAP_BASKET = "Winnick's Trap Basket"
    STRINGS.RECIPE_DESC.WINNICK_TRAP_BASKET = "A trap you can throw."
    if STRINGS.CHARACTERS.GENERIC.DESCRIBE.WINNICK_TRAP_BASKET == nil then
        STRINGS.CHARACTERS.GENERIC.DESCRIBE.WINNICK_TRAP_BASKET = "A trap with a good throwing arm behind it."
    end
end
-- [end add-on: item trap_basket]

-- [dst add-on: perk fishing] Added by `dst add`. Don't edit this block: `dst remove perk winnick fishing` takes it out.
-- Winnick is a better, faster angler at ponds: while Winnick holds a Fishing Rod, fish
-- bite after 0.4 times the normal wait (0.5 is twice as fast), and each fish caught
-- has a 0.3 chance (0.5 is half the time, 1 is always) of bringing a second
-- one, when Winnick says ANNOUNCE_BONUS_FISH.
-- Ocean fishing (Sea Fishing Rod) is unchanged.
-- Change it with: dst add perk winnick fishing --set wait=0.25 --set bonus_chance=0.5
-- To change the line, set ANNOUNCE_BONUS_FISH in scripts/speech_winnick.lua; the line
-- below only fills it in when the speech file leaves it out.
do
    local G = GLOBAL
    local Lines = G.require("winnick_lines/lines")
    local SPEECH, KEY = "WINNICK", "ANNOUNCE_BONUS_FISH"
    local WAIT, BONUS_CHANCE = 0.4, 0.3

    local speech = G.STRINGS.CHARACTERS.WINNICK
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

    AddPrefabPostInit("winnick", function(inst)
        if G.TheWorld.ismastersim then
            inst:ListenForEvent("equip", OnEquip)
            inst:ListenForEvent("unequip", OnUnequip)
            inst:ListenForEvent("fishingcollect", OnCatch)
        end
    end)
end
-- [end add-on: perk fishing]

-- [dst add-on: perk loves_fish] Added by `dst add`. Don't edit this block: `dst remove perk winnick loves_fish` takes it out.
-- Winnick loves fish: fish, fish meat (raw, cooked or dried) and fish dishes give
-- 1.5 times the usual hunger and sanity (1 is normal), plus 5 more sanity.
-- Only gains grow: a fish food that costs sanity costs no more than usual.
-- Change it with: dst add perk winnick loves_fish --set bonus=2 --set sanity=10
do
    local G = GLOBAL
    local BONUS, SANITY = 1.5, 5
    local INGREDIENTS = G.require("cooking").ingredients

    -- Crock Pot and Portable Crock Pot dishes that need fish (or eel, Wobster or barnacles).
    -- Spiced ones count too: "fishsticks_spice_garlic" is Fish Sticks.
    local FISH_DISHES = {
        fishsticks = true, fishtacos = true, unagi = true, ceviche = true,
        californiaroll = true, seafoodgumbo = true, surfnturf = true,
        lobsterbisque = true, lobsterdinner = true, barnaclepita = true,
        barnaclesushi = true, barnaclinguine = true, barnaclestuffedfishhead = true,
        frogfishbowl = true, moqueca = true,
    }

    -- A fish ingredient for the Crock Pot: fish meat (raw, cooked or dried), eels...
    local function IsFishIngredient(prefab)
        local ingredient = INGREDIENTS[prefab]
        return ingredient ~= nil and ingredient.tags.fish ~= nil
    end

    local function IsFishDish(prefab)
        local dish = prefab:gsub("_spice_%w+$", "")
        return FISH_DISHES[dish] == true
    end

    local function IsFish(food)
        return food:HasAnyTag("fish", "fishmeat") or IsFishIngredient(food.prefab) or IsFishDish(food.prefab)
    end

    local function More(value)
        return math.max(value, value * BONUS)
    end

    local function Unchanged(_, health, hunger, sanity)
        return health, hunger, sanity
    end

    -- The eater's custom_stats_mod_fn sees every food's health, hunger and sanity just
    -- before they're applied. Any earlier one (from the prefab file) still runs first.
    local function WithFishBonus(earlier)
        return function(inst, health, hunger, sanity, food, feeder)
            health, hunger, sanity = earlier(inst, health, hunger, sanity, food, feeder)
            if IsFish(food) then
                hunger, sanity = More(hunger), More(sanity) + SANITY
            end
            return health, hunger, sanity
        end
    end

    AddPrefabPostInit("winnick", function(inst)
        if G.TheWorld.ismastersim then
            local eater = inst.components.eater
            eater.custom_stats_mod_fn = WithFishBonus(eater.custom_stats_mod_fn or Unchanged)
        end
    end)
end
-- [end add-on: perk loves_fish]

-- [dst add-on: perk fish_slap] Added by `dst add`. Don't edit this block: `dst remove perk winnick fish_slap` takes it out.
-- Winnick can hold a live fish (pond fish, eel or any sea fish) in the hand slot and slap
-- with it: 20 damage a hit (a spear does 34), and each hit uses up 0.05
-- of its freshness (1 is all of it). Only characters with this perk can hold fish; for
-- everyone else fish are just food, as usual. Picking one up says ANNOUNCE_FISH_SLAP_EQUIP.
-- A fish that spoils in hand turns into fish meat in the inventory, as usual.
-- Change it with: dst add perk winnick fish_slap --set damage=30 --set spoil_per_hit=0.1
-- To change the line, set ANNOUNCE_FISH_SLAP_EQUIP in scripts/speech_winnick.lua; the line
-- below only fills it in when the speech file leaves it out.
do
    local G = GLOBAL
    local Lines = G.require("winnick_lines/lines")
    local KEY = "ANNOUNCE_FISH_SLAP_EQUIP"
    -- Every character with this perk gets this tag; fish can be held only by players
    -- with it. If two characters have the perk, the first one loaded sets the damage.
    local TAG = "fish_slapper"
    local DAMAGE, SPOIL_PER_HIT = 20, 0.05

    -- ART SWAP POINT: what the fish looks like in hand. "fish01" is the pond fish the game
    -- shows in a player's hand when they catch one; pond fish and eels use their own
    -- (fish.build is "fish01" or "eel01"), sea fish borrow the pond fish's. Change the
    -- build and symbol here to draw something else.
    local HAND_ART = { build = "fish01", symbol = "fish01" }

    local speech = G.STRINGS.CHARACTERS.WINNICK
    if speech[KEY] == nil then
        speech[KEY] = { "Behold, my finest catch!", "Fresh from the water, and ready to slap." }
    end

    -- The live fish: pond fish and eels, and every sea fish caught with a sea fishing rod.
    local FISH = { "pondfish", "pondeel" }
    for _, def in pairs(G.require("prefabs/oceanfishdef").fish) do
        FISH[#FISH + 1] = def.prefab .. "_inv"
    end

    local function OnEquip(fish, owner)
        owner.AnimState:OverrideSymbol("swap_object", fish.build or HAND_ART.build, HAND_ART.symbol)
        owner.AnimState:Show("ARM_carry")
        owner.AnimState:Hide("ARM_normal")
        Lines.Say(owner, string.upper(owner.prefab), KEY)
    end

    local function OnUnequip(_, owner)
        owner.AnimState:Hide("ARM_carry")
        owner.AnimState:Show("ARM_normal")
    end

    local function OnHit(fish)
        fish.components.perishable:ReducePercent(SPOIL_PER_HIT)
    end

    -- Adds a hand slot and a weapon; eating, cooking, perishing and trading stay as they are.
    local function MakeSlapper(fish)
        local equippable = fish:AddComponent("equippable")
        equippable.restrictedtag = TAG
        equippable:SetOnEquip(OnEquip)
        equippable:SetOnUnequip(OnUnequip)
        local weapon = fish:AddComponent("weapon")
        weapon:SetDamage(DAMAGE)
        weapon:SetOnAttack(OnHit)
    end

    local function FishPostInit(fish)
        if G.TheWorld.ismastersim and fish.components.equippable == nil then
            MakeSlapper(fish)
        end
    end

    for _, prefab in ipairs(FISH) do
        AddPrefabPostInit(prefab, FishPostInit)
    end

    AddPrefabPostInit("winnick", function(inst)
        if G.TheWorld.ismastersim then
            inst:AddTag(TAG)
        end
    end)
end
-- [end add-on: perk fish_slap]
