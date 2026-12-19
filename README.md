# Don't Starve Together characters

Custom characters for Don't Starve Together. Each character folder is a complete mod.

## Meet the characters

| Portrait | Character | Play style |
| --- | --- | --- |
| <img src="awesome_isla/bigportraits/awesome_isla.png" alt="" width="128"> | [Awesome Isla](awesome_isla/) | Never gets hungry, glows in the dark, and raises a Tallbird that guards her. Monsters can't hurt her. |
| <img src="dr_wholly/bigportraits/dr_wholly.png" alt="" width="128"> | [Dr Wholly](dr_wholly/) | Restores friends' sanity by the fire at night, calms beasts, and talks plants into growing faster. |
| <img src="watniss/bigportraits/watniss.png" alt="" width="128"> | [Watniss](watniss/) | Starts with a bow, quiver and 20 arrows. Hits harder up close. She's afraid of the dark and gets nightmares in tents. |
| <img src="wheeta/bigportraits/wheeta.png" alt="" width="128"> | [Wheeta](wheeta/) | Fights with a stale baguette and can use three rocks to disguise himself as a boulder. |
| <img src="winnick/bigportraits/winnick.png" alt="" width="128"> | [Winnick](winnick/) | Wields a trident, throws a basket to catch rabbits, and sometimes catches two fish at once. |

## How to play as one of these characters

### The easy way: the install script

1. Download or clone this repository.
2. Open a terminal in it. On Windows, use **Git Bash** (it comes with Git for Windows).
3. Run:

   ```sh
   ./install.sh
   ```

4. It finds the game for you. It checks Steam's usual places first. If the game isn't there,
   it searches your drives and asks before using what it finds. If that fails, it asks you
   to type the game folder.
5. It checks each character is complete, then copies it into the game's `mods` folder.
   Only the files the game needs are copied.
6. Start the game, click **Mods**, turn the character on, and click **Apply**.

Useful options (run `./install.sh --help` for all of them):

| Option | What it does |
| --- | --- |
| `--character awesome_isla` | Install just this character |
| `--game-dir PATH` | Use this game folder instead of looking for one |
| `--dry-run` | Show what would happen without changing anything |
| `--override` | Back up and replace installed characters without a replacement prompt |
| `--yes` | Accept yes/no prompts, including game folder confirmation, and skip character selection |
| `--verbose` | Also show each check and command |
| `--log-file PATH` | Keep a timestamped record of everything it did |

Every message says which step it comes from, like `[steam]` or `[install]`. Errors say what
went wrong, where, and how to fix it, and the run ends with a summary of what happened to each
character. Exit codes: 0 done, 1 something wasn't installed, 2 bad options.

To update just Winnick, run `./install.sh --character winnick --override`. The installer
backs up the old copy before replacing it. Without `--override` or `--yes`, it asks first.

Each character folder has its own copy of `install.sh` too. Run it from inside that folder to
install just that character. This works even if you only downloaded that one folder.

### By hand

Open the character's folder above. Its README has a step-by-step guide. In short: copy that one
folder into your game's `mods` folder, turn the mod on in the game's **Mods** screen, and pick
the character when you start a world. Copy only the character's folder, not this whole repository.

## Building character assets

**Drawing a new character?** Copy the [editable example sheets](docs/example/sheets/)
and redraw the parts in place. The [artist guide](docs/4-make-the-art.md#draw-on-the-example-sheets)
shows how to hand them off for a build. No game installation or programming is needed to draw.

The [shared toolkit](tools/README.md) reads each mod's `character.json`. It builds
both animation archives and compiles the menu artwork. Players can skip this step.
For development, use Python 3.10+ from the repository root.

```sh
python -m pip install uv     # once
python -m uv sync            # once, and after the packages in pyproject.toml change
python -m uv run tools/dst.py build awesome_isla
python -m uv run tools/dst.py verify awesome_isla
python -m uv run tools/dst.py check   # formatting, linting, types and tests
```

Use `--all` in place of the character name for all configured mods. The
[art guide](docs/4-make-the-art.md) covers ready-made sprites, portrait generation
and custom character artwork.

## Adding a new character

**New to making characters?** Follow the step-by-step guides in [`docs/`](docs/README.md).
They cover planning a character, starting one with `tools/dst.py new`, the code, the art
tools, testing and sharing.

The short version, for people who've done it before:

1. Run `python -m uv run tools/dst.py new brave_bea --full-name "Brave Bea"` (it also takes
   every `dst set` option, like `--title` and `--perk`). It makes the
   folder with working code, a placeholder look, `character.json`, a `README.md` and a copy
   of the top-level `install.sh` (the same file; it notices it's inside a character folder
   and installs only that character). When you change `install.sh`, copy it to every
   character folder again so they stay the same (`dst.py doctor` points out old copies).
   Add `--with pet` or `--with perk:damage` to start with add-ons.
2. Add features with `python -m uv run tools/dst.py add <kind> brave_bea [preset]` (see
   `dst.py list`; for example `add pet`, or `add perk brave_bea armor --set share=0.3`), and
   remove them with `remove`. Each add-on lives in `common/addons/` and its shared code in
   `common/lua/`.
3. Change names, story, stats, speed and voice with `dst.py set`, starting items with
   `dst.py items`, the menu art with `dst.py art`, and the id with `dst.py rename`.
4. Give it real art (docs/4-make-the-art.md) and powers (docs/3-write-the-code.md).
5. Add a row to [Meet the characters](#meet-the-characters) with a portrait, a link to the
   character's folder and a short description of how they play.

Run the installer's tests after changing `install.sh` (they use fake game folders, never the
real game):

```sh
bash tests/install_test.sh
```

`install.sh` finds character folders by themselves (any top-level folder with `modinfo.lua` and
`modmain.lua`), so a new character needs no changes to the script.

Compiled animations (`<character>/anim/*.zip`) are meant to be committed; the `.gitignore`
lets them through. Keep reference photos and other private source images out of this
repository: it is public.

## License

The code in this repository is under the Apache License 2.0 (see `LICENSE`). Each character
folder also contains Klei's licence agreement for the Don't Starve assets that mod templates
are built on.
