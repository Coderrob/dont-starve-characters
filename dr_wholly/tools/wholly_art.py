"""Register Dr Wholly's paintings on the shared survivor and ghost rigs."""

import sys
from pathlib import Path

from PIL import Image

import character
from sprites import SpriteSet, recolor

# The builder runs in a temporary mod copy. Resolve the helpers from the toolkit.
sys.path.append(str(character.TOOLS.parent / "awesome_isla" / "tools"))
import face_frames as faces
import ghost_art
import leftover_frames
from make_isla_art import blush, outfit

PALETTE = {
    "skin": (251, 235, 214),
    "blush": (224, 151, 120),
    "shirt": (177, 102, 66),
    "sleeves": (185, 112, 75),
    "stitching": (211, 143, 98),
    "letters": (0, 0, 0),
    "leggings": (23, 18, 16),
    "shoes": (251, 236, 213),
}


def load(path: Path) -> Image.Image:
    """Read a registered sprite and retain its alpha channel."""
    with Image.open(path) as source:
        return source.convert("RGBA")


class Expressions(faces.FaceBuilder):
    """Use the template's blink timing and expression bank with the painted features."""

    def __init__(self, parts: SpriteSet, source: Path) -> None:
        """Anchor the feature cutouts relative to the resting eyes."""
        self.k, self.face_scale = 0.237, 1.08
        names = ("eye_left", "eye_right", "mouth", "nose", "brows", "dimples_left", "dimples_right")
        self.f = {name: (load(source / (name + ".png")), (0, 0)) for name in names}
        self.mouth_w = 30
        px, py = parts.pivot("face", 0)
        self.eye0 = [
            {**e, "c": (e["c"][0] - px, e["c"][1] - py)} for e in faces.template_eyes(parts.image("face", 0))
        ]
        self.mid0 = (-9, 9)
        self.at = {"eye_left": (-37, 9), "eye_right": (19, 9)}

    def _profile(self, out: Image.Image, placed: list[faces.PlacedEye], pivot: faces.Point) -> None:
        faces.paste(out, self.f["mouth"][0], (pivot[0] - 1, pivot[1] + 45), 0.15)
        faces.paste(out, self.f["brows"][0].crop((0, 0, 190, 94)), (pivot[0] - 25, pivot[1] - 12), 0.17)
        for (x, y), kx, ky, name in placed:
            eye = self.f[name][0]
            faces.paste(out, eye, (pivot[0] + x, pivot[1] + y - 6), (kx, ky), faces.white_centre(eye))

    def _front(self, idx: int, out: Image.Image, placed: list[faces.PlacedEye], pivot: faces.Point) -> None:
        dx, dy = self.shift(idx)
        x, y = pivot[0] + self.mid0[0] + dx, pivot[1] + self.mid0[1] + dy
        for (ex, ey), kx, ky, name in placed:
            eye = self.f[name][0]
            faces.paste(out, eye, (pivot[0] + ex, pivot[1] + ey), (kx, ky), faces.white_centre(eye))
        if idx in (0, 1, 2, 3, 8, 19):
            faces.paste(out, self.f["brows"][0], (x - 7, y - 26), self.k)
        faces.paste(out, self.f["nose"][0], (x + 3, y + 21), self.k)
        kind = faces.MOUTHS.get(idx, "small")
        if kind == "smile":
            for name, offset in (("dimples_left", -26), ("dimples_right", 27)):
                faces.paste(out, self.f[name][0], (x + offset, y + 41), self.k)
        self._mouth(out, kind, (x + 2, y + 44))


def tile(sheet: Image.Image, index: int) -> Image.Image:
    """Find the ink bounds of one cell, ignoring faint edge pixels."""
    threshold = 50
    x, y = index % 3 * 512, index // 3 * 512
    cell = sheet.crop((x, y, x + 512, y + 512))
    bounds = cell.getchannel("A").point(lambda a: 255 if a > threshold else 0).getbbox()
    return cell.crop(bounds)


def sweater(parts: SpriteSet, sheet: Image.Image) -> None:
    """Align the knit body and hem to each normal torso pose."""
    views = [tile(sheet, i) for i in range(3)]
    for i in parts.indices("torso"):
        if i in (9, 10):
            continue
        body = parts.image("torso", i)
        left, t, r, b = body.getbbox()
        view = views[2 if i in (6, 7, 8) else 1 if i in (3, 4, 5) else 0]
        frame = Image.new("RGBA", body.size)
        faces.paste(
            frame,
            view,
            ((left + r) / 2, (t + b) / 2 + 2),
            ((r - left + 6) / view.width, (b - t + 12) / view.height),
        )
        parts.replace("torso", i, frame)
        pelvis = parts.image("torso_pelvis", i)
        left, _top, right, bottom = pelvis.getbbox()
        hem = views[2].crop((0, 250, views[2].width, views[2].height))
        lower = Image.new("RGBA", pelvis.size)
        faces.paste(
            lower, hem, ((left + right) / 2, bottom - 10), ((right - left + 5) / hem.width, 21 / hem.height)
        )
        parts.replace("torso_pelvis", i, lower)


