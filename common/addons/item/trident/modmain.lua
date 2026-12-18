-- {{name}}'s trident, a spear-like weapon only {{name}} can craft.
-- Its stats, recipe and art: scripts/{{id}}_trident_def.lua.
-- Change it with: dst add item {{id}} trident --set damage=45 --set uses=250
do
    local STRINGS = GLOBAL.STRINGS
    local TRIDENT = GLOBAL.require("{{id}}_trident_def")

    PrefabFiles[#PrefabFiles + 1] = "{{id}}_trident"

    local function Ingredients(list)
        local ingredients = {}
        for _, entry in ipairs(list) do
            ingredients[#ingredients + 1] = GLOBAL.Ingredient(entry[1], entry[2])
        end
        return ingredients
    end

    -- In {{name}}'s own crafting tab: only characters with the owner tag can make it.
    AddCharacterRecipe(TRIDENT.name, Ingredients(TRIDENT.recipe), GLOBAL.TECH.NONE, {
        builder_tag = TRIDENT.owner_tag,
        image = TRIDENT.art.image .. ".tex",
        atlas = TRIDENT.art.atlas,
    })

    -- Characters made by tools/dst.py already have the owner tag; this covers any that don't.
    AddPrefabPostInit("{{id}}", function(inst)
        if GLOBAL.TheWorld.ismastersim and not inst:HasTag(TRIDENT.owner_tag) then
            inst:AddTag(TRIDENT.owner_tag)
        end
    end)

    -- Its name, what the crafting menu says, and what everyone says about it. To give
    -- {{name}} a line of their own, add {{ID}}_TRIDENT to DESCRIBE in scripts/speech_{{id}}.lua.
    STRINGS.NAMES.{{ID}}_TRIDENT = "{{name}}'s Trident"
    STRINGS.RECIPE_DESC.{{ID}}_TRIDENT = "Three points are better than one."
    if STRINGS.CHARACTERS.GENERIC.DESCRIBE.{{ID}}_TRIDENT == nil then
        STRINGS.CHARACTERS.GENERIC.DESCRIBE.{{ID}}_TRIDENT = "A sturdy trident. Good for poking things."
    end
end
