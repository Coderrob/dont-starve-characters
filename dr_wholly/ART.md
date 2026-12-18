# Dr Wholly artwork

Run these commands from the repository root in its Python environment.

```sh
python tools/build.py dr_wholly
python dr_wholly/tools/audit_art.py
```

The audit reads every SCML frame, compares visible pixels to the starter rigs, regenerates the starter menus in a temporary directory and runs the toolkit verification. Build after changing files under tools, including the audit itself, because the build stamp covers that directory. Impact is needed to regenerate both nameplates during the UI comparison.

## Sources

The approved illustration is dr_wholly-concept.png. Its registered portrait and facial cutouts live in tools/concept. The parts sheet supplies three sweater views, the ghost curl and both shock heads. The menu paper colors and ghost tint echo the cup pin and knit sweater.

The full build imports the nine registered pieces and pivots in tools/hair. After editing the six head paintings in tools/concept, run `python dr_wholly/tools/build_hair.py` before rebuilding. See HAIR.md for the rest transforms. Keep the awesome_isla tools available for the shared expression, clothing and ghost helpers.

## Shared geometry and hidden layers

The player uses the standard animation bank, limb poses, shock skeleton and grip geometry. The ghost retains the sheet outline, eyelid placement and transition timing. The menu frames use the shared paper borders. These preserve registration across animations and UI sizes.

The following transparent frames are intentional.

- The head paintings replace hair 0-3, hairfront 0-1 and hair_hat 0-3. The three moving locks use hairpigtails 0-2, leaving 3-4 unused.
- The sweater replaces skirt 0-4, including the shock tutu. Tail 0-11 and face_sail 0 are unused animal layers.
- The ghost curl replaces ghost_hairpigtails 0-1. Ghost_FX 7 and 19 are empty transition beats.

The player has 125 visible frames and 30 empty slots. The ghost has 60 visible frames and four empty slots. The UI has 12 PNG sources with corresponding compiled textures and atlases.
