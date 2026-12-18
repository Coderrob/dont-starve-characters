"""Minimal Klei KTEX (.tex) reader/writer for Don't Starve Together mods.

Supports DXT5 (encode + decode) and uncompressed RGBA (decode).
Requires: numpy, pillow.
"""

import struct
from pathlib import Path

import numpy as np
import numpy.typing as npt
from PIL import Image

PF_DXT1, PF_DXT3, PF_DXT5, PF_RGBA, PF_RGB = 0, 1, 2, 4, 5

# Texels at or below this alpha don't count when choosing a block's colour endpoints.
INVISIBLE_ALPHA = 8


# --------------------------------------------------------------------------- #
# DXT5 decode
# --------------------------------------------------------------------------- #
def _rgb565(c: npt.NDArray[np.integer]) -> npt.NDArray[np.int32]:
    r = ((c >> 11) & 31) * 255 // 31
    g = ((c >> 5) & 63) * 255 // 63
    b = (c & 31) * 255 // 31
    return np.stack([r, g, b], -1).astype(np.int32)


def _decode_dxt5(data: bytes, w: int, h: int) -> npt.NDArray[np.uint8]:
    bw, bh = max(1, (w + 3) // 4), max(1, (h + 3) // 4)
    blocks = np.frombuffer(data, dtype=np.uint8)[: bw * bh * 16].reshape(-1, 16)
    a0 = blocks[:, 0].astype(np.int32)
    a1 = blocks[:, 1].astype(np.int32)
    abits = np.zeros(len(blocks), dtype=np.uint64)
    for i in range(6):
        abits |= blocks[:, 2 + i].astype(np.uint64) << np.uint64(8 * i)
    alpha_tab = np.zeros((len(blocks), 8), np.int32)
    alpha_tab[:, 0], alpha_tab[:, 1] = a0, a1
    gt = a0 > a1
    for i in range(1, 7):
        alpha_tab[:, 1 + i] = np.where(gt, ((7 - i) * a0 + i * a1) // 7, 0)
    for i in range(1, 5):
        alpha_tab[:, 1 + i] = np.where(gt, alpha_tab[:, 1 + i], ((5 - i) * a0 + i * a1) // 5)
    alpha_tab[:, 6] = np.where(gt, alpha_tab[:, 6], 0)
    alpha_tab[:, 7] = np.where(gt, alpha_tab[:, 7], 255)
    aidx = np.stack([((abits >> np.uint64(3 * i)) & np.uint64(7)).astype(np.int32) for i in range(16)], -1)
    alpha = np.take_along_axis(alpha_tab, aidx, 1)

    c0 = blocks[:, 8].astype(np.int32) | (blocks[:, 9].astype(np.int32) << 8)
    c1 = blocks[:, 10].astype(np.int32) | (blocks[:, 11].astype(np.int32) << 8)
    p0, p1 = _rgb565(c0), _rgb565(c1)
    pal = np.stack([p0, p1, (2 * p0 + p1) // 3, (p0 + 2 * p1) // 3], 1)
    cbits = (
        blocks[:, 12].astype(np.uint32)
        | (blocks[:, 13].astype(np.uint32) << 8)
        | (blocks[:, 14].astype(np.uint32) << 16)
        | (blocks[:, 15].astype(np.uint32) << 24)
    )
    cidx = np.stack([((cbits >> (2 * i)) & 3).astype(np.int64) for i in range(16)], -1)
    rgb = np.take_along_axis(pal, cidx[:, :, None].repeat(3, 2), 1)
    px: npt.NDArray[np.uint8] = np.concatenate([rgb, alpha[:, :, None]], -1).astype(np.uint8)  # (n,16,4)
    px = px.reshape(bh, bw, 4, 4, 4).transpose(0, 2, 1, 3, 4).reshape(bh * 4, bw * 4, 4)
    return px[:h, :w]


# --------------------------------------------------------------------------- #
# DXT5 encode (bounding-box endpoints, vectorised)
# --------------------------------------------------------------------------- #
def _to565(rgb: npt.NDArray[np.integer]) -> npt.NDArray[np.int32]:
    r = (rgb[..., 0].astype(np.int32) * 31 + 127) // 255
    g = (rgb[..., 1].astype(np.int32) * 63 + 127) // 255
    b = (rgb[..., 2].astype(np.int32) * 31 + 127) // 255
    return (r << 11) | (g << 5) | b


def _encode_dxt5(img: npt.NDArray[np.uint8]) -> bytes:
    h, w = img.shape[:2]
    bh, bw = (h + 3) // 4, (w + 3) // 4
    pad = np.zeros((bh * 4, bw * 4, 4), np.uint8)
    pad[:h, :w] = img
    blk = pad.reshape(bh, 4, bw, 4, 4).transpose(0, 2, 1, 3, 4).reshape(-1, 16, 4).astype(np.int32)
    n = len(blk)
    out = np.zeros((n, 16), np.uint8)

    # alpha: 8-value mode, a0 > a1
    a = blk[:, :, 3]
    amax, amin = a.max(1), a.min(1)
    same = amax == amin
    a0 = amax.copy()
    a1 = np.where(same, np.maximum(amin - 1, 0), amin)
    a0 = np.where(same & (amax == 0), 1, a0)
    a1 = np.where(same & (amax == 0), 0, a1)
    tab = np.stack([a0, a1] + [((7 - i) * a0 + i * a1) // 7 for i in range(1, 7)], 1)
    aidx = np.abs(a[:, :, None] - tab[:, None, :]).argmin(2).astype(np.uint64)
    abits = np.zeros(n, np.uint64)
    for i in range(16):
        abits |= aidx[:, i] << np.uint64(3 * i)
    out[:, 0], out[:, 1] = a0, a1
    for i in range(6):
        out[:, 2 + i] = ((abits >> np.uint64(8 * i)) & np.uint64(255)).astype(np.uint8)

    # colour: weight transparent texels out of the endpoint search
    rgb = blk[:, :, :3]
    vis = (a > INVISIBLE_ALPHA)[:, :, None]
    big = np.where(vis, rgb, 10**6).min(1)
    small = np.where(vis, rgb, -1).max(1)
    none = ~vis.any(1)[:, 0]
    big[none] = 0
    small[none] = 0
    c0 = _to565(small)
    c1 = _to565(big)
    swap = c0 < c1
    c0, c1 = np.where(swap, c1, c0), np.where(swap, c0, c1)
    eq = c0 == c1
    p0, p1 = _rgb565(c0), _rgb565(c1)
    pal = np.stack([p0, p1, (2 * p0 + p1) // 3, (p0 + 2 * p1) // 3], 1)
    d = ((rgb[:, :, None, :] - pal[:, None, :, :]) ** 2).sum(-1)
    cidx = d.argmin(2).astype(np.uint32)
    cidx[eq] = 0
    cbits = np.zeros(n, np.uint32)
    for i in range(16):
        cbits |= cidx[:, i] << np.uint32(2 * i)
    out[:, 8], out[:, 9] = c0 & 255, c0 >> 8
    out[:, 10], out[:, 11] = c1 & 255, c1 >> 8
    for i in range(4):
        out[:, 12 + i] = (cbits >> np.uint32(8 * i)) & 255
    return out.tobytes()


# --------------------------------------------------------------------------- #
# File level
# --------------------------------------------------------------------------- #
def read_tex(path: Path | str) -> Image.Image:
    """Return the top mip as a PIL RGBA image (top row first)."""
    return decode_tex(Path(path).read_bytes())


def decode_tex(data: bytes) -> Image.Image:
    """Decode a KTEX payload directly from a game archive."""
    if data[:4] != b"KTEX":
        raise ValueError("Invalid KTEX signature")
    bits = struct.unpack_from("<I", data, 4)[0]
    pf = (bits >> 4) & 31
    nmips = (bits >> 13) & 31
    off = 8
    mips = []
    for _ in range(nmips):
        w, h, _pitch, size = struct.unpack_from("<HHHI", data, off)
        mips.append((w, h, size))
        off += 10
    if not mips or off + sum(level[2] for level in mips) > len(data):
        raise ValueError("Missing or truncated KTEX mip data")
    w, h, size = mips[0]
    raw = data[off : off + size]
    if pf == PF_DXT5:
        px = _decode_dxt5(raw, w, h)
    elif pf == PF_RGBA:
        px = np.frombuffer(raw, np.uint8).reshape(h, w, 4)
    else:
        raise NotImplementedError(f"pixel format {pf}")
    # KTEX stores rows bottom-up
    return Image.fromarray(np.ascontiguousarray(px[::-1]), "RGBA")


def write_tex(img: Image.Image, path: Path | str, *, mips: bool = True) -> None:
    """Write a PIL image as a DXT5 KTEX with a full premultiplied mip chain."""
    img = img.convert("RGBA")
    levels = [img]
    if mips:
        while levels[-1].width > 1 or levels[-1].height > 1:
            p = levels[-1]
            levels.append(p.resize((max(1, p.width // 2), max(1, p.height // 2)), Image.Resampling.LANCZOS))
    headers, blobs = b"", b""
    for lv in levels:
        arr = np.asarray(lv, dtype=np.uint8).astype(np.float32)
        # Klei textures are premultiplied alpha
        arr[:, :, :3] *= arr[:, :, 3:4] / 255.0
        arr = np.clip(arr + 0.5, 0, 255).astype(np.uint8)[::-1]
        blob = _encode_dxt5(arr)
        bw = max(1, (lv.width + 3) // 4)
        headers += struct.pack("<HHHI", lv.width, lv.height, bw * 16, len(blob))
        blobs += blob
    bits = (0 | (PF_DXT5 << 4) | (1 << 9) | (len(levels) << 13) | (3 << 18) | (0xFFF << 20)) & 0xFFFFFFFF
    Path(path).write_bytes(b"KTEX" + struct.pack("<I", bits) + headers + blobs)


def unpremultiply(img: Image.Image) -> Image.Image:
    """Return the image with colours divided back by alpha, undoing premultiplied alpha."""
    arr = np.asarray(img.convert("RGBA")).astype(np.float32)
    a = arr[:, :, 3:4]
    arr[:, :, :3] = np.where(a > 0, arr[:, :, :3] * 255.0 / np.maximum(a, 1), 0)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")
