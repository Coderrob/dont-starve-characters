# 5. Test your character

Time to play! In this guide you'll put your character in the game. Then you'll check that
the art, the words and the powers all work.

## Step 1: Install your character

In Git Bash, in the `dont-starve-characters` folder, run:

```sh
python -m uv run tools/dst.py install brave_bea
```

(That runs `./install.sh --character brave_bea`, which works too.)

The script finds the game, checks that your character has every file it needs, and copies
it into the game's `mods` folder. If something is missing, it tells you what and how to
fix it.

**Every time you change something,** run this again to put the new version in the game.
Add `--override` so it replaces the old copy without asking:

```sh
python -m uv run tools/dst.py install brave_bea --override
```

It backs up the old copy first, just in case.

Before installing, `python -m uv run tools/dst.py verify brave_bea` checks your character.
It tells you if the art is out of date (you changed a picture or setting but didn't
build), or if an add-on needs refreshing, and gives the command that fixes it.

## Step 2: Turn the mod on

1. Start **Don't Starve Together**.
2. Click **Mods**, then the **Server Mods** tab.
3. Click your character's mod, then **Enable**. Click **Apply**.

## Step 3: Start a test world

1. Click **Play**, then **Host Game**.
2. Pick an empty slot. In the world settings, you can make the days long and turn off
   monsters, so testing is calm.
3. Check that your mod is on in the **Mods** tab. Click **Generate World**.
4. Pick your character.

## Step 4: Check everything

Go down this list. Tick each thing that works. Write down anything that looks wrong.

**In the menus**

- [ ] The character select screen shows your portrait, name, title and quote.
- [ ] The powers list and the stats (health, hunger, sanity) are right.
- [ ] The "about me" panel shows your story, favorite things and least favorite thing.
- [ ] The name banner says your character's name.

**How they look**

- [ ] Walk **toward the screen**, **away**, **left** and **right**. The character looks right
      from the front, the back and both sides.
- [ ] Nothing pokes through where it shouldn't, like hair over the arms.
- [ ] Look at things (hold **Shift** and click, or click on things). Your character talks,
      and the face changes while talking.
- [ ] Try emotes. Press **Enter** to open chat, type `/wave` and press Enter. Also try
      `/dance`, `/happy`, `/cry` and `/angry`. The faces should look like your character.
- [ ] Make a **garland** from flowers and wear it, or any other hat. The head still looks
      right.
- [ ] Chop a tree, mine a rock, and fight something.

**What they say**

- [ ] When your character looks at things, the lines sound like your character.

**Their powers**

- [ ] Each power from your plan works. Step 5 shows how to test them quickly.

**Dark and ghosts**

- [ ] At night, your character still looks right by a fire. (Step 5 shows how to make it
      night.)
- [ ] When your character dies, the ghost looks right. When brought back to life, they
      look right again.

## Step 5: Test faster with the console

The **console** is a secret box where you type commands to change the world. It's for
testing.

1. Press the **`~`** key (on most keyboards, it's left of the **1** key). A text box opens.
2. If the box says **Local**, press **Ctrl** once so it says **Remote**.
3. Type a command and press **Enter**.

Useful commands (the numbers are 0 to 1, so `0.5` means half):

| Command | What it does |
| --- | --- |
| `c_sethealth(0.5)` | Set health to half |
| `c_sethunger(0.2)` | Make your character very hungry |
| `c_setsanity(0.2)` | Make your character very low on sanity |
| `c_spawn("spider")` | Make a spider appear next to you |
| `c_give("carrot")` | Give yourself a carrot |
| `c_godmode()` | Turn "can't be hurt" on or off for testing |
| `TheWorld:PushEvent("ms_setphase", "night")` | Make it night right now |
| `TheWorld:PushEvent("ms_setphase", "day")` | Make it day right now |

> Use these only in your test world. Some of them, like `c_sethealth(0)`, can end a game.

## Step 6: When something goes wrong

**The game shows an error screen.** Read the first lines. They name the file and the line
number with the problem, like `brave_bea.lua:42`. Open that file, go to that line, and
look for a missing quote mark, comma or bracket.

**The character is invisible.** The build name is wrong. Go back to guide 4, and run
`python -m uv run tools/dst.py verify brave_bea` to see what's missing.

**A picture is missing in a menu.** Look at the game's log. It's a text file at:

```
Documents\Klei\DoNotStarveTogether\client_log.txt
```

Open it and search for your folder name and for the word `WARNING`. Lines about your
character tell you which file the game couldn't find or read.

**Something looks wrong in the art.** Fix it with the tools in guide 4. Then run
`python -m uv run tools/dst.py install brave_bea --override` again and restart the world.

**After any change,** go back to the main menu, run
`python -m uv run tools/dst.py install brave_bea --override` again, and host the world again. The game only reads your files when a world starts.

## Step 7: Test with a friend

Characters that work alone can still have problems when other people join. Ask a friend to
install your character too (they need the same version). Then they join your world. Check
that you can each see the other's character correctly.

## If you changed `install.sh`

The install script has its own tests. Most people never need these. If you changed the
script, run its tests from the `dont-starve-characters` folder:

```sh
bash tests/install_test.sh
```

They use pretend game folders, so they never touch your real game. Every test should say
`ok`.

## Check your work

- [ ] Every box in step 4 is ticked.
- [ ] You fixed, or wrote down, anything that didn't work.

Next: [6. Share your character](6-share-your-character.md)
