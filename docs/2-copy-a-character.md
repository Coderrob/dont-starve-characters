# 2. Copy a character to start from

Making a character from nothing takes a lot of files. So you will start from one that
already works: Awesome Isla. You'll copy her folder, then rename everything inside it to
your character's folder name.

In these steps, replace `brave_bea` with **your** folder name, and `BRAVE_BEA` with your
folder name in CAPITAL letters.

## Step 1: Open Git Bash in the repository

1. Open the `dont-starve-characters` folder.
2. Right-click an empty spot in the folder and pick **Open Git Bash here**.

## Step 2: Copy Isla's folder

Type this and press Enter:

```sh
cp -r awesome_isla brave_bea
```

Now there is a new folder, `brave_bea`, with a copy of everything Isla has.

## Step 3: Go into the new folder

```sh
cd brave_bea
```

The remaining commands in this guide run inside your character's folder.

## Step 4: Rename the files

Many file names have `awesome_isla` in them. This command renames all of them to use your
folder name. Type it all on one line:

```sh
find . -depth -name '*awesome_isla*' -execdir bash -c 'mv "$1" "${1//awesome_isla/brave_bea}"' _ {} \;
```

## Step 5: Change the names inside the files

The code also says `awesome_isla` and `AWESOME_ISLA` in many places. This command changes
them in every text file. (It skips pictures and other files that aren't text, so it can't
break them.) Type it on one line:

```sh
grep -rlI -e awesome_isla -e AWESOME_ISLA -e awesome-isla . | xargs sed -i -e 's/awesome_isla/brave_bea/g' -e 's/AWESOME_ISLA/BRAVE_BEA/g' -e 's/awesome-isla/brave_bea/g'
```

## Step 6: Set up your artwork

Replace the contents of `character.json` with the following line. This tells the
shared tools to use the sprites and UI PNGs in your folder. Leaving Isla's generator
enabled would overwrite your work when you build.

```json
{"id": "brave_bea"}
```

You can leave out Isla's local `tools/` folder when using your own sprites.
Keep the shared `tools/` at the repository root.

1. Delete Isla's painting, `awesome-isla-concept.PNG`, from your folder.
2. Copy your painting into your folder.
3. Name it your folder name, then `-concept.PNG`. For Brave Bea that's
   `brave_bea-concept.PNG`.

## Step 7: Check that nothing still says Isla's folder name

```sh
grep -rlI -i -e awesome_isla -e awesome-isla .
find . -iname '*awesome*'
```

If both commands print nothing, every name was changed. If something is printed, open
that file and change the name by hand.

> **What still says "Isla"?** Her display name, her story and her lines, like
> `"Awesome Isla"`. Those are words, not file names. You'll change them in guide 3.

## What's in your folder

| File or folder | What it's for |
| --- | --- |
| `modinfo.lua` | The mod's name and description, shown in the game's **Mods** screen. |
| `modmain.lua` | Your character's name, story, stats and starting items. The game reads this first. |
| `scripts/prefabs/brave_bea.lua` | Your character's powers. |
| `scripts/prefabs/brave_bea_none.lua` | Connects your character to their art. You don't need to change it. |
| `scripts/speech_brave_bea.lua` | Lines your character says, written by hand. |
| `scripts/speech_brave_bea_more.lua` | More lines (still Isla's voice for now). |
| `anim/` | The character's builds: their art, ready for the game. |
| `images/`, `bigportraits/`, `modicon.*` | Pictures for the menus, the map and the **Mods** screen. |
| `exported/` | The sprites (body-part pictures) the builds are made from. |
| `character.json` | Settings for the shared art tools. |
| `tools/` | Optional artwork and Python code specific to this character. |
| `install.sh` | Installs your character into the game. |
| `README.md` | Instructions for players. You'll update it in guide 6. |

## Check your work

- [ ] There's a folder with your folder name next to `awesome_isla`.
- [ ] Your painting is in it, named like `brave_bea-concept.PNG`.
- [ ] The two check commands in step 7 print nothing.

Right now your character still looks and acts like Isla. That's expected. Guides 3 and 4
change that.

Next: [3. Write the code](3-write-the-code.md)