def attach_curl(ghost: SpriteSet, symbol: str, i: int, curl: Image.Image) -> None:
    """Seat the curl on the crown and keep the original animation anchor."""
    body = ghost.image(symbol, i)
    left, t, r, _ = body.getbbox()
    width = round((r - left) * 0.51)
    extra = max(0, round(width * 0.36) - t)
    frame = Image.new("RGBA", (body.width, body.height + extra))
    frame.alpha_composite(body, (0, extra))
    faces.paste(frame, curl, ((left + r) / 2 + width * 0.12, t + extra + width * 0.17), width / curl.width)
    x, y = ghost.pivot(symbol, i)
    ghost.replace(symbol, i, frame, (x, y + extra))


def special_poses(parts: SpriteSet, sheet: Image.Image) -> None:
    """Match the shock skull's ivory bones and suppress the starter tutu."""
    parts.clear("skirt")
    bones = {
        "arm_upper": (5, 6),
        "arm_upper_skin": (2,),
        "leg": (9, 10),
        "torso": (10,),
        "torso_pelvis": (10,),
    }
    for symbol, frames in bones.items():
        for i in frames:
            parts.replace(symbol, i, recolor(parts.image(symbol, i), (255, 255, 255), PALETTE["skin"]))
    # Keep the grip and taper of the special held prop.
    prop = recolor(parts.image("hand", 15), (173, 153, 107), PALETTE["sleeves"])
    parts.replace("hand", 15, prop)
    pin = sheet.crop((288, 186, 368, 292))
    faces.paste(parts.image("torso", 10), pin, (95, 50), 0.17)


def ghost_details(ghost: SpriteSet, expressions: Expressions) -> None:
    """Carry the cup's mint color through every phase of the ghost animation."""
    for symbol in ("ghost_body", "ghost_tail", "ghost_FX"):
        ghost.transform(symbol, lambda im, _i: recolor(im, (252, 251, 219), (221, 246, 228)))
    ghost.transform("ghost_eyes", lambda im, i: ghost_art.eyes(im, i, expressions.f))
    lids = ghost.image("ghost_eyes", 3).copy()
    # Register the painted outer lashes at the ends of the closed lids.
    left = expressions.f["eye_left"][0].crop((0, 51, 38, 76))
    right = expressions.f["eye_right"][0].crop((142, 44, 174, 69))
    faces.paste(lids, left, (56, 113), 0.38)
    faces.paste(lids, left, (62, 113), 0.32)
    faces.paste(lids, right, (193, 141), 0.40)
    faces.paste(lids, right, (188, 139), 0.35)
    ghost.replace("ghost_eyes", 3, lids)


def generate(root: Path, config: dict[str, str]) -> None:
    """Write the two registered rigs and the idle ghost portrait."""
    source = root / "tools" / "concept"
    sheet = load(source / "parts.png")
    parts = SpriteSet(Path(config["template"]) / "esctemplate.scml")
    hair = SpriteSet(root / "tools/hair/hair.scml")
    for symbol in ("hair", "hairfront", "hair_hat", "hairpigtails", "tail", "face_sail"):
        parts.clear(symbol)
    for symbol in ("headbase", "headbase_hat", "hairpigtails"):
        for i in hair.indices(symbol):
            parts.replace(symbol, i, hair.image(symbol, i), hair.pivot(symbol, i))
    for symbol, index, width, centre in (("headbase", 4, 205, 167), ("headbase_hat", 5, 130, 178)):
        skull = tile(sheet, index)
        frame = Image.new("RGBA", (300, 360))
        faces.paste(frame, skull, (156, centre), width / skull.width)
        parts.replace(symbol, 3, frame)
    expressions = Expressions(parts, source)
    parts.transform("face", lambda im, i: expressions.build(i, im, parts.pivot("face", i)))
    parts.transform("cheeks", lambda im, _i: blush(im, PALETTE["blush"]))
    outfit(parts, PALETTE, "")
    sweater(parts, sheet)
    special_poses(parts, sheet)
    # Keep the profile over the sweater during the forward lean of an attack.
    for symbol, indices in (("headbase", (1,)), ("headbase_hat", (1,)), ("face", (4, 5, 6, 7))):
        for i in indices:
            x, y = parts.pivot(symbol, i)
            parts.replace(symbol, i, parts.image(symbol, i), (x + 7, y - 5))
    icon = leftover_frames.swap_icon(parts.image("SWAP_ICON", 0), source / "dr_wholly_figure.png")
    parts.replace("SWAP_ICON", 0, icon)
    parts.save(root / "exported" / root.name)

    ghost = SpriteSet(Path(config["ghost_template"]) / "ghost_template.scml")
    ghost.clear("ghost_hairpigtails")
    ghost_details(ghost, expressions)
    curl = tile(sheet, 3)
    for symbol in ("ghost_tail", "ghost_body", "ghost_FX"):
        for i in (8, 9) if symbol == "ghost_FX" else ghost.indices(symbol):
            attach_curl(ghost, symbol, i, curl)
    ghost.save(root / "exported" / f"ghost_{root.name}_build")
    portrait = ghost.image("ghost_tail", 0).copy()
    x, y = ghost.pivot("ghost_tail", 0)
    ex, ey = ghost.pivot("ghost_eyes", 0)
    portrait.alpha_composite(ghost.image("ghost_eyes", 0), (round(x + 6.75 - ex), round(y - 421.7 - ey)))
    portrait.save(source / "ghost_portrait.png")
