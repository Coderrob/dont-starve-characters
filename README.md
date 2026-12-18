# Don't Starve Together characters

Custom characters for Don't Starve Together. Each character folder is a complete mod.

| Character | Folder | Who they are |
| --- | --- | --- |
| Awesome Isla | [`awesome_isla/`](awesome_isla/) | A kind, excitable ten-year-old with a purple bow. She never gets hungry, monsters can't hurt her, she glows in the dark, and her pet Tallbird guards her. |

## Meet the characters

### Awesome Isla

<img src="awesome_isla/bigportraits/awesome_isla.png" alt="Portrait of Awesome Isla: a smiling girl with long brown hair, a big purple bow and an ISLA t-shirt" width="200" align="right">

*The Awesome One.* "This is literally the best day ever!"

Isla is ten, kind to everyone, and so excited about the Constant she can barely stand still.
She shares her snacks, her torch and her very best rocks with anybody who asks. The dark is a
little bit scary, but that's OK: she glows.

- Never, ever gets hungry
- Monsters can't hurt her. At all.
- Glows in the dark, like a little torch
- Stays calm, even when it's spooky
- Raises a pet Tallbird from an egg. It eats only rot, protects her, and turns back into an egg if it dies

**Favorite color:** purple. **Favorite thing:** her fluffy purple bow.
**Least favorite thing:** the dark (and bedtime, which is basically the dark).

<br clear="right">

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
| `--yes` | Answer yes to questions, like replacing an older install |
| `--verbose` | Also show each check and command |
| `--log-file PATH` | Keep a timestamped record of everything it did |

Every message says which step it comes from, like `[steam]` or `[install]`. Errors say what
went wrong, where, and how to fix it, and the run ends with a summary of what happened to each
character. Exit codes: 0 done, 1 something wasn't installed, 2 bad options.

If a character is already installed, the script asks first and backs up the old copy.

Each character folder has its own copy of `install.sh` too. Run it from inside that folder to
install just that character. This works even if you only downloaded that one folder.

### By hand

Open the character's folder above. Its README has a step-by-step guide. In short: copy that one
folder into your game's `mods` folder, turn the mod on in the game's **Mods** screen, and pick
the character when you start a world. Copy only the character's folder, not this whole repository.

## Building character assets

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
5. Add a row for the character to the table above, and a profile under **Meet the characters**
   with its `bigportraits/<character>.png` portrait.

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
