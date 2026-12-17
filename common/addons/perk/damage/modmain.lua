-- {{name}} deals {{multiplier}} times the normal damage (1 is normal).
-- Change it with: dst add perk {{id}} damage --set multiplier=1.5
AddPrefabPostInit("{{id}}", function(inst)
    if GLOBAL.TheWorld.ismastersim then
        inst.components.combat.externaldamagemultipliers:SetModifier(inst, {{multiplier}}, "{{id}}_perk_damage")
    end
end)
