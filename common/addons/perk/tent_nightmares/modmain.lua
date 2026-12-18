-- When {{name}} sleeps in a tent (the Tent, or Walter's portable tent), a nightmare wakes
-- {{name}} after {{seconds}} seconds: {{name}} wakes up, loses {{sanity}} sanity and says
-- ANNOUNCE_TENT_NIGHTMARE. Sleeping on a bedroll is fine, and so is the Siesta Lean-to
-- (a daytime nap in the open air). Waking still uses up one of the tent's uses.
-- Change it with: dst add perk {{id}} tent_nightmares --set seconds=6 --set sanity=15
-- To change the line, set ANNOUNCE_TENT_NIGHTMARE in scripts/speech_{{id}}.lua; the line
-- below only fills it in when the speech file leaves it out.
do
    local G = GLOBAL
    local Lines = G.require("{{id}}_lines/lines")
    local SPEECH, KEY = "{{ID}}", "ANNOUNCE_TENT_NIGHTMARE"

    local speech = G.STRINGS.CHARACTERS.{{ID}}
    if speech[KEY] == nil then
        speech[KEY] = { "Not again! The walls were closing in!", "Too dark in there. Too close." }
    end

    local function IsTent(bed)
        return bed:HasTag("tent") and not bed:HasTag("siestahut")
    end

    -- Only if {{name}} is still asleep in this bed: waking first and sleeping again starts over.
    local function Nightmare(inst, bed)
        inst.perk_tent_nightmare = nil
        if inst.sleepingbag == bed then
            bed.components.sleepingbag:DoWakeUp()
            inst.components.sanity:DoDelta(0 - {{sanity}})
            Lines.Say(inst, SPEECH, KEY)
        end
    end

    local function CancelNightmare(inst)
        if inst.perk_tent_nightmare ~= nil then
            inst.perk_tent_nightmare:Cancel()
        end
        inst.perk_tent_nightmare = nil
    end

    local function StartNightmare(inst, bed)
        CancelNightmare(inst)
        if IsTent(bed) then
            inst.perk_tent_nightmare = inst:DoTaskInTime({{seconds}}, Nightmare, bed)
        end
    end

    -- Nothing announces falling asleep, so this watches {{name}}'s own sleepingbaguser: the
    -- game calls its DoSleep (from the bed's sleepingbag) once {{name}} is in bed.
    local function WatchSleep(inst)
        local user = inst.components.sleepingbaguser
        local DoSleep, DoWakeUp = user.DoSleep, user.DoWakeUp
        user.DoSleep = function(self, bed, ...)
            DoSleep(self, bed, ...)
            StartNightmare(self.inst, bed)
        end
        user.DoWakeUp = function(self, ...)
            CancelNightmare(self.inst)
            return DoWakeUp(self, ...)
        end
    end

    AddPrefabPostInit("{{id}}", function(inst)
        if G.TheWorld.ismastersim then
            WatchSleep(inst)
        end
    end)
end
