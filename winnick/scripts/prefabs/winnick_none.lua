-- Winnick's base skin

local assets =
{
  Asset("ANIM", "anim/winnick.zip"),
  Asset("ANIM", "anim/ghost_winnick_build.zip"),
}

local skins =
{
  normal_skin = "winnick",
  ghost_skin = "ghost_winnick_build",
}

return CreatePrefabSkin("winnick_none",
  {
    base_prefab = "winnick",
    type = "base",
    assets = assets,
    skins = skins,
    skin_tags = { "WINNICK", "CHARACTER", "BASE" },
    build_name_override = "winnick",
    rarity = "Character",
  })
