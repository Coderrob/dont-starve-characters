"""Generate Awesome Isla's UI images (portraits, avatars, icons, name plates)
from her body-part art, then compile every PNG to KTEX + atlas XML.

usage: python make_isla_ui.py <mod_root>
Reads exported/awesome_isla/ parts; writes images/, bigportraits/, modicon.*
"""
import os
import random
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from ktex import write_tex

CHAR = "awesome_isla"
NAME_PLATE = ["AWESOME", "ISLA"]  # the name banner's words, one line each (one or two lines)
GOLD_PAPER = (226, 190, 120)
GREY_PAPER = (110, 110, 110)


# regions of the concept cutout (719x1331)
FACE_BOX = (60, 170, 660, 900)    # band, hair and face: avatars, map icon, mod icon
UPPER_BOX = (0, 0, 719, 980)      # bow to shoulders: save slot
BOW_BOX = (120, 0, 680, 360)      # just the bow: ghost avatar


def fit(img, size, scale=1.0, anchor=(0.5, 0.5), crop_box=None):
    if crop_box:
        img = img.crop(crop_box)
    bb = img.getbbox()
    img = img.crop(bb)
    s = min(size[0] / img.width, size[1] / img.height) * scale
    img = img.resize((max(1, int(img.width * s)), max(1, int(img.height * s))), Image.LANCZOS)
    out = Image.new("RGBA", size)
    out.alpha_composite(img, (int((size[0] - img.width) * anchor[0]), int((size[1] - img.height) * anchor[1])))
    return out


def outline(img, color, px):
    a = img.getchannel("A").filter(ImageFilter.MaxFilter(px * 2 + 1))
    base = Image.new("RGBA", img.size, color + (0,))
    base.putalpha(a)
    base.alpha_composite(img)
    return base


def silhouette(img):
    out = Image.new("RGBA", img.size, (0, 0, 0, 0))
    out.putalpha(img.getchannel("A"))
    return Image.composite(Image.new("RGBA", img.size, (0, 0, 0, 255)), out, img.getchannel("A"))


