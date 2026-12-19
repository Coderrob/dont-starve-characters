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

    -- {{start}} bows in the starting items (a new character gets them when they first spawn),
    -- and its picture in the lobby.
    local starting_items = GLOBAL.TUNING.GAMEMODE_STARTING_ITEMS.DEFAULT
    local start = starting_items.{{ID}} or {}
    starting_items.{{ID}} = start
    for _ = 1, {{start}} do
        start[#start + 1] = BOW.bow.name
    end
    GLOBAL.TUNING.STARTING_ITEM_IMAGE_OVERRIDE[BOW.bow.name] = {
        atlas = BOW.art.bow.atlas or GLOBAL.GetInventoryItemAtlas(BOW.art.bow.image .. ".tex"),
        image = BOW.art.bow.image .. ".tex",
    }

    local function Ingredients(list)
        local ingredients = {}
        for _, entry in ipairs(list) do
            ingredients[#ingredients + 1] = GLOBAL.Ingredient(entry[1], entry[2])
        end
        return ingredients
    end

    -- In {{name}}'s own crafting tab (and the game's matching tabs): only characters with
    -- the owner tag can make them.
    local function Recipe(item, art, makes, filters)
        AddCharacterRecipe(item.name, Ingredients(item.recipe), GLOBAL.TECH.NONE, {
            builder_tag = BOW.owner_tag,
            numtogive = makes,
            image = art.image .. ".tex",
            atlas = art.atlas,
        }, filters)
    end

    Recipe(BOW.bow, BOW.art.bow, 1, { "WEAPONS" })
    Recipe(BOW.arrow, BOW.art.arrow, BOW.arrow.makes, { "WEAPONS" })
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
