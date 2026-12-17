-- {{name}}'s pet Tallbird's prefabs: its egg, and the baby, teen and adult that hatch and
-- grow from it. Its definition (stats, art and lines) is in scripts/{{id}}_tallbird_def.lua.
-- Made by `python tools/dst.py add pet {{id}} --preset tallbird`.

local TALLBIRD = require "{{id}}_tallbird_def"
local Egg = require "{{id}}_petkit/egg"
local Pet = require "{{id}}_petkit/pet"

return Egg.Make(TALLBIRD),
  Pet.MakeStage(TALLBIRD, "{{id}}_smallbird"),
  Pet.MakeStage(TALLBIRD, "{{id}}_teenbird"),
  Pet.MakeStage(TALLBIRD, "{{id}}_tallbird")
