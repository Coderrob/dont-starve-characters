-- {{name}} loves fish: fish, fish meat (raw, cooked or dried) and fish dishes give
-- {{bonus}} times the usual hunger and sanity (1 is normal), plus {{sanity}} more sanity.
-- Only gains grow: a fish food that costs sanity costs no more than usual.
-- Change it with: dst add perk {{id}} loves_fish --set bonus=2 --set sanity=10
do
    local G = GLOBAL
    local BONUS, SANITY = {{bonus}}, {{sanity}}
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

    AddPrefabPostInit("{{id}}", function(inst)
        if G.TheWorld.ismastersim then
            local eater = inst.components.eater
            eater.custom_stats_mod_fn = WithFishBonus(eater.custom_stats_mod_fn or Unchanged)
        end
    end)
end
