-- {{name}}'s stale baguette, a spear-like weapon {{name}} starts with ({{start}}) and only {{name}} can craft.
-- Its stats, recipe and art: scripts/{{id}}_baguette_def.lua.
-- Change it with: dst add item {{id}} baguette --set damage=60 --set uses=100
do
    local STRINGS = GLOBAL.STRINGS
    local BAGUETTE = GLOBAL.require("{{id}}_baguette_def")
    local ART = BAGUETTE.art

    PrefabFiles[#PrefabFiles + 1] = "{{id}}_baguette"

    -- {{start}} in the starting items (a new character gets them when they first spawn),
    -- and its picture in the lobby.
    local starting_items = GLOBAL.TUNING.GAMEMODE_STARTING_ITEMS.DEFAULT
    local start = starting_items.{{ID}} or {}
    starting_items.{{ID}} = start
    for _ = 1, {{start}} do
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

    -- In {{name}}'s own crafting tab (and the game's matching tab): only characters with the
    -- owner tag can make it.
    AddCharacterRecipe(BAGUETTE.name, Ingredients(BAGUETTE.recipe), GLOBAL.TECH.NONE, {
        builder_tag = BAGUETTE.owner_tag,
        image = ART.image .. ".tex",
        atlas = ART.atlas,
    }, { "WEAPONS" })

    -- Characters made by tools/dst.py already have the owner tag; this covers any that don't.
    AddPrefabPostInit("{{id}}", function(inst)
        if GLOBAL.TheWorld.ismastersim and not inst:HasTag(BAGUETTE.owner_tag) then
            inst:AddTag(BAGUETTE.owner_tag)
        end
    end)

    -- Its name, what the crafting menu says, and what everyone says about it. To give
    -- {{name}} a line of their own, add {{ID}}_BAGUETTE to DESCRIBE in scripts/speech_{{id}}.lua.
    STRINGS.NAMES.{{ID}}_BAGUETTE = "{{name}}'s Stale Baguette"
    STRINGS.RECIPE_DESC.{{ID}}_BAGUETTE = "Bread so stale it's a weapon."
    if STRINGS.CHARACTERS.GENERIC.DESCRIBE.{{ID}}_BAGUETTE == nil then
        STRINGS.CHARACTERS.GENERIC.DESCRIBE.{{ID}}_BAGUETTE = "Hard as a rock. Don't try to eat it."
    end
end
