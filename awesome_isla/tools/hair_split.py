"""Move Isla's long hanging hair out of the head and into the pigtail pieces.

The game draws the head ("headbase") in front of the body and arms, so long hair painted
into the head covers her shoulders and arms. DST characters with long hair keep it in the
"hairpigtails" symbol instead: in the front and side views it is drawn behind the body, and
it sways a little when they move.

So, below the ears, every hair pixel that isn't part of the face is cut out of the head and
put into a pigtail piece:
  * front view (head frame 0): left hair -> hairpigtails-0, right hair -> hairpigtails-1
  * side view (head frame 1): all of it   -> hairpigtails-2
Each piece is warped with the game's own rest transform (head -> pigtail), so at rest it
lands on exactly the pixels it came from. Each piece also keeps a strip of the hair above
the cut: it is hidden behind the head, and fills the gap when the hair sways. The head's
hair ends in pointed tips over the piece instead of a straight cut.
"""
import math

import numpy as np
from PIL import Image, ImageFilter

# Head-local -> pigtail-local transform at rest, read from the game's idle animation
# (player_idles.zip, idle_loop, frame 0): ((a, b, tx), (c, d, ty)), so that
# pigtail = (a*x + b*y + tx, c*x + d*y + ty) for a head-local point (x, y).
PIECES = [
    # (head frame, pigtail frame, which hair, rest transform)
    (0, 0, "left", ((1.0, 0.0, 45.35), (0.0, 1.0, 57.25))),
    (0, 1, "right", ((1.0, 0.0, -45.85), (0.0, 1.0, 45.0))),
    (1, 2, "all", ((0.9797, -0.1747, 35.6485), (0.19, 1.0469, 41.2275))),
]
CUT_Y = 238        # head-image row just below the ears, where the hanging hair starts
OVERLAP = 64       # rows above the cut copied into the piece, hidden behind the head; the
                   # pieces swing and slide by up to ~40px, so this keeps them joined
FADE = 48          # the top rows of the overlap fade in, so its top edge never shows
TIP_W, TIP_LEN = 9, 16   # the head's hair ends in pointed tips over the piece, not a straight cut
FACE_GROW = 5      # pixels the skin mask is grown by, to keep the face's ink outline


def skin_mask(arr):
    """Pixels of face and ear skin (and, once grown, their ink outline)."""
    r, g, b, a = (arr[:, :, i].astype(int) for i in range(4))
    skin = (r > 200) & (g > 165) & (b > 135) & (a > 200) & (r - b < 90)
    img = Image.fromarray((skin * 255).astype(np.uint8))
    return np.asarray(img.filter(ImageFilter.MaxFilter(2 * FACE_GROW + 1))) > 0


def hair_below_ears(head, side, pivot_x):
    """Mask of the hanging hair to move: below the cut, not face, on the given side."""
    arr = np.asarray(head)
    h, w = arr.shape[:2]
    keep = (arr[:, :, 3] > 0) & ~skin_mask(arr)
    rows = np.arange(h)[:, None]
    cols = np.arange(w)[None, :]
    keep &= rows >= CUT_Y - OVERLAP
    if side == "left":
        keep &= cols < pivot_x
    elif side == "right":
        keep &= cols >= pivot_x
    return keep


