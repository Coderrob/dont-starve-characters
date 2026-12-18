-- Watniss's base skin

local assets =
{
  Asset("ANIM", "anim/watniss.zip"),
  Asset("ANIM", "anim/ghost_watniss_build.zip"),
}

local skins =
{
  normal_skin = "watniss",
  ghost_skin = "ghost_watniss_build",
}

return CreatePrefabSkin("watniss_none",
  {
    base_prefab = "watniss",
    type = "base",
    assets = assets,
    skins = skins,
    skin_tags = { "WATNISS", "CHARACTER", "BASE" },
    build_name_override = "watniss",
    rarity = "Character",
  })
