"""In-game head sprites (headbase / headbase_hat, front / side / back) from the concept art.

They are cut from the painting (tools/concept/awesome_isla_cutout.png).

The game draws the eyes and mouth from the separate, animated "face" symbol, so the
head itself must have a blank face, sitting where the template expects it:
  * the face is found by flood-filling the skin, and its holes (eyes, nose, mouth,
    blush) are filled with smoothly interpolated, lightly textured skin;
  * everything below the chin that belongs to the body (neck, shirt, arms, hands)
    is removed, keeping the long hair that hangs beside it;
  * side and back views use the matching turnaround sheets;
  * hat versions drop the bow and band (a hat covers the top of the head).
The result is scaled so the blank face matches the old head's face box, which is
what the template face/eye frames are drawn for.
"""

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray
from PIL import Image, ImageDraw, ImageFilter

HERE = Path(__file__).resolve().parent
CUTOUT = HERE / "concept" / "awesome_isla_cutout.png"

FRAME_W = 300
FRAME_H = 360  # include the full hair length before splitting off the moving locks
# where the blank face must land in the 300px-wide frames (from the template-fitted head)
FACE_FRONT = (94, 136, 218)  # left x, top y, right x
SKIN = np.array([241, 218, 188])
INK = np.array([16, 12, 9])
# The face is found the same way here and in concept_face.py, so both share these thresholds:
SOLID_ALPHA = 200  # painted pixels are more opaque than this
NEAR_SKIN = 34  # the largest channel difference from SKIN that still counts as face skin
HAZE_ALPHA = 8  # resampled pixels fainter than this are haze; the build would show a faint line

# The painting's face box in its own pixels: left x, top y, right x, bottom y (inclusive).
FaceBox = tuple[int, int, int, int]


def mask_image(arr: NDArray[np.bool_]) -> Image.Image:
    """Return a boolean mask as an 8-bit image (255 where set)."""
    return Image.fromarray((arr * 255).astype(np.uint8)).copy()


def flood(mask_img: Image.Image, seed: tuple[int, int], value: int = 128) -> NDArray[np.bool_]:
    """Flood-fill the mask image from seed, and return the filled region."""
    ImageDraw.floodfill(mask_img, seed, value)
    filled: NDArray[np.bool_] = np.asarray(mask_img) == value
    return filled


def grow(m: NDArray[np.bool_], px: int) -> NDArray[np.bool_]:
    """Dilate a mask by px pixels."""
    return np.asarray(mask_image(m).filter(ImageFilter.MaxFilter(px * 2 + 1))) > 127


