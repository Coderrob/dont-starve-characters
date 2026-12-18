-- {{name}} blocks {{share}} of every hit, like light armor (0 blocks nothing).
-- Change it with: dst add perk {{id}} armor --set share=0.3
AddPrefabPostInit("{{id}}", function(inst)
    if GLOBAL.TheWorld.ismastersim then
        inst.components.health.externalabsorbmodifiers:SetModifier(inst, {{share}}, "{{id}}_perk_armor")
    end
end)