# --------------------------------------------------------------------------- #
# name plates: cut-paper letters with a drop shadow, DST style
# --------------------------------------------------------------------------- #
def paper(size, base, seed):
    r = np.random.default_rng(seed)
    noise = r.normal(0, 1, (size[1] // 4 + 1, size[0] // 4 + 1))
    n = Image.fromarray(((noise - noise.min()) / np.ptp(noise) * 255).astype(np.uint8)).resize(size, Image.BICUBIC)
    n = np.asarray(n.filter(ImageFilter.GaussianBlur(2))).astype(np.float32) / 255 - 0.5
    fine = r.normal(0, 6, (size[1], size[0]))
    arr = np.clip(np.array(base, np.float32)[None, None, :] * (1 + 0.22 * n[:, :, None]) + fine[:, :, None], 0, 255)
    img = Image.fromarray(arr.astype(np.uint8), "RGB").convert("RGBA")
    d = ImageDraw.Draw(img)
    rr = random.Random(seed)
    for _ in range(40):  # little specks like the game's letters
        x, y = rr.randrange(size[0]), rr.randrange(size[1])
        d.ellipse((x, y, x + rr.randint(1, 3), y + rr.randint(1, 3)), fill=(60, 40, 30, 200))
    return img


def name_plate(text_lines, base, seed):
    W, H = 876, 434
    font_path = "C:/Windows/Fonts/impact.ttf"
    mask = Image.new("L", (W, H))
    rr = random.Random(3)
    sizes = [150, 190]
    y = 18
    for line, fs in zip(text_lines, sizes):
        font = ImageFont.truetype(font_path, fs)
        widths = [font.getbbox(ch)[2] for ch in line]
        total = sum(widths) + 6 * (len(line) - 1)
        x = (W - total) // 2
        for ch, w in zip(line, widths):
            g = Image.new("L", (w + 60, fs + 80))
            ImageDraw.Draw(g).text((30, 10), ch, font=font, fill=255)
            g = g.rotate(rr.uniform(-7, 7), resample=Image.BICUBIC)
            mask.paste(Image.new("L", g.size, 255), (x - 30, y + rr.randint(-8, 8)), g)
            x += w + 6
        y += fs + 20
    letters = paper((W, H), base, seed)
    letters.putalpha(mask)
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    shadow.putalpha(mask.filter(ImageFilter.GaussianBlur(6)).point(lambda v: int(v * 0.55)))
    out = Image.new("RGBA", (W, H))
    out.alpha_composite(shadow, (10, 12))
    out.alpha_composite(letters)
    return out


# --------------------------------------------------------------------------- #
# compile to .tex + .xml
# --------------------------------------------------------------------------- #
def compile_png(png_path, element_name=None):
    img = Image.open(png_path).convert("RGBA")
    w, h = img.size
    W = 1
    while W < w:
        W *= 2
    H = 1
    while H < h:
        H *= 2
    padded = Image.new("RGBA", (W, H))
    padded.paste(img, (0, 0))
    base = os.path.splitext(png_path)[0]
    tex_name = os.path.basename(base) + ".tex"
    write_tex(padded, base + ".tex")
    u1, u2 = 0.5 / W, (w - 0.5) / W
    v1, v2 = 1 - (h - 0.5) / H, 1 - 0.5 / H
    with open(base + ".xml", "w", newline="\n") as f:
        f.write('<Atlas><Texture filename="%s" /><Elements><Element name="%s" u1="%s" u2="%s" v1="%s" v2="%s" />'
                '</Elements></Atlas>' % (tex_name, element_name or tex_name, u1, u2, v1, v2))


def main(root):
    def p(*parts):
        return os.path.join(root, *parts)

    # the concept art, cut out of its background by tools/cutout_concept.py
    fig = Image.open(p("tools", "concept", CHAR + "_cutout.png")).convert("RGBA")
    face_crop = fig.crop(FACE_BOX)

    frame = Image.open(p("tools", "templates", "bigportrait_frame.png")).convert("RGBA")
    big = frame.copy()
    big.alpha_composite(fit(fig, (300, 500)), (96, 118))
    big.save(p("bigportraits", CHAR + ".png"))
    # oval portrait for the base skin, shown by the wardrobe / skin screens
    big.save(p("bigportraits", CHAR + "_none.png"))

    fit(fig, (188, 284), 0.96, (0.5, 1.0)).save(p("images", "selectscreen_portraits", CHAR + ".png"))
    silhouette(fit(fig, (188, 284), 0.96, (0.5, 1.0))).save(p("images", "selectscreen_portraits", CHAR + "_silho.png"))
    fit(fig, (120, 104), 1.0, (0.5, 0.0), crop_box=UPPER_BOX).save(p("images", "saveslot_portraits", CHAR + ".png"))

    avatar = fit(face_crop, (64, 64), 0.98)
    avatar.save(p("images", "avatars", "avatar_" + CHAR + ".png"))
    silhouette(avatar).save(p("images", "avatars", "self_inspect_" + CHAR + ".png"))
    fit(outline(fit(face_crop, (64, 64), 0.86), (170, 30, 40), 2), (64, 64)).save(p("images", "map_icons", CHAR + ".png"))

    ghost = Image.open(p("tools", "templates", "avatar_ghost.png")).convert("RGBA")
    bow = fit(fig.crop(BOW_BOX), (32, 22))
    ghost.alpha_composite(bow, (17, 0))
    ghost.save(p("images", "avatars", "avatar_ghost_" + CHAR + ".png"))

    mod = Image.open(p("tools", "templates", "modicon_frame.png")).convert("RGBA")
    mod.alpha_composite(fit(face_crop, (104, 104)), (12, 12))
    mod.save(p("modicon.png"))

    name_plate(NAME_PLATE, GREY_PAPER, 1).save(p("images", "names_" + CHAR + ".png"))
    name_plate(NAME_PLATE, GOLD_PAPER, 2).save(p("images", "names_gold_" + CHAR + ".png"))

    jobs = [
        (p("bigportraits", CHAR + ".png"), None),
        # the skins UI looks up "<skin>_oval.tex" inside bigportraits/<skin>.xml
        (p("bigportraits", CHAR + "_none.png"), CHAR + "_none_oval.tex"),
        (p("images", "selectscreen_portraits", CHAR + ".png"), None),
        (p("images", "selectscreen_portraits", CHAR + "_silho.png"), None),
        (p("images", "saveslot_portraits", CHAR + ".png"), None),
        (p("images", "avatars", "avatar_" + CHAR + ".png"), None),
        (p("images", "avatars", "avatar_ghost_" + CHAR + ".png"), None),
        (p("images", "avatars", "self_inspect_" + CHAR + ".png"), None),
        (p("images", "map_icons", CHAR + ".png"), None),
        # name plates must use "<char>.tex" as the element name (see images/notes)
        (p("images", "names_" + CHAR + ".png"), CHAR + ".tex"),
        (p("images", "names_gold_" + CHAR + ".png"), CHAR + ".tex"),
        (p("modicon.png"), None),
    ]
    for path, element in jobs:
        compile_png(path, element)
        print("compiled", os.path.relpath(path, root))


if __name__ == "__main__":
    main(sys.argv[1])
