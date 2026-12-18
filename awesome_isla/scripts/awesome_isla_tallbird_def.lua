-- Isla's pet Tallbird: its definition, used by its prefabs
-- (scripts/prefabs/awesome_isla_tallbird.lua) and by the pet block in modmain.lua, so the two
-- always agree. Made by `dst add pet awesome_isla`.
--
-- The bird thinks Isla is its parent. It follows Isla, eats only rot, and fights
-- anything that picks on Isla. It grows from a baby to a teen to a full Tallbird, and
-- stays friendly the whole time. If it dies it turns straight back into an egg, and the
-- egg hatches a new baby once Isla has stayed next to it for a little while.
--
-- Change its stats, foods and lines here. How a pet behaves lives in scripts/awesome_isla_petkit/
-- (a copy of common/lua/petkit; its README.md lists every field). It reuses the game's own
-- Tallbird art and animations, so the wild Tallbirds (and anyone else's Smallbird) work
-- exactly as before.

local Lines = require "awesome_isla_lines/lines"

local EGG = "awesome_isla_tallbirdegg"
local BABY = "awesome_isla_smallbird"
local TEEN = "awesome_isla_teenbird"
local ADULT = "awesome_isla_tallbird"

local DAY = TUNING.TOTAL_DAY_TIME

-------------------------------------------------------------------------------------------
-- Art: the game's own Smallbird, Teenbird and Tallbird. Their stategraphs (SGsmallbird,
-- SGtallbird) have the "idle" and "growup" states the kit uses by default, and hit
-- effects show on the "head" symbol.

local function BabyArt(inst)
  MakeCharacterPhysics(inst, 10, .25)
  inst.AnimState:SetBank("smallbird")
  inst.AnimState:SetBuild("smallbird_basic")
  inst.AnimState:PlayAnimation("idle")
  inst.DynamicShadow:SetSize(1.25, .75)
end

local function TeenArt(inst)
  MakeCharacterPhysics(inst, 10, .25)
  inst.Physics:SetCylinder(.5, 1)
  inst.AnimState:SetBank("tallbird")
  inst.AnimState:SetBuild("tallbird_teen_build")
  inst.AnimState:PlayAnimation("idle")
  inst.AnimState:Hide("beakfull")
  inst.Transform:SetScale(.8, .8, .8)
  inst.DynamicShadow:SetSize(2.75, 1)
end

local function AdultArt(inst)
  MakeCharacterPhysics(inst, 10, .5)
  inst.AnimState:SetBank("tallbird")
  inst.AnimState:SetBuild("ds_tallbird_basic")
  inst.AnimState:PlayAnimation("idle")
  inst.AnimState:Hide("beakfull")
  inst.DynamicShadow:SetSize(2.75, 1)
end

local function SmallBody(inst)
  MakeSmallBurnableCharacter(inst, "head")
  MakeSmallFreezableCharacter(inst, "head")
end

local function TeenBody(inst)
  MakeLargeBurnableCharacter(inst, "head")
  MakeMediumFreezableCharacter(inst, "head")
end

local function AdultBody(inst)
  inst.override_combat_fx_height = "high"
  MakeLargeBurnableCharacter(inst, "head")
  MakeLargeFreezableCharacter(inst, "head")
end

-------------------------------------------------------------------------------------------
-- The definition
--
-- Health and damage follow the game's own birds. Rot is scarce early on (most food takes
-- days to spoil), so every stage needs about one rot a day and takes a while to starve.
-- food_hunger: hunger one rot fills. food_heal: share of max health one rot heals.
-- follow: how close it keeps to Isla (min, target, max).

