-- {{name}} gets hungry at {{rate}} times the normal speed (1 is normal).
-- Change it with: dst add perk {{id}} hunger_rate --set rate=0.5
AddPrefabPostInit("{{id}}", function(inst)
    if GLOBAL.TheWorld.ismastersim then
        inst.components.hunger.burnratemodifiers:SetModifier(inst, {{rate}}, "{{id}}_perk_hunger_rate")
    end
end)
