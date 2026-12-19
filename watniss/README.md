# Watniss: a Don't Starve Together character mod

## How to play as Watniss

1. Open **Git Bash** in the repository and run `./install.sh --character watniss`.
   It finds the game and copies Watniss into its `mods` folder.
2. Start the game, click **Mods**, turn on **Watniss**, and click **Apply**.
3. Start a world and pick Watniss.

Every player in the world needs the mod too.

## First hunt

Watniss starts with a torch, a bow, a quiver and **20 arrows**. Equip the quiver
in the body slot, move the arrow stack into it, then equip the bow. Each shot
uses one arrow, even on a miss. An empty bow can only bash.

Craft four more arrows with one twig, one flint and a feather from a crow,
redbird, snowbird or canary. All four recipes produce the same arrows, so
they stack together in the quiver.

## For mod makers

This character was made with `tools/dst.py new`. From the repository, build and check it
with `python -m uv run tools/dst.py build watniss` and `python -m uv run tools/dst.py verify watniss`.
See the [guides](../docs/README.md) to change the code and the art.
