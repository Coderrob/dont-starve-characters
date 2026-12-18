-- {{name}} can hold a live fish (pond fish, eel or any sea fish) in the hand slot and slap
-- with it: {{damage}} damage a hit (a spear does 34), and each hit uses up {{spoil_per_hit}}
-- of its freshness (1 is all of it). Only characters with this perk can hold fish; for
-- everyone else fish are just food, as usual. Picking one up says ANNOUNCE_FISH_SLAP_EQUIP.
-- A fish that spoils in hand turns into fish meat in the inventory, as usual.
-- Change it with: dst add perk {{id}} fish_slap --set damage=30 --set spoil_per_hit=0.1
-- To change the line, set ANNOUNCE_FISH_SLAP_EQUIP in scripts/speech_{{id}}.lua; the line
-- below only fills it in when the speech file leaves it out.
do
    local G = GLOBAL
    local Lines = G.require("{{id}}_lines/lines")
    local KEY = "ANNOUNCE_FISH_SLAP_EQUIP"
    -- Every character with this perk gets this tag; fish can be held only by players
    -- with it. If two characters have the perk, the first one loaded sets the damage.
    local TAG = "fish_slapper"
    local DAMAGE, SPOIL_PER_HIT = {{damage}}, {{spoil_per_hit}}

    -- ART SWAP POINT: what the fish looks like in hand. "fish01" is the pond fish the game
    -- shows in a player's hand when they catch one; pond fish and eels use their own
    -- (fish.build is "fish01" or "eel01"), sea fish borrow the pond fish's. Change the
    -- build and symbol here to draw something else.
    local HAND_ART = { build = "fish01", symbol = "fish01" }

    local speech = G.STRINGS.CHARACTERS.{{ID}}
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

    AddPrefabPostInit("{{id}}", function(inst)
        if G.TheWorld.ismastersim then
            inst:AddTag(TAG)
        end
    end)
end
