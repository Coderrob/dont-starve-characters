-- {{name}} loses sanity {{multiplier}} times as fast as normal in the dark: at dusk, at
-- night and in caves (light nearby still helps; 1 is normal). It multiplies the game's
-- own dark drain (the sanity component's night_drain_mult), so it adds to any change
-- made in the character's prefab file.
-- Change it with: dst add perk {{id}} afraid_of_dark --set multiplier=3
AddPrefabPostInit("{{id}}", function(inst)
    if GLOBAL.TheWorld.ismastersim then
        local sanity = inst.components.sanity
        sanity.night_drain_mult = sanity.night_drain_mult * {{multiplier}}
    end
end)
