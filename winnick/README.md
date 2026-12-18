# Winnick: a Don't Starve Together character mod

## How to play as Winnick

1. Open **Git Bash** in the repository and run `./install.sh --character winnick`.
   It finds the game and copies Winnick into its `mods` folder.
2. Start the game, click **Mods**, turn on **Winnick**, and click **Apply**.
3. Start a world and pick Winnick.

Every player in the world needs the mod too.

## For mod makers

This character was made with `tools/dst.py new`. From the repository, build and check it
with `python -m uv run tools/dst.py build winnick` and `python -m uv run tools/dst.py verify winnick`.
See the [guides](../docs/README.md) to change the code and the art.
