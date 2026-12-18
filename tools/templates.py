"""Filling in templates: {{placeholder}} becomes its value.

In Lua files every value is written as the inside of a "double-quoted" Lua string, so a
name like `Bea "the Brave"` or an author with a backslash can't break the code.
"""

import re
from collections.abc import Mapping
from pathlib import PurePath

PLACEHOLDER = re.compile(r"\{\{(\w+)\}\}")
LUA_ESCAPES = {"\\": "\\\\", '"': '\\"', "\n": "\\n", "\r": "\\r"}


def lua_escape(value: str) -> str:
    """Return VALUE made safe inside a double-quoted Lua string."""
    return "".join(LUA_ESCAPES.get(char, char) for char in value)


def unescape_lua(text: str) -> str:
    """Return the text a double-quoted Lua string stands for (undoing lua_escape)."""
    return re.sub(r"\\(.)", lambda match: {"n": "\n", "r": "\r"}.get(match.group(1), match.group(1)), text)


def fill(text: str, values: Mapping[str, str]) -> str:
    """Return TEXT with every {{placeholder}} replaced from VALUES."""

    def value(match: re.Match[str]) -> str:
        if match.group(1) not in values:
            raise ValueError(f"unknown placeholder {match.group(0)}")
        return values[match.group(1)]

    return PLACEHOLDER.sub(value, text)


def for_file(target: PurePath | str, values: Mapping[str, str]) -> dict[str, str]:
    """Return VALUES as they should be written into the file TARGET (escaped for Lua)."""
    if PurePath(target).suffix != ".lua":
        return dict(values)
    return {key: lua_escape(value) for key, value in values.items()}


def fill_file(target: PurePath | str, text: str, values: Mapping[str, str]) -> str:
    """Return TEXT, the template of the file TARGET, filled in with VALUES."""
    return fill(text, for_file(target, values))
