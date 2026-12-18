-- Wheeta's base skin

local assets =
{
  Asset("ANIM", "anim/wheeta.zip"),
  Asset("ANIM", "anim/ghost_wheeta_build.zip"),
}

local skins =
{
  normal_skin = "wheeta",
  ghost_skin = "ghost_wheeta_build",
}

return CreatePrefabSkin("wheeta_none",
  {
    base_prefab = "wheeta",
    type = "base",
    assets = assets,
    skins = skins,
    skin_tags = { "WHEETA", "CHARACTER", "BASE" },
    build_name_override = "wheeta",
    rarity = "Character",
  })
