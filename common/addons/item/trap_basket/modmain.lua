-- {{name}}'s trap basket: the game's Trap, but thrown. Only {{name}} can craft it.
-- Its stats, recipe and art: scripts/{{id}}_trap_basket_def.lua.
-- Change it with: dst add item {{id}} trap_basket --set range=10
do
    local STRINGS = GLOBAL.STRINGS
    local BASKET = GLOBAL.require("{{id}}_trap_basket_def")

    PrefabFiles[#PrefabFiles + 1] = "{{id}}_trap_basket"
    if BASKET.art.minimap_atlas then
        AddMinimapAtlas(BASKET.art.minimap_atlas)
    end

    -- {{start}} in the starting items (a new character gets them when they first spawn),
    -- and its picture in the lobby.
    local starting_items = GLOBAL.TUNING.GAMEMODE_STARTING_ITEMS.DEFAULT
    local start = starting_items.{{ID}} or {}
    starting_items.{{ID}} = start
    for _ = 1, {{start}} do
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

    -- In {{name}}'s own crafting tab (and the game's matching tab): only characters with the
    -- owner tag can make it.
    AddCharacterRecipe(BASKET.name, Ingredients(BASKET.recipe), GLOBAL.TECH.NONE, {
        builder_tag = BASKET.owner_tag,
        image = BASKET.art.image .. ".tex",
        atlas = BASKET.art.atlas,
    }, { "TOOLS", "GARDENING" })

    -- Characters made by tools/dst.py already have the owner tag; this covers any that don't.
    AddPrefabPostInit("{{id}}", function(inst)
        if GLOBAL.TheWorld.ismastersim and not inst:HasTag(BASKET.owner_tag) then
            inst:AddTag(BASKET.owner_tag)
        end
    end)

    -- Its name, what the crafting menu says, and what everyone says about it. To give
    -- {{name}} a line of their own, add {{ID}}_TRAP_BASKET to DESCRIBE in scripts/speech_{{id}}.lua.
    STRINGS.NAMES.{{ID}}_TRAP_BASKET = "{{name}}'s Trap Basket"
    STRINGS.RECIPE_DESC.{{ID}}_TRAP_BASKET = "A trap you can throw."
    if STRINGS.CHARACTERS.GENERIC.DESCRIBE.{{ID}}_TRAP_BASKET == nil then
        STRINGS.CHARACTERS.GENERIC.DESCRIBE.{{ID}}_TRAP_BASKET = "A trap with a good throwing arm behind it."
    end
end
