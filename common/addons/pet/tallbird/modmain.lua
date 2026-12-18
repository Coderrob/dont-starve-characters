-- {{name}}'s pet Tallbird. It eats only rot, guards {{name}}, and turns back into
-- its egg if it dies. Its definition: scripts/{{id}}_tallbird_def.lua.
-- To change what {{name}} says about it, set these keys in scripts/speech_{{id}}.lua;
-- the lines below only fill in keys the speech file leaves out.
do
    local STRINGS, TUNING, require = GLOBAL.STRINGS, GLOBAL.TUNING, GLOBAL.require
    local TALLBIRD = require("{{id}}_tallbird_def")
    local EGG = TALLBIRD.egg.name

    PrefabFiles[#PrefabFiles + 1] = "{{id}}_tallbird"

    -- The egg, and a little rot to feed the baby until food starts spoiling. A player
    -- who already has a pet or egg doesn't keep the new egg (see starter.lua).
    local starting_items = TUNING.GAMEMODE_STARTING_ITEMS.DEFAULT
    local start = starting_items.{{ID}} or {}
    starting_items.{{ID}} = start
    for _, item in ipairs({ EGG, "spoiled_food", "spoiled_food", "spoiled_food", "spoiled_food" }) do
        start[#start + 1] = item
    end
    -- The egg's picture in the lobby: the game's own Tallbird Egg.
    TUNING.STARTING_ITEM_IMAGE_OVERRIDE[EGG] = {
        atlas = GLOBAL.GetInventoryItemAtlas("tallbirdegg.tex", true) or "images/inventoryimages3.xml",
        image = "tallbirdegg.tex",
    }

    -- Old saves get the egg once; the owner gets the tag the pet looks for.
    AddPrefabPostInit("{{id}}", require("{{id}}_petkit/starter").OwnerPostInit(TALLBIRD))

    -- Names, and what everyone says about it.
    STRINGS.NAMES.{{ID}}_TALLBIRDEGG = "{{name}}'s Tallbird Egg"
    STRINGS.NAMES.{{ID}}_SMALLBIRD = "{{name}}'s Baby Tallbird"
    STRINGS.NAMES.{{ID}}_TEENBIRD = "{{name}}'s Teen Tallbird"
    STRINGS.NAMES.{{ID}}_TALLBIRD = "{{name}}'s Tallbird"

    local function Default(lines, key, value)
        if lines[key] == nil then
            lines[key] = value
        end
    end

    local generic = STRINGS.CHARACTERS.GENERIC.DESCRIBE
    Default(generic, "{{ID}}_TALLBIRDEGG", {
        GENERIC = "It's {{name}}'s. It only hatches for {{name}}.",
        HATCHING = "Something's moving in there.",
    })
    Default(generic, "{{ID}}_SMALLBIRD", {
        GENERIC = "It thinks {{name}} is its parent.",
        HUNGRY = "It's peeping for rot.",
        STARVING = "That bird needs rot, and fast.",
    })
    Default(generic, "{{ID}}_TEENBIRD", {
        GENERIC = "It still follows {{name}} everywhere.",
        HUNGRY = "It's peeping for rot.",
        STARVING = "That bird needs rot, and fast.",
    })
    Default(generic, "{{ID}}_TALLBIRD", {
        GENERIC = "A full-grown Tallbird, and {{name}}'s bodyguard.",
        HUNGRY = "It's peeping for rot.",
        STARVING = "That bird needs rot, and fast.",
    })

    local speech = STRINGS.CHARACTERS.{{ID}}
    Default(speech, "ANNOUNCE_PET_HATCH", { "It hatched! Hello, little one!" })
    Default(speech, "ANNOUNCE_PET_EGG", { "Back in your egg. I'll keep you warm." })
    Default(speech, "ANNOUNCE_PET_FULL", { "Full already? I'll save it for later." })
    Default(speech, "DESCRIBE", {})
    local mine = speech.DESCRIBE
    Default(mine, "{{ID}}_TALLBIRDEGG", {
        GENERIC = "My pet's egg. If I stay next to it, it'll hatch.",
        HATCHING = "It's wiggling! Almost there!",
    })
    Default(mine, "{{ID}}_SMALLBIRD", {
        GENERIC = "My baby Tallbird. It follows me everywhere.",
        HUNGRY = "It's hungry. It only eats rot.",
        STARVING = "It's starving! I need to find rot, quick.",
    })
    Default(mine, "{{ID}}_TEENBIRD", {
        GENERIC = "My Tallbird is growing up fast.",
        HUNGRY = "It's hungry. Time to find some rot.",
        STARVING = "It's starving! I need to find rot, quick.",
    })
    Default(mine, "{{ID}}_TALLBIRD", {
        GENERIC = "My Tallbird, all grown up. It still looks out for me.",
        HUNGRY = "It's hungry. Time to find some rot.",
        STARVING = "It's starving! I need to find rot, quick.",
    })
end
