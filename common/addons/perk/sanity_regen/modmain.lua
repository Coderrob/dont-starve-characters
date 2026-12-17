-- {{name}} regains {{points}} sanity a minute, all the time.
-- Change it with: dst add perk {{id}} sanity_regen --set points=4
AddPrefabPostInit("{{id}}", function(inst)
    if GLOBAL.TheWorld.ismastersim then
        inst.components.sanity.externalmodifiers:SetModifier(inst, {{points}} / 60, "{{id}}_perk_sanity_regen")
    end
end)
