-- {{name}}'s bow, arrows and quiver, which only {{name}} can craft. Wear the quiver, hold the
-- bow, and each shot takes one arrow from the quiver. Arrows hit harder up close.
-- Their stats, recipes and art: scripts/{{id}}_bow_def.lua.
-- Change them with: dst add item {{id}} bow --set range=14 --set close_bonus=0.5
do
    local STRINGS = GLOBAL.STRINGS
    local BOW = GLOBAL.require("{{id}}_bow_def")

    PrefabFiles[#PrefabFiles + 1] = "{{id}}_bow"

    -- The quiver's window and what it holds, for the server and every client.
    GLOBAL.require("containers").params[BOW.quiver.name] = BOW.quiver.container

    -- The game gives this list once on initial spawn and stacks identical arrows.
    local starting_items = GLOBAL.TUNING.GAMEMODE_STARTING_ITEMS.DEFAULT
    local start = starting_items.{{ID}} or {}
    starting_items.{{ID}} = start
    local function StartingItem(item, art, count)
        for _ = 1, count do
            start[#start + 1] = item.name
        end
        GLOBAL.TUNING.STARTING_ITEM_IMAGE_OVERRIDE[item.name] = {
            atlas = art.atlas or GLOBAL.GetInventoryItemAtlas(art.image .. ".tex"),
            image = art.image .. ".tex",
        }
    end

    StartingItem(BOW.bow, BOW.art.bow, {{start}})
    StartingItem(BOW.quiver, BOW.art.quiver, {{start_quiver}})
    StartingItem(BOW.arrow, BOW.art.arrow, {{start_arrows}})

    local function Ingredients(list)
        local ingredients = {}
        for _, entry in ipairs(list) do
            ingredients[#ingredients + 1] = GLOBAL.Ingredient(entry[1], entry[2])
        end
        return ingredients
    end

    -- In {{name}}'s own crafting tab (and the game's matching tabs): only characters with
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
    AddPrefabPostInit("{{id}}", function(inst)
        if GLOBAL.TheWorld.ismastersim and not inst:HasTag(BOW.owner_tag) then
            inst:AddTag(BOW.owner_tag)
        end
    end)

    -- Their names, what the crafting menu says, and what everyone says about them. To give
    -- {{name}} lines of their own, add these keys to DESCRIBE in scripts/speech_{{id}}.lua.
    STRINGS.NAMES.{{ID}}_BOW = "{{name}}'s Bow"
    STRINGS.NAMES.{{ID}}_ARROW = "{{name}}'s Arrow"
    STRINGS.NAMES.{{ID}}_QUIVER = "{{name}}'s Quiver"
    STRINGS.NAMES.{{ID}}_ARROW_SHOT = "{{name}}'s Arrow"
    STRINGS.RECIPE_DESC.{{ID}}_BOW = "Shoots arrows from a worn quiver."
    STRINGS.RECIPE_DESC.{{ID}}_ARROW = "Sharp, straight and feathered."
    STRINGS.RECIPE_DESC.{{ID}}_QUIVER = "Keeps arrows close at hand."

    local function Default(lines, key, value)
        if lines[key] == nil then
            lines[key] = value
        end
    end

    local generic = STRINGS.CHARACTERS.GENERIC.DESCRIBE
    Default(generic, "{{ID}}_BOW", "It needs arrows in a quiver to be any use.")
    Default(generic, "{{ID}}_ARROW", "Pointy at one end, feathery at the other.")
    Default(generic, "{{ID}}_QUIVER", "A bag for arrows, and only arrows.")
end
