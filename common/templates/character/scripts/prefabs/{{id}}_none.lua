-- {{full_name}}'s base skin

local assets =
{
  Asset("ANIM", "anim/{{id}}.zip"),
  Asset("ANIM", "anim/ghost_{{id}}_build.zip"),
}

local skins =
{
  normal_skin = "{{id}}",
  ghost_skin = "ghost_{{id}}_build",
}

return CreatePrefabSkin("{{id}}_none",
  {
    base_prefab = "{{id}}",
    type = "base",
    assets = assets,
    skins = skins,
    skin_tags = { "{{ID}}", "CHARACTER", "BASE" },
    build_name_override = "{{id}}",
    rarity = "Character",
  })
