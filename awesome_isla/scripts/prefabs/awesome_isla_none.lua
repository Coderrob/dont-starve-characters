-- Awesome Isla's base skin

local assets =
{
  Asset("ANIM", "anim/awesome_isla.zip"),
  Asset("ANIM", "anim/ghost_awesome_isla_build.zip"),
}

local skins =
{
  normal_skin = "awesome_isla",
  ghost_skin = "ghost_awesome_isla_build",
}

return CreatePrefabSkin("awesome_isla_none",
  {
    base_prefab = "awesome_isla",
    type = "base",
    assets = assets,
    skins = skins,
    skin_tags = { "AWESOME_ISLA", "CHARACTER", "BASE" },
    build_name_override = "awesome_isla",
    rarity = "Character",
  })
