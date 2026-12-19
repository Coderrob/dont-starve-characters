-- {{name}}'s rock disguise: a hat only {{name}} can craft. Using it hides its wearer, like the
-- Bush Hat, as long as they carry {{rocks}} Rocks (they aren't used up).
-- Its settings, recipe and art: scripts/{{id}}_rock_disguise_def.lua.
-- Change it with: dst add item {{id}} rock_disguise --set rocks=5
do
    local STRINGS = GLOBAL.STRINGS
    local DISGUISE = GLOBAL.require("{{id}}_rock_disguise_def")

    PrefabFiles[#PrefabFiles + 1] = "{{id}}_rock_disguise"

    -- {{start}} in the starting items (a new character gets them when they first spawn),
    -- and its picture in the lobby.
    local starting_items = GLOBAL.TUNING.GAMEMODE_STARTING_ITEMS.DEFAULT
    local start = starting_items.{{ID}} or {}
    starting_items.{{ID}} = start
    for _ = 1, {{start}} do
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

    -- In {{name}}'s own crafting tab (and the game's matching tab): only characters with the
    -- owner tag can make it.
    AddCharacterRecipe(DISGUISE.name, Ingredients(DISGUISE.recipe), GLOBAL.TECH.NONE, {
        builder_tag = DISGUISE.owner_tag,
        image = DISGUISE.art.image .. ".tex",
        atlas = DISGUISE.art.atlas,
    }, { "CLOTHING" })

    -- Characters made by tools/dst.py already have the owner tag; this covers any that don't.
    AddPrefabPostInit("{{id}}", function(inst)
        if GLOBAL.TheWorld.ismastersim and not inst:HasTag(DISGUISE.owner_tag) then
            inst:AddTag(DISGUISE.owner_tag)
        end
    end)

    -- Its name, what the crafting menu says, and what everyone says about it.
    STRINGS.NAMES.{{ID}}_ROCK_DISGUISE = "{{name}}'s Rock Disguise"
    STRINGS.RECIPE_DESC.{{ID}}_ROCK_DISGUISE = "Nothing to see here. Just a rock."

    local function Default(lines, key, value)
        if lines[key] == nil then
            lines[key] = value
        end
    end

    Default(STRINGS.CHARACTERS.GENERIC.DESCRIBE, "{{ID}}_ROCK_DISGUISE", "That rock is looking at me.")
    -- Said when trying to hide without enough Rocks. To change {{name}}'s line, set
    -- ANNOUNCE_NEED_ROCKS in scripts/speech_{{id}}.lua; this only fills it in if it's missing.
    Default(STRINGS.CHARACTERS.GENERIC, DISGUISE.need_rocks_line, "I need {{rocks}} rocks to hide behind.")
    Default(STRINGS.CHARACTERS.{{ID}}, DISGUISE.need_rocks_line, "I need {{rocks}} rocks to hide behind.")
end