def cut_line(width):
    """Row where the head's hair stops, per column: pointed tips hanging over the piece."""
    x = np.arange(width)
    rng = np.random.default_rng(5)
    depth = np.repeat(rng.uniform(0.5, 1.0, width // TIP_W + 1), TIP_W)[:width]
    tooth = 1 - np.abs((x % TIP_W) - TIP_W / 2) / (TIP_W / 2)
    return CUT_Y + TIP_LEN * tooth * depth


def cut_from_head(head, mask):
    """The head with the moved hair removed below the cut line, which ends in hair tips
    with a dark edge, so where it overlaps the swinging piece it looks like layered hair."""
    arr = np.asarray(head).copy()
    rows = np.arange(arr.shape[0])[:, None]
    line = cut_line(arr.shape[1])[None, :]
    below = mask & (rows >= line)
    edge = mask & (rows >= line - 2.5) & ~below & (arr[:, :, 3] > 0)
    arr[below, 3] = 0
    arr[edge, :3] = (arr[edge, :3] * 0.45).astype(np.uint8)
    return Image.fromarray(arr, "RGBA")


def piece_image(head, mask):
    """The moved hair on its own, faded in over the overlap rows above the cut."""
    arr = np.asarray(head).copy()
    arr[~mask, 3] = 0
    fade = np.clip((np.arange(arr.shape[0]) - (CUT_Y - OVERLAP)) / FADE, 0, 1)
    arr[:, :, 3] = (arr[:, :, 3] * fade[:, None]).astype(np.uint8)
    return Image.fromarray(arr, "RGBA")


def warp_to_pigtail(piece, head_pivot, rest):
    """Warp a head-space piece into pigtail space. Returns (image, pivot in pixels)."""
    (a, b, tx), (c, d, ty) = rest
    bbox = piece.getbbox()
    corners = [(x - head_pivot[0], y - head_pivot[1]) for x in (bbox[0], bbox[2]) for y in (bbox[1], bbox[3])]
    pts = [(a * x + b * y + tx, c * x + d * y + ty) for x, y in corners]
    x0, y0 = math.floor(min(p[0] for p in pts)) - 4, math.floor(min(p[1] for p in pts)) - 4
    x1, y1 = math.ceil(max(p[0] for p in pts)) + 4, math.ceil(max(p[1] for p in pts)) + 4
    pivot = (-x0, -y0)
    det = a * d - b * c
    ia, ib, ic, id_ = d / det, -b / det, -c / det, a / det
    # output pixel q -> pigtail-local q - pivot -> head-local inv(rest) -> head pixel
    ox, oy = -pivot[0] - tx, -pivot[1] - ty
    coeffs = (ia, ib, ia * ox + ib * oy + head_pivot[0], ic, id_, ic * ox + id_ * oy + head_pivot[1])
    out = piece.transform((x1 - x0, y1 - y0), Image.AFFINE, coeffs, resample=Image.BICUBIC)
    arr = np.asarray(out).copy()
    arr[arr[..., 3] < 8] = 0           # resampling haze
    return Image.fromarray(arr, "RGBA"), pivot


CENTRE_OVERLAP = 22   # the two front pieces reach this far past the middle, fading out
EDGE_TRIM = 5         # px trimmed off the hidden strip above the cut (the head's outline)


def back_fill(back, side, pivot_x, mask):
    """Hair from the back view (head frame 2) that widens a front piece to the middle.

    From behind, the game draws the body in front of the head, and only the two front
    pieces in front of the body; without this, the middle of her back shows no hair. From
    the front the pieces are drawn behind everything, so the extra hair stays hidden."""
    arr = np.asarray(back)
    h, w = arr.shape[:2]
    rows = np.arange(h)[:, None]
    cols = np.arange(w)[None, :]
    fill = (arr[:, :, 3] > 0) & (rows >= CUT_Y - OVERLAP) & ~mask
    if side == "left":
        fill &= cols < pivot_x + CENTRE_OVERLAP
    else:
        fill &= cols >= pivot_x - CENTRE_OVERLAP
    return fill


def _grow(mask, px):
    img = Image.fromarray((mask * 255).astype(np.uint8))
    return np.asarray(img.filter(ImageFilter.MaxFilter(px * 2 + 1))) > 127


def _shrink(mask, px):
    img = Image.fromarray((mask * 255).astype(np.uint8))
    return np.asarray(img.filter(ImageFilter.MinFilter(px * 2 + 1))) > 127


def _purple(arr):
    r, g, b = (arr[:, :, i].astype(int) for i in range(3))
    return (r - g > 40) & (b - g > 25)


def front_piece(head, back, side, pivot_x, mask):
    """A front piece: her hanging hair, widened to the middle of her back.

    The piece is painted from the back view's hair (one painting, so no outlines or hair
    ends of the front painting show inside it when seen from behind), with its outline
    and pointed tips around the outside. Also:
      * bits of the headband are left out (the head shows the band where it belongs);
      * above the cut, the outline around the edge of the head isn't carried along;
      * the edge past the middle fades out over the other piece, so the seam is soft."""
    fill = back_fill(back, side, pivot_x, mask)
    arr = np.asarray(head).copy()
    b = np.asarray(back)
    use = (mask | fill) & (b[:, :, 3] > 0)
    arr[use] = b[use]
    keep = (mask | fill) & ~_grow(_purple(arr) & (arr[:, :, 3] > 0), 7)   # the band and its outline
    rows = np.arange(arr.shape[0])[:, None]
    above = rows < CUT_Y
    keep = np.where(above, _shrink(keep, EDGE_TRIM), keep)
    cols = np.arange(arr.shape[1])[None, :]
    past = (cols - pivot_x) if side == "left" else (pivot_x - cols)
    soft = np.clip(1 - past / CENTRE_OVERLAP, 0, 1)
    arr[:, :, 3] = (arr[:, :, 3] * soft).astype(np.uint8)
    return Image.fromarray(arr, "RGBA"), keep


def split(heads, head_pivots, back=None):
    """heads: {frame: image} of headbase (frames 0 and 1); head_pivots: {frame: (px, py)}
    in pixels (frames 0 and 1); back: the back-view head (frame 2, same layout as frame 0).

    From behind, the game draws the two front pieces in front of everything and the head
    behind her body, so the front pieces carry the back view's hair below the cut (widened
    to the middle). The back head keeps its own hair too: when an action swings the pieces
    far (chopping does), hair shows under them instead of a gap.

    Returns (new heads, {pigtail frame: (image, pivot)}, {frame: removal mask}); apply the
    same masks to headbase_hat so the hair isn't drawn twice under a hat."""
    heads = dict(heads)
    pieces, masks = {}, {}
    for head_frame, pig_frame, side, rest in PIECES:
        head = heads[head_frame]
        pivot_x = head_pivots[head_frame][0]
        mask = hair_below_ears(head, side, pivot_x)
        if back is not None and side in ("left", "right"):
            src, keep = front_piece(head, back, side, pivot_x, mask)
        else:
            src, keep = head, mask
            keep = np.where(np.arange(keep.shape[0])[:, None] < CUT_Y, _shrink(keep, EDGE_TRIM), keep)
        pieces[pig_frame] = warp_to_pigtail(piece_image(src, keep), head_pivots[head_frame], rest)
        masks[head_frame] = masks.get(head_frame, np.zeros_like(mask)) | mask
        heads[head_frame] = cut_from_head(head, mask)
    return heads, pieces, masks
