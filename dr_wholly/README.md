# Dr Wholly: a Don't Starve Together character mod

## How to play as Wholly

1. Open **Git Bash** in the repository and run `./install.sh --character dr_wholly`.
   It finds the game and copies Wholly into its `mods` folder.
2. Start the game, click **Mods**, turn on **Dr Wholly**, and click **Apply**.
3. Start a world and pick Wholly.

Every player in the world needs the mod too.

## For mod makers

This character was made with `tools/dst.py new`. From the repository, build and check it
with `python -m uv run tools/dst.py build dr_wholly` and `python -m uv run tools/dst.py verify dr_wholly`.
See the [guides](../docs/README.md) to change the code and the art.
