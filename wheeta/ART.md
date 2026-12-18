# Wheeta artwork

The front view comes from `wheeta-concept.jpg`. The profile, back, hat, expression, shock and sheet ghost sprites interpret poses absent from the reference. Hair is drawn on the head and hat poses. Unused animal features and the skirt are transparent so they do not overlap the costume.

The editable rig PNGs and SCML are in `exported/`. Portrait sources are in `tools/concept/`. Run `python tools/build.py wheeta` and `python tools/verify.py wheeta` from the repository root with its environment active.

## Equipment

The installed item add-ons use the custom art in this folder. `scripts/wheeta_item_art.lua` provides the bindings for baguette, rock_disguise. Each add-on takes its matching entry from `require "wheeta_item_art"` as its art field. The regular build also compiles the item rigs and inventory icons.

Original item illustrations are in `tools/concept/items/`. Inventory PNG, TEX and XML files are in `images/inventoryimages/`. Each folder in `tools/items/` contains the symbol PNGs, Spriter file and animation bank for the corresponding ZIP in `anim/`. 

To recompile one item, run the following from the repository root, replacing the example name throughout for other items.

```sh
python tools/build_anim.py wheeta/tools/items/wheeta_baguette wheeta/tools/items/wheeta_baguette/wheeta_baguette.scml wheeta_baguette wheeta/anim/wheeta_baguette.zip wheeta/tools/items/wheeta_baguette/anim.bin
```

Check equipment alignment and animation timing in DST. The supplied LICENSE remains in effect for Klei material. This folder does not grant a separate open-source license.
