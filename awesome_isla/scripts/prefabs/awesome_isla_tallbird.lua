-- Isla's pet Tallbird's prefabs: its egg, and the baby, teen and adult that hatch and
-- grow from it. Its definition (stats, art and lines) is in scripts/awesome_isla_tallbird_def.lua.
-- Made by `python tools/dst.py add pet awesome_isla --preset tallbird`.

local TALLBIRD = require "awesome_isla_tallbird_def"
local Egg = require "awesome_isla_petkit/egg"
local Pet = require "awesome_isla_petkit/pet"

return Egg.Make(TALLBIRD),
  Pet.MakeStage(TALLBIRD, "awesome_isla_smallbird"),
  Pet.MakeStage(TALLBIRD, "awesome_isla_teenbird"),
  Pet.MakeStage(TALLBIRD, "awesome_isla_tallbird")
