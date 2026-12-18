-- Dr Wholly's base skin

local assets =
{
  Asset("ANIM", "anim/dr_wholly.zip"),
  Asset("ANIM", "anim/ghost_dr_wholly_build.zip"),
}

local skins =
{
  normal_skin = "dr_wholly",
  ghost_skin = "ghost_dr_wholly_build",
}

return CreatePrefabSkin("dr_wholly_none",
  {
    base_prefab = "dr_wholly",
    type = "base",
    assets = assets,
    skins = skins,
    skin_tags = { "DR_WHOLLY", "CHARACTER", "BASE" },
    build_name_override = "dr_wholly",
    rarity = "Character",
  })