local TALLBIRD = {
  owner_tag = "awesome_isla",
  pet_tag = "awesome_isla_pet",

  say = Lines.Sayer("AWESOME_ISLA"),
  speech = {
    hatch = "ANNOUNCE_PET_HATCH",
    reborn = "ANNOUNCE_PET_EGG",
    full = "ANNOUNCE_PET_FULL",
  },

  -- Only rot: Rot, Rotten Eggs and spoiled fish all carry the game's "spoiledfood" tag.
  -- They are "GENERIC" food, like lots of things, so the tag narrows it down to rot.
  food_tags = { "spoiledfood" },
  food_types = { FOODTYPE.GENERIC },

  reborn_fx = "small_puff",
  guard = { defend_dist = 12, give_up_dist = 20 },
  -- How long it chases one target, and how far from where it started before it gives up.
  chase = { max_time = 8, give_up_dist = 15 },
  -- It can't follow Isla onto a boat. Farther away than this, it waits for Isla:
  -- it doesn't get hungry or grow until Isla is back.
  leash_dist = 30,

  egg = {
    name = EGG,
    hatches = BABY,
    hatch_state = "hatch",
    hatch_time = 30, -- seconds Isla stays next to it on the ground
    near_dist = 8,
    bank = "egg",
    build = "tallbird_egg",
    image = "tallbirdegg",
    anims = { rest = "egg", start = "crack", warm = "idle_happy" },
    float_offset = 0.1,
    float_scale = 0.75,
    deps = { BABY, "tallbirdegg" },
  },

  stages = {
    [BABY] = {
      art = BabyArt,
      master = SmallBody,
      tags = { "smallcreature", "smallbird" },
      stategraph = "SGsmallbird",
      grow_state = "growup",
      idle_state = "idle",
      hit_symbol = "head",
      health = TUNING.SMALLBIRD_HEALTH,
      damage = TUNING.SMALLBIRD_DAMAGE,
      attack_period = TUNING.SMALLBIRD_ATTACK_PERIOD,
      range = TUNING.SMALLBIRD_ATTACK_RANGE,
      hunger = 30,
      starve_time = DAY * 3,
      starve_kill_time = DAY / 2,
      food_hunger = 10,
      food_heal = 1,
      walkspeed = 6,
      follow = { 1.5, 2.5, 5 },
      grow_time = DAY * 5,
      next = TEEN,
      deps = { EGG, TEEN, "small_puff", "smallbird" },
    },
    [TEEN] = {
      art = TeenArt,
      master = TeenBody,
      tags = { "smallbird", "teenbird" },
      stategraph = "SGtallbird",
      grow_state = "growup",
      idle_state = "idle",
      hit_symbol = "head",
      health = TUNING.TEENBIRD_HEALTH,
      damage = TUNING.TEENBIRD_DAMAGE,
      attack_period = TUNING.TEENBIRD_ATTACK_PERIOD,
      range = TUNING.TEENBIRD_ATTACK_RANGE,
      hunger = 60,
      starve_time = DAY * 4,
      starve_kill_time = DAY,
      food_hunger = 15,
      food_heal = 0.33,
      walkspeed = 6.5,
      follow = { 2, 3.5, 6 },
      grow_time = DAY * 10,
      next = ADULT,
      deps = { EGG, ADULT, "small_puff", "teenbird" },
    },
    [ADULT] = {
      art = AdultArt,
      master = AdultBody,
      -- "tallbird": wild Tallbirds leave it alone, as they do each other.
      tags = { "largecreature", "tallbird" },
      stategraph = "SGtallbird",
      idle_state = "idle",
      hit_symbol = "head",
      health = TUNING.TALLBIRD_HEALTH,
      damage = TUNING.TALLBIRD_DAMAGE,
      attack_period = TUNING.TALLBIRD_ATTACK_PERIOD,
      range = TUNING.TALLBIRD_ATTACK_RANGE,
      hunger = 100,
      starve_time = DAY * 5,
      starve_kill_time = DAY,
      food_hunger = 20,
      food_heal = 0.25,
      walkspeed = 7,
      follow = { 2.5, 4, 7 },
      deps = { EGG, "small_puff", "tallbird" },
    },
  },
}

return TALLBIRD
