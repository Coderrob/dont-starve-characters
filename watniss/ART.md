# Watniss artwork

The front view comes from `watniss-concept.jpg`. The profile, back, hat, expression, shock and sheet ghost sprites interpret poses absent from the reference. The front and profile braids use moving hairpigtails frames 0 and 2. The back braid stays on the head. Unused animal features and the skirt are transparent so they do not overlap the costume.

The editable rig PNGs and SCML are in `exported/`. Portrait sources are in `tools/concept/`. Run `python tools/build.py watniss` and `python tools/verify.py watniss` from the repository root with its environment active.

## Equipment

The installed item add-ons use the custom art in this folder. `scripts/watniss_item_art.lua` provides the bindings for bow, arrow, shot, quiver. The bow add-on takes the entire table from `require "watniss_item_art"` as its art field. The quiver uses the standard six-slot window. The regular build also compiles the item rigs and inventory icons.

Original item illustrations are in `tools/concept/items/`. Inventory PNG, TEX and XML files are in `images/inventoryimages/`. Each folder in `tools/items/` contains the symbol PNGs, Spriter file and animation bank for the corresponding ZIP in `anim/`. 

To recompile one item, run the following from the repository root, replacing the example name throughout for other items.

```sh
python tools/build_anim.py watniss/tools/items/watniss_bow watniss/tools/items/watniss_bow/watniss_bow.scml watniss_bow watniss/anim/watniss_bow.zip watniss/tools/items/watniss_bow/anim.bin
```

Check equipment alignment and animation timing in DST. The supplied LICENSE remains in effect for Klei material. This folder does not grant a separate open-source license.
