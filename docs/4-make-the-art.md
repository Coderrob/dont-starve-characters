# 4. Make the art

Now you'll turn your painting into game art. The tools in your character's `tools/` folder
do most of the work. You run them one at a time, and you look at what each one made.

## How the game shows a character

The game doesn't show your painting as one picture. It shows your character as about 20
small **sprites**: a head, a face, a shirt, arms, hands, legs and feet. It moves and turns
each sprite to make walking, chopping and talking. So the tools:

1. cut your character out of the painting's background,
2. make every sprite (the head and face from your painting, the body in your colors),
3. pack all the sprites into a **build** file the game can read,
4. make the menu pictures: portraits, icons and the name banner.

> **Good to know:** these tools were made for Isla's painting. Your painting works best if
> it looks like hers: facing you, arms down, a big round head, round eyes, one flat
> background color. The head, face and hair come from your painting. The body uses the
> game's standard shapes (a shirt, pants, shoes) in your colors.

## Step 1: Install what the tools need

You only do this once. In Git Bash, type:

```sh
pip install pillow numpy
```

## Step 2: Cut your character out of the background

In your character's folder, run:

```sh
python tools/cutout_concept.py
```

This makes `tools/concept/brave_bea_cutout.png`. Open it. You should see your character on
a see-through (checkered) background.

**If parts are missing or extra background is left,** your background probably isn't one
flat color, or the outline has a gap. Fix the painting and run the step again.

## Step 3: Choose your character's colors

The body sprites are colored with the colors at the top of `tools/make_isla_art.py`. Each
color is three numbers: **red, green, blue**, from 0 to 255.

```python
TEE = (196, 182, 168)       # shirt
PURPLE = (134, 56, 114)     # sleeves and the collar
PURPLE_LT = (164, 86, 142)  # sleeve stitching (a lighter sleeve color)
LETTER = (124, 50, 108)     # letters on the shirt
LEGGING = (38, 32, 30)      # pants
SHOE = (134, 56, 114)       # shoes
SKIN = (241, 218, 188)      # hands
```

Change the numbers to match your painting. To find a color's numbers, open your painting
in a paint program and use its color picker (the eyedropper). It shows red, green and blue.

**Letters on the shirt:** near the top of `tools/sprite_details.py`:

```python
SHIRT_TEXT = "ISLA"
```

Use `""` for a plain shirt. The tools can only draw the letters I, S, L and A right now.

## Step 4: Make the sprites

```sh
python tools/make_isla_art.py tools/templates/esctemplate_parts exported/brave_bea
```

This takes a minute. Then open the folders in `exported/brave_bea/` and look:

- `headbase/headbase-0.png`: the head from the front. It should have no face, because the
  face is a separate sprite. `headbase-1.png` is the head from the side (facing right, with
  an ear), and `headbase-2.png` is the back of the head (all hair).
- `face/`: 33 faces. Each is an **expression**: happy, scared, talking, blinking, and more.
  They use the eyes, nose, blush and mouth from your painting.
- `torso/`, `arm_upper/`, `leg/`, `foot/`: the body, in your colors.
- `exported/ghost_brave_bea_build/`: your character's ghost, with round eyes and your
  character's bow (if the painting has a purple bow).

## Step 5: Build the art for the game

These commands pack the sprites into the build files in `anim/`. Run them one at a time:

```sh
cd tools
python build_anim.py ../exported/brave_bea ../exported/brave_bea/brave_bea.scml brave_bea ../anim/brave_bea.zip templates/player_anim.bin
python build_anim.py ../exported/ghost_brave_bea_build ../exported/ghost_brave_bea_build/ghost_brave_bea_build.scml ghost_brave_bea_build ../anim/ghost_brave_bea_build.zip templates/ghost_anim.bin
python verify_build.py ../anim/brave_bea.zip ../exported/brave_bea
cd ..
```

The last command checks the build. It draws every sprite back out of the build and
compares it with the sprite you made. The last line it prints shows the biggest difference
it found. Small numbers are fine. A few lines about `cheeks` are normal too.

> **Important:** the third word after `build_anim.py` (here `brave_bea`) must be your
> folder name. That name goes inside the build. If it's wrong, your character will be
> invisible in the game.

## Step 6: Make the menu pictures

These are the big portrait, the small face pictures, the map icon, the mod icon and the
name banner. First, set the words for the name banner near the top of
`tools/make_isla_ui.py`:

```python
NAME_PLATE = ["BRAVE", "BEA"]
```

Each word in quotes is one line on the banner. Use one or two lines.

Then run:

```sh
python tools/make_isla_ui.py .
```

Look at `bigportraits/brave_bea.png`, `images/avatars/avatar_brave_bea.png` and
`modicon.png`.

**If the small pictures show the wrong part of your character,** change the boxes near the
top of `tools/make_isla_ui.py`. Each box is four numbers: left, top, right and bottom
edge, in pixels of `tools/concept/brave_bea_cutout.png`:

```python
FACE_BOX = (60, 170, 660, 900)    # head and face: avatars, map icon, mod icon
UPPER_BOX = (0, 0, 719, 980)      # head to shoulders: save slot picture
BOW_BOX = (120, 0, 680, 360)      # the top of the head: ghost picture
```

Open the cutout in a paint program. Point at a spot, and the program shows its pixel
position (x is left-right, y is up-down). Then run the step again.

## When the art doesn't come out right

Every step can be run again. Change one thing, run the step again, and look.

| Problem | What to try |
| --- | --- |
| The cutout is missing parts | Make the background one flat color, and close any gaps in the outline. |
| The face has extra marks, or a feature is missing | Make the eyes, nose and mouth clear dark marks on the skin, with nothing covering them. The two biggest marks must be the eyes. |
| The body is the wrong color | Change the colors in step 3, then run steps 4 and 5 again. |
| The character is invisible in the game | The name in step 5 must be your folder name. Run step 5 again. |

The art tools are long Python programs. Their settings are at the top of each file, with
notes that explain them. If your painting is very different from Isla's (a long dress, a
big hat, a tail), the tools may need bigger changes. Ask someone who knows Python to help.

## Check your work

- [ ] `tools/concept/brave_bea_cutout.png` shows your whole character, with no background.
- [ ] The faces in `exported/brave_bea/face/` look like your painting.
- [ ] `anim/brave_bea.zip` and `anim/ghost_brave_bea_build.zip` were just made.
- [ ] The portrait, avatar and mod icon show your character.

Next: [5. Test your character](5-test-your-character.md)
