# Dr Wholly’s long hair

Run `python dr_wholly/tools/build_hair.py` from the repository root to regenerate
`tools/hair/` from the six registered head paintings in `tools/concept/`.
The approved concept stays intact. The blank faces leave room for animated expressions.

| Symbol | Frame 0 | Frame 1 | Frame 2 |
| --- | --- | --- | --- |
| `headbase` | Front | Profile | Full back |
| `headbase_hat` | Front under hat | Profile under hat | Back under hat |
| `hairpigtails` | Viewer’s left | Viewer’s right | Profile |

The moving pieces sit behind the arms and sweater. The rear painting supplies both
front locks, including hair behind the collar. Keep their overlap and the pivots in
`tools/hair/hair.scml` when moving the sprites into a full rig. The side lock uses
Isla’s rotated idle transform. The rear view keeps the full length on the head.

For a full player generator, clear the starter animal hair and pigtails first,
then call `build_hair.apply(parts)` before saving the player SpriteSet. This
replaces only the nine listed frames. The standalone SCML is a parts library.
The last panel of `hair-preview.png` offsets the locks 10 pixels outward and
12 pixels down to inspect their joins. Test hats and arm swings in DST once
the body and equipment are rigged.
