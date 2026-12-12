# Don't Starve Together characters

Custom characters for Don't Starve Together. Each folder is one complete character mod.

| Character | Folder | Who they are |
| --- | --- | --- |
| Awesome Isla | [`awesome_isla/`](awesome_isla/) | A kind, excitable ten-year-old with a purple bow. She never gets hungry, monsters can't hurt her, and she glows in the dark. |

## How to play as one of these characters

1. Open the character's folder above. Its README has the full step-by-step guide.
2. In short: copy that one folder into your game's `mods` folder, turn the mod on in the
   game's **Mods** screen, and pick the character when you start a world.

Copy only the character's folder, not this whole repository.

## Adding a new character

1. Make a new folder at the top of this repository, named after the character
   (lowercase, with `_` instead of spaces, like `awesome_isla`).
2. Put the whole mod in it: `modinfo.lua`, `modmain.lua`, `scripts/`, `anim/`, `images/`,
   `bigportraits/` and the mod icon.
3. Give it a `README.md` with a step-by-step setup guide, like the one in `awesome_isla/`.
4. Add a row for the character to the table above.

Compiled animations (`<character>/anim/*.zip`) are meant to be committed; the `.gitignore`
lets them through. Keep reference photos and other private source images out of this
repository: it is public.

## License

The code in this repository is under the Apache License 2.0 (see `LICENSE`). Each character
folder also contains Klei's licence agreement for the Don't Starve assets that mod templates
are built on.
