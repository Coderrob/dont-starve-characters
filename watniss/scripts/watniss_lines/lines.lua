-- Copied from common/lua/lines/lines.lua by `dst build` and `dst add`. Edit that file, not this copy.
-- Picking and saying a character's lines from STRINGS.CHARACTERS.<CHARACTER>.
-- Every function here only reads its arguments and STRINGS; none of them changes either.
-- CHARACTER is the speech table's name, in capitals, such as "AWESOME_ISLA".

local Lines = {}

-- The character's lines for KEY (such as "ANNOUNCE_HUNGRY"): a list, one line, or nil.
function Lines.Get(character, key)
  local speech = STRINGS.CHARACTERS[character]
  return speech ~= nil and speech[key] or nil
end

-- How to pick one line from each kind of entry: a list of lines, or a single line.
local PICK = {
  string = function(line)
    return line ~= "" and line or nil
  end,
  table = function(lines)
    return #lines > 0 and lines[math.random(#lines)] or nil
  end,
}

-- One line from LINES (a list of lines, or one line), or nil when there is nothing to say.
function Lines.Random(lines)
  local pick = PICK[type(lines)]
  return pick ~= nil and pick(lines) or nil
end

-- Whether LINES (a list of lines, or one line) has anything to say.
function Lines.HasAny(lines)
  return Lines.Random(lines) ~= nil
end

-- Whether PLAYER is here and alive. A dead player is a ghost, or a corpse when the server
-- uses corpses; those tags change before the game announces a death or revival (health
-- can come back later). Shared with the petkit library.
function Lines.IsAlive(player)
  return player ~= nil and not player:HasAnyTag("playerghost", "corpse")
end

-- Whether PLAYER can say something right now (the dead only moan).
function Lines.CanTalk(player)
  return Lines.IsAlive(player) and player.components.talker ~= nil
end

-- PLAYER says one of CHARACTER's KEY lines, if they can and there are any.
function Lines.Say(player, character, key)
  local line = Lines.Random(Lines.Get(character, key))
  if line ~= nil and Lines.CanTalk(player) then
    player.components.talker:Say(line)
  end
end

-- A say(player, key) function for CHARACTER's lines, as a pet definition's `say` wants.
function Lines.Sayer(character)
  return function(player, key)
    Lines.Say(player, character, key)
  end
end

return Lines
