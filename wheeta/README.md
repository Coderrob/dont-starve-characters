# Wheeta: a Don't Starve Together character mod

## How to play as Wheeta

1. Open **Git Bash** in the repository and run `./install.sh --character wheeta`.
   It finds the game and copies Wheeta into its `mods` folder.
2. Start the game, click **Mods**, turn on **Wheeta**, and click **Apply**.
3. Start a world and pick Wheeta.

Every player in the world needs the mod too.

## For mod makers

This character was made with `tools/dst.py new`. From the repository, build and check it
with `python -m uv run tools/dst.py build wheeta` and `python -m uv run tools/dst.py verify wheeta`.
See the [guides](../docs/README.md) to change the code and the art.
