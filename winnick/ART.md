# Winnick artwork

The front view comes from `winnick-concept.jpg`. The profile, back, hat, expression, shock and sheet ghost sprites interpret poses absent from the reference. Hair is drawn on the head and hat poses. Unused animal features and the skirt are transparent so they do not overlap the costume.

The editable rig PNGs and SCML are in `exported/`. Portrait sources are in `tools/concept/`. Run `python tools/build.py winnick` and `python tools/verify.py winnick` from the repository root with its environment active.

## Equipment

The installed item add-ons use the custom art in this folder. `scripts/winnick_item_art.lua` provides the bindings for trident, trap_basket. Each add-on takes its matching entry from `require "winnick_item_art"` as its art field. The regular build also compiles the item rigs and inventory icons.

Original item illustrations are in `tools/concept/items/`. Inventory PNG, TEX and XML files are in `images/inventoryimages/`. Each folder in `tools/items/` contains the symbol PNGs, Spriter file and animation bank for the corresponding ZIP in `anim/`. The basket has idle, side, trap_pre and trap_loop clips. The full variant is the catch state.

To recompile one item, run the following from the repository root, replacing the example name throughout for other items.

```sh
python tools/build_anim.py winnick/tools/items/winnick_trident winnick/tools/items/winnick_trident/winnick_trident.scml winnick_trident winnick/anim/winnick_trident.zip winnick/tools/items/winnick_trident/anim.bin
```

Check equipment alignment and animation timing in DST. The supplied LICENSE remains in effect for Klei material. This folder does not grant a separate open-source license.
