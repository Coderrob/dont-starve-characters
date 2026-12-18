"""Rename the names inside an anim.bin, for `dst rename`.

An item's rig (tools/items/<id>_<item>/anim.bin) names its bank, symbols and layers after
the character, like "brave_bea_bow". The file keeps each name as a hash, and lists the
names themselves at the end. Renaming the character must change both, or the rebuilt
item plays no animation (its bank is still the old name). This walks the file's
structure and changes only the hashes in bank, symbol and layer fields: never bytes that
merely look like a hash.
"""

import struct
from collections.abc import Callable, Iterable, Mapping

from bildfmt import kleihash

HEADER = struct.Struct("<5I")  # version, element, frame, event and animation counts
FRAME_BOX = 16  # x, y, w, h
ELEMENT = 40  # symbol hash, frame, layer hash, 2x3 transform, depth
LAYER_AT = 8  # where an element's layer hash is


class Patcher:
    """Walks an anim.bin, replacing hashes in place in a copy of it."""

    def __init__(self, data: bytes, hashes: Mapping[int, int]) -> None:
        """Start at the first animation of DATA, to replace each hash in HASHES with its new one."""
        self.data, self.hashes, self.at = bytearray(data), hashes, 4 + HEADER.size
        self.table = 0  # where the list of names starts, once the animations are walked

    def u32(self) -> int:
        """Read the next whole number and move past it."""
        value: int = struct.unpack_from("<I", self.data, self.at)[0]
        self.at += 4
        return value

    def skip(self, size: int) -> None:
        """Move past SIZE bytes, refusing to go past the end."""
        if self.at + size > len(self.data):
            raise ValueError("anim.bin ends too soon")
        self.at += size

    def patch(self, offset: int) -> None:
        """Replace the hash at OFFSET if it's one of the renamed names."""
        old: int = struct.unpack_from("<I", self.data, offset)[0]
        struct.pack_into("<I", self.data, offset, self.hashes.get(old, old))

    def animation(self) -> None:
        """Patch one animation: its bank, and every element's symbol and layer."""
        self.skip(self.u32() + 1)  # name, facings
        self.patch(self.at)
        self.skip(8)  # bank, frame rate
        for _ in range(self.u32()):
            self.frame()

    def frame(self) -> None:
        """Patch one frame's elements."""
        self.skip(FRAME_BOX)
        self.skip(4 * self.u32())  # events
        for _ in range(self.u32()):
            self.patch(self.at)
            self.patch(self.at + LAYER_AT)
            self.skip(ELEMENT)


def renamed_anim(data: bytes, rename: Callable[[str], str]) -> bytes:
    """Return anim.bin DATA with every name RENAME changes changed: its hash and its text."""
    if data[:4] != b"ANIM":
        raise ValueError("not an anim.bin")
    names = name_table(walked(Patcher(data, {})))
    patcher = walked(Patcher(data, renamed_hashes(names.values(), rename)))
    return bytes(patcher.data[: patcher.table]) + table_bytes([rename(name) for name in names.values()])


def renamed_hashes(names: Iterable[str], rename: Callable[[str], str]) -> dict[int, int]:
    """Return each name's hash mapped to its renamed name's hash."""
    return {kleihash(name): kleihash(rename(name)) for name in names}


def walked(patcher: Patcher) -> Patcher:
    """Patch every animation in PATCHER's data, leaving it at the list of names."""
    for _ in range(HEADER.unpack_from(patcher.data, 4)[4]):
        patcher.animation()
    patcher.table = patcher.at
    return patcher


def name_table(patcher: Patcher) -> dict[int, str]:
    """Read the names listed after the animations, by hash."""
    names = {}
    for _ in range(patcher.u32()):
        key = patcher.u32()
        size = patcher.u32()
        names[key] = bytes(patcher.data[patcher.at : patcher.at + size]).decode("utf-8")
        patcher.skip(size)
    return names


def table_bytes(names: list[str]) -> bytes:
    """Return the list of names as anim.bin keeps it: a count, then each hash and text."""
    out = struct.pack("<I", len(names))
    for name in names:
        text = name.encode("utf-8")
        out += struct.pack("<II", kleihash(name), len(text)) + text
    return out