def _fill_from(
    rgb: NDArray[np.float32], valid: NDArray[np.bool_], holes: NDArray[np.bool_], radius: int = 18
) -> NDArray[np.float32]:
    """Fill holes with a smooth average of the valid pixels (normalized convolution)."""
    out: NDArray[np.float32] = rgb.copy()
    for r in (radius, radius * 2, radius * 4):
        w_img = Image.fromarray((valid * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(r))
        w = np.asarray(w_img).astype(np.float32) / 255
        acc = np.zeros_like(rgb, dtype=np.float32)
        for c in range(3):
            ch = Image.fromarray((rgb[..., c] * valid).astype(np.uint8)).filter(ImageFilter.GaussianBlur(r))
            acc[..., c] = np.asarray(ch).astype(np.float32)
        ok = holes & (w > 0.05)
        out[ok] = acc[ok] / w[ok, None]
        holes = holes & ~ok
        if not holes.any():
            break
    return out


def _texture(shape: tuple[int, ...], amp: float, seed: int, scale: int = 3) -> NDArray[np.floating[Any]]:
    rng = np.random.default_rng(seed)
    n = rng.normal(0, 1, (shape[0] // scale + 1, shape[1] // scale + 1)).astype(np.float32)
    smooth = (
        np.asarray(
            Image.fromarray(((n - np.min(n)) / np.ptp(n) * 255).astype(np.uint8)).resize(
                (shape[1], shape[0]), Image.Resampling.BICUBIC
            )
        ).astype(np.float32)
        / 255
        - 0.5
    )
    return 1 + amp * smooth


def load() -> tuple[
    NDArray[np.float32],
    NDArray[np.float32],
    NDArray[np.bool_],
    NDArray[np.bool_],
    NDArray[np.bool_],
    FaceBox,
]:
    """Return the painting's head: rgb, alpha, filled face, ears, purple band and face box."""
    a = np.asarray(Image.open(CUTOUT).convert("RGBA")).astype(np.float32)
    rgb, alpha = a[..., :3].copy(), a[..., 3].copy()
    h, w = alpha.shape
    solid = alpha > SOLID_ALPHA

    # --- face: flood the skin from the middle of the forehead, then fill its holes
    near_skin = (np.abs(rgb - SKIN).max(2) < NEAR_SKIN) & solid
    face = flood(mask_image(near_skin), (w // 2, int(h * 0.45)))
    outside = flood(mask_image(~face), (0, 0))
    filled = face | ~outside
    holes = grow(filled & ~face, 3) & filled
    tex = _texture(rgb.shape[:2], 0.05, 3)[..., None]
    rgb_face = _fill_from(rgb, face & ~holes, holes)
    rgb[holes] = np.clip(rgb_face[holes] * tex[holes], 0, 255)

    ys, xs = np.nonzero(face)
    fbox = (int(np.min(xs)), int(np.min(ys)), int(np.max(xs)), int(np.max(ys)))

    # --- remove the body below the chin; keep the hair hanging beside it
    purple = (rgb[..., 0] - rgb[..., 1] > 40) & (rgb[..., 2] - rgb[..., 1] > 25)
    shirt = (rgb[..., 0] > 150) & (rgb[..., 1] > 135) & (np.abs(rgb[..., 0] - rgb[..., 2]) < 50)
    skin = (rgb[..., 0] > 215) & (rgb[..., 1] > 185)
    body = (purple | shirt | skin) & solid
    chin = fbox[3]
    # below the chin keep only the hanging hair: brown strands plus the ink right around them
    brown = (
        (rgb[..., 0] - rgb[..., 1] > 28)
        & (rgb[..., 0] - rgb[..., 2] > 35)
        & ~purple
        & (rgb[..., 1] < 185)
        & (alpha > 60)
    )
    hair_cols = grow(brown, 5) & ~grow(body & ~brown, 2)
    keep = np.ones_like(solid)
    keep[chin + 4 :] = hair_cols[chin + 4 :]
    # neck, collar and the hair behind the neck: everything under the jaw line, across the face
    # widening V under the jaw, so the locks fall away diagonally (behind the shoulders)
    ccx = (fbox[0] + fbox[2]) // 2
    fw = fbox[2] - fbox[0]
    jaw = np.full(w, chin)
    for x in range(fbox[0], fbox[2] + 1):
        col = np.nonzero(filled[:, x])[0]
        if len(col):
            jaw[x] = np.max(col) + 12
    for y in range(int(fbox[1] + (chin - fbox[1]) * 0.6), h):
        half = int(fw * 0.12 + max(0, y - chin + 40) * 0.9)
        x0, x1 = max(0, ccx - half), min(w, ccx + half + 1)
        cols = np.arange(x0, x1)
        under = cols[y >= jaw[cols]]
        keep[y, under] = False
    keep[int(h * 0.965) :] = False  # below the hair tips: only feet down there
    alpha = np.where(keep, alpha, 0)
    alpha[alpha < 40] = 0
    # drop stray bits (hand/shirt outline fragments) not connected to the head
    head = flood(mask_image(alpha > 0), (w // 2, int(h * 0.45)))
    alpha = np.where(head, alpha, 0)

    # ears: skin outside the face, beside it
    ears = skin & solid & ~filled
    ears[: fbox[1] + (fbox[3] - fbox[1]) // 4] = False
    ears[chin - 40 :] = False
    return rgb, alpha, filled, ears, purple & solid, fbox


# hair colours, from the painting's hair (shadow, middle, light) and its darkest strands
HAIR_SHADOW = np.array([112, 68, 37])
HAIR_MID = np.array([150, 100, 56])
HAIR_LIGHT = np.array([184, 128, 76])
HAIR_LINE = np.array([88, 50, 26])


def paint_hair(
    region: NDArray[np.bool_], crown: tuple[float, float], seed: int, strands: int = 260
) -> NDArray[np.float32]:
    """Paint hair over `region` (a painting-sized mask) as the painting draws it.

    The hair is brown, darker towards the edges, with strands that flow out of the crown
    and fall down. Returns an RGB array the size of the painting (only `region` is meaningful).
    """
    h, w = region.shape
    m = Image.fromarray((region * 255).astype(np.uint8))
    depth = np.asarray(m.filter(ImageFilter.GaussianBlur(28))).astype(np.float32) / 255
    depth = np.clip((depth - 0.35) / 0.5, 0, 1)[..., None]
    base = HAIR_SHADOW + (HAIR_MID - HAIR_SHADOW) * depth
    base = base * _texture((h, w), 0.08, seed + 1, scale=6)[..., None]
    img = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8), "RGB")
    draw = ImageDraw.Draw(img)
    rng = np.random.default_rng(seed)
    inside = grow(region, 6)
    cx, cy = crown
    for _strand in range(strands):
        ang = rng.uniform(-0.15, np.pi + 0.15)  # 0 = right, pi/2 = straight down
        r0 = rng.uniform(0, 50)
        x, y = cx + r0 * np.cos(ang), cy + r0 * np.sin(ang)
        dx, dy = np.cos(ang), np.sin(ang)
        pts = [(x, y)]
        for _ in range(400):
            dy += 0.035  # hair falls: bend towards straight down
            dx += rng.normal(0, 0.02)
            n = np.hypot(dx, dy)
            dx, dy = dx / n, dy / n
            x, y = x + dx * 7, y + dy * 7
            if not (0 <= x < w and 0 <= y < h) or not inside[int(y), int(x)]:
                break
            pts.append((x, y))
        if len(pts) < 4:
            continue
        kind = rng.random()
        if kind < 0.55:
            draw.line(pts, fill=tuple(HAIR_LINE), width=int(rng.integers(3, 6)), joint="curve")
        elif kind < 0.85:
            draw.line(pts, fill=tuple(HAIR_LIGHT), width=int(rng.integers(2, 5)), joint="curve")
        else:
            draw.line(pts, fill=tuple(INK), width=4, joint="curve")
    return np.asarray(img).astype(np.float32)


def outline(
    rgb: NDArray[np.float32], alpha: NDArray[np.float32], width: int = 10
) -> tuple[NDArray[np.float32], NDArray[np.float32]]:
    """Ink along the outside edge of the shape, like the painting's thick outline."""
    solid = alpha > 127
    alpha[~solid] = 0  # faint leftovers would otherwise become ink lines
    shrunk = np.asarray(mask_image(solid).filter(ImageFilter.MinFilter(width * 2 + 1))) > 127
    rgb[solid & ~shrunk] = INK
    alpha[solid & ~shrunk] = 255
    return rgb, alpha


def compose(
    rgb: NDArray[np.float32], alpha: NDArray[np.float32], ox: float, oy: float, s: float
) -> Image.Image:
    """Scale the colour and alpha by S, place them at (OX, OY) on a blank frame and clear faint haze."""
    img = Image.fromarray(np.dstack([np.clip(rgb, 0, 255), alpha]).astype(np.uint8), "RGBA")
    width = int(img.width * s)
    height = int(img.height * s)
    img = img.resize((width, height), Image.Resampling.LANCZOS)
    out = Image.new("RGBA", (FRAME_W, FRAME_H))
    out.alpha_composite(img, (round(float(ox)), round(float(oy))))
    arr = np.asarray(out).copy()
    arr[arr[..., 3] < HAZE_ALPHA] = 0
    return Image.fromarray(arr, "RGBA")


def placement(fbox: FaceBox) -> tuple[float, float, float]:
    """Return the scale and offset that put the painting's face on the front head frame.

    head pixel = painting pixel * s + (ox, oy).
    """
    s = (FACE_FRONT[2] - FACE_FRONT[0]) / (fbox[2] - fbox[0])
    return s, FACE_FRONT[0] - fbox[0] * s, FACE_FRONT[1] - fbox[1] * s


def turnaround(filename: str) -> Iterator[tuple[int, Image.Image]]:
    """Register the two views to the face, chin and crown of the front frame.

    Both sheets share coordinates so changing hats leaves the eye and hair in place.
    """
    sheet = Image.open(HERE / "concept" / filename).convert("RGBA")
    if sheet.size != (1774, 887):
        raise ValueError(f"Unexpected turnaround size for {filename}: {sheet.size}")
    for frame, left, x in [(1, 200, 39), (2, 1020, 42)]:
        tile = sheet.crop((left, 0, left + 560, 887))
        tile = tile.resize((224, 355), Image.Resampling.LANCZOS)
        # Drop low-alpha speckles around the ink before atlas compression.
        tile.putalpha(tile.getchannel("A").point(lambda v: v if v >= 12 else 0))
        canvas = Image.new("RGBA", (FRAME_W, FRAME_H))
        canvas.alpha_composite(tile, (x, 1))
        yield frame, canvas


def frames() -> dict[tuple[str, int], Image.Image]:
    """Return every head frame, keyed by (symbol, frame number)."""
    rgb, alpha, _, _, purple, fbox = load()
    s, ox, oy = placement(fbox)
    result = {("headbase", 0): compose(rgb, alpha, ox, oy, s)}

    # The front hat hides the crown. Fill the band with hair under its brim.
    crown = ((fbox[0] + fbox[2]) / 2, fbox[1] - 0.25 * (fbox[3] - fbox[1]))
    hair = paint_hair(alpha > 0, crown, seed=10)
    alpha[: int(fbox[1] - (fbox[3] - fbox[1]) * 0.30)] = 0
    band = grow(purple, 9) & (alpha > 0)
    rgb[band] = hair[band]
    rgb, alpha = outline(rgb, alpha, width=6)
    result["headbase_hat", 0] = compose(rgb, alpha, ox, oy, s)

    for folder, sheet in [("headbase", "turnaround.png"), ("headbase_hat", "turnaround_hat.png")]:
        for i, img in turnaround(sheet):
            result[folder, i] = img
    return result


if __name__ == "__main__":
    import sys

    dst = sys.argv[1] if len(sys.argv) > 1 else "."
    for (folder, i), img in frames().items():
        (Path(dst) / folder).mkdir(parents=True, exist_ok=True)
        img.save(Path(dst) / folder / f"{folder}-{i}.png")
    print("wrote head frames to", dst)
