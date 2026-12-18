"""Change a character's settings in place: `dst set` and `dst items`.

Each setting lives on one known line of the character's Lua, like
`TUNING.BRAVE_BEA_HEALTH = 150`. A change rewrites only the value on that line and
keeps everything else, line endings included. If the line can't be found exactly once
(because it was changed by hand), nothing is written and the error says which line.
"""

import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

import character
from templates import lua_escape, unescape_lua
from textfiles import newline_of, read, with_newlines, write

LUA_TEXT = r'((?:[^"\\\n]|\\.)*)'  # the inside of a "double-quoted" Lua string
LUA_INSIDE = LUA_TEXT[1:-1]  # the same, without capturing it
BIO_ENTRY = rf'\{{\s*title\s*=\s*"{LUA_INSIDE}"\s*,\s*desc\s*=\s*"{LUA_INSIDE}"\s*,?\s*\}},?'
BIO_PARTS = re.compile(rf'\{{\s*title\s*=\s*"{LUA_TEXT}"\s*,\s*desc\s*=\s*"{LUA_TEXT}"')
MAX_BIOS = 3
NUMBER = r"(-?\d+(?:\.\d+)?)"
WORD = r"([A-Za-z0-9_]+)"
ITEM = re.compile(r"[a-z0-9_]+")
LUA_COMMENT = re.compile(r"--[^\n]*")
LAST_ITEM = re.compile(r'("[a-z0-9_]+")([ \t]*(?:--[^\n]*)?\r?\n(?:[ \t]*(?:--[^\n]*)?\r?\n)*)\Z')
VERSION = re.compile(r"(\d+)\.(\d+)\.(\d+)")
GENDERS = ("FEMALE", "MALE", "ROBOT", "NEUTRAL", "PLURAL")
NAME = re.compile(r"[A-Za-z][A-Za-z0-9 '\-]{0,29}")
MAX_AUTHOR = 60
PARTS = ("major", "minor", "patch")
# The game's own characters' voices (inst.soundsname).
VOICES = (
    "wilson",
    "willow",
    "wolfgang",
    "wendy",
    "wx78",
    "wickerbottom",
    "woodie",
    "wes",
    "waxwell",
    "wathgrithr",
    "webber",
    "winona",
    "warly",
    "wortox",
    "wormwood",
    "wurt",
    "walter",
    "wanda",
)
# The voice a new character gets for its gender, unless one is given.
DEFAULT_VOICE = {
    "FEMALE": "willow",
    "MALE": "wilson",
    "ROBOT": "wx78",
    "NEUTRAL": "wilson",
    "PLURAL": "webber",
}
NAME_RULE = "up to 30 letters, digits, spaces, ' or -, starting with a letter"
VERSION_TEXT = r"(\d+\.\d+\.\d+)"


@dataclass(frozen=True)
class Place:
    """Where a setting's value is written: a file, and the patterns its line may match.

    Each pattern has one group, the value. {id} and {ID} stand for the character's id.
    """

    file: str
    patterns: tuple[str, ...]


@dataclass(frozen=True)
class Setting:
    """One setting `dst set` can change: its help text, how its value is checked, and where it is written."""

    help: str
    kind: str  # how the value is checked and written: a key of ENCODERS
    places: tuple[Place, ...]


def lua_line(name: str, kind_pattern: str = LUA_TEXT) -> Place:
    """Return the place of `NAME = "value"` in modmain.lua (NAME may use {id} and {ID})."""
    value = f'"{kind_pattern}"' if kind_pattern == LUA_TEXT else kind_pattern
    return Place("modmain.lua", (rf"^{name}\s*=\s*{value}",))


PREFAB = "scripts/prefabs/{id}.lua"
SETTINGS: dict[str, Setting] = {
    "full_name": Setting(
        f"full name, on the select screen and the Mods screen: {NAME_RULE}",
        "name",
        (
            Place("modinfo.lua", (rf'^name\s*=\s*"{LUA_TEXT}"',)),
            lua_line(r"STRINGS\.CHARACTER_NAMES\.{id}"),
            lua_line(r"STRINGS\.SKIN_NAMES\.{id}_none"),
        ),
    ),
    "name": Setting(
        f"the short name players see in the game, and in their pet's name: {NAME_RULE}",
        "name",
        (lua_line(r"STRINGS\.NAMES\.{ID}"),),
    ),
    "title": Setting(
        "title under the name on the select screen, like The Fearless (one line)",
        "line",
        (lua_line(r"STRINGS\.CHARACTER_TITLES\.{id}"),),
    ),
    "quote": Setting(
        "their quote on the select screen and in the wardrobe, without quote marks (one line)",
        "line",
        (
            Place("modmain.lua", (rf'^STRINGS\.CHARACTER_QUOTES\.{{id}}\s*=\s*"\\"{LUA_TEXT}\\""',)),
            Place("modmain.lua", (rf'^STRINGS\.SKIN_QUOTES\.{{id}}_none\s*=\s*"\\"{LUA_TEXT}\\""',)),
        ),
    ),
    "perks": Setting(
        "the perk lines on the select screen (use --perk, once per line)",
        "story",
        (lua_line(r"STRINGS\.CHARACTER_DESCRIPTIONS\.{id}"),),
    ),
    "bios": Setting(
        "the lobby's bio entries (use --bio, once per entry)",
        "bios",
        (Place("modmain.lua", (rf"^STRINGS\.CHARACTER_BIOS\.{{id}}\s*=\s*\{{((?:\s*{BIO_ENTRY})*\s*)\}}",)),),
    ),
    "survivability": Setting(
        "how hard they are to survive as: the game's characters use Slim, Grim or None",
        "line",
        (lua_line(r"STRINGS\.CHARACTER_SURVIVABILITY\.{id}"),),
    ),
    "about": Setting(
        "the 'about me' story in the lobby",
        "story",
        (lua_line(r"STRINGS\.CHARACTER_ABOUTME\.{id}"),),
    ),
    "health": Setting(
        "most health: any number above 0 (Wilson has 150)",
        "positive",
        (lua_line(r"TUNING\.{ID}_HEALTH", NUMBER),),
    ),
    "hunger": Setting(
        "most hunger: any number above 0 (Wilson has 150)",
        "positive",
        (lua_line(r"TUNING\.{ID}_HUNGER", NUMBER),),
    ),
    "sanity": Setting(
        "most sanity: any number above 0 (Wilson has 200)",
        "positive",
        (lua_line(r"TUNING\.{ID}_SANITY", NUMBER),),
    ),
    "speed": Setting(
        "walking speed, above 0: 1 is normal, 1.25 a quarter faster, 0.9 a little slower",
        "positive",
        (
            Place(
                PREFAB,
                (
                    rf"^local WALK_SPEED\s*=\s*{NUMBER}",
                    rf'SetExternalSpeedMultiplier\(inst, "{{id}}_speed_mod", {NUMBER}\)',
                ),
            ),
        ),
    ),
    "voice": Setting(
        "whose voice sounds they use: one of the game's characters, like "
        + ", ".join(VOICES[:6])
        + " (dst new picks one from the gender)",
        "voice",
        (Place(PREFAB, (rf'inst\.soundsname\s*=\s*"{WORD}"',)),),
    ),
    "gender": Setting(
        "FEMALE, MALE, ROBOT, NEUTRAL or PLURAL: "
        "how the game refers to them in death announcements and skeleton descriptions",
        "gender",
        (Place("modmain.lua", (rf'^AddModCharacter\("{{id}}",\s*"{WORD}"',)),),
    ),
    "description": Setting(
        "what the Mods screen says about the mod",
        "story",
        (Place("modinfo.lua", (rf'^description\s*=\s*"{LUA_TEXT}"',)),),
    ),
    "skin_description": Setting(
        "what the wardrobe says about their everyday look (one line)",
        "line",
        (lua_line(r"STRINGS\.SKIN_DESCRIPTIONS\.{id}_none"),),
    ),
    "author": Setting(
        "author, on the Mods screen (up to 60 characters)",
        "author",
        (Place("modinfo.lua", (rf'^author\s*=\s*"{LUA_TEXT}"',)),),
    ),
    "version": Setting(
        "version on the Mods screen, like 1.0.1 (or use --bump)",
        "version",
        (Place("modinfo.lua", (rf'^version\s*=\s*"{VERSION_TEXT}"',)),),
    ),
}

# Settings that change what's drawn on the nameplates or what add-ons write.
NAMEPLATE = "full_name"
ADDON_INPUT = "name"


# --------------------------------------------------------------------------- values


def check_number(value: str) -> str:
    """Check VALUE is a plain number, and return it."""
    if not re.fullmatch(NUMBER, value):
        raise ValueError(f"{value!r} isn't a number, like 150 or 1.25")
    return value


def check_positive(value: str) -> str:
    """Check VALUE is a number above 0, and return it."""
    if float(check_number(value)) <= 0:
        raise ValueError(f"{value!r} must be more than 0")
    return value


def check_voice(value: str) -> str:
    """Check VALUE is one of the game's character voices, and return it.

    Any other name plays no sound at all in the game.
    """
    if value not in VOICES:
        raise ValueError(f"{value!r} isn't one of the game's voices: use one of {', '.join(VOICES)}")
    return value


def check_word(value: str) -> str:
    """Check VALUE is only letters, digits and underscores, and return it."""
    if not re.fullmatch(WORD, value):
        raise ValueError(f"{value!r}: use letters, digits and _")
    return value


def check_gender(value: str) -> str:
    """Check VALUE is one of the game's genders, and return it in capitals."""
    if value.upper() not in GENDERS:
        raise ValueError(f"gender must be one of {', '.join(GENDERS)}")
    return value.upper()


def check_version(value: str) -> str:
    """Check VALUE looks like a version, 1.0.1, and return it."""
    if not VERSION.fullmatch(value):
        raise ValueError(f"{value!r}: a version looks like 1.0.1")
    return value


def check_name(value: str) -> str:
    """Check VALUE is an allowed in-game name (see NAME_RULE), and return it."""
    if not NAME.fullmatch(value):
        raise ValueError(f"{value!r}: a name is {NAME_RULE}")
    return value


def check_author(value: str) -> str:
    """Check VALUE is short, printable text for the author field, and return it."""
    if len(value) > MAX_AUTHOR or not value.isprintable():
        raise ValueError(f"author: use up to {MAX_AUTHOR} printable characters")
    return value


def check_line(value: str) -> str:
    """Check one line of text: not empty, and no line breaks or control characters."""
    if not value.strip() or not value.isprintable():
        raise ValueError(f"{value!r}: use one line of ordinary text")
    return value


def check_story(value: str) -> str:
    """Check text that may have several lines."""
    for line in value.split("\n"):
        check_line(line)
    return value


def check_bio(value: str) -> tuple[str, str]:
    """Split one bio entry, "Title: what it says", checking both parts."""
    title, _, desc = map(str.strip, value.partition(":"))
    if not (title and desc):
        raise ValueError(f"{value!r}: write a bio entry as Title: what it says, like 'Favorite Color: Green'")
    return check_line(title), check_line(desc)


def encode_bios(value: str) -> str:
    """Return the Lua entries of CHARACTER_BIOS for VALUE, one "Title: what it says" per line."""
    entries = list(map(check_bio, value.split("\n")))
    if len(entries) > MAX_BIOS:
        raise ValueError(f"the lobby shows up to {MAX_BIOS} bio entries: give it at most {MAX_BIOS} times")
    return "\n" + "\n".join(bio_line(title, desc) for title, desc in entries) + "\n"


def bio_line(title: str, desc: str) -> str:
    """Return one Lua entry of CHARACTER_BIOS for a title and its text."""
    return f'    {{ title = "{lua_escape(title)}", desc = "{lua_escape(desc)}" }},'


def decode_bios(text: str) -> str:
    """Return the bio entries in CHARACTER_BIOS's Lua as "Title: what it says" lines."""
    return "\n".join(
        f"{unescape_lua(title)}: {unescape_lua(desc)}" for title, desc in BIO_PARTS.findall(text)
    )


ENCODERS: dict[str, Callable[[str], str]] = {
    "bios": encode_bios,
    "name": lambda value: lua_escape(check_name(value)),
    "author": lambda value: lua_escape(check_author(value)),
    "line": lambda value: lua_escape(check_line(value)),
    "story": lambda value: lua_escape(check_story(value)),
    "number": check_number,
    "positive": check_positive,
    "word": check_word,
    "voice": check_voice,
    "gender": check_gender,
    "version": check_version,
}


DECODERS: dict[str, Callable[[str], str]] = {"bios": decode_bios}


def value_of(root: Path, name: str) -> str:
    """Return setting NAME's value as people write it (unescaped; bios as "Title: text" lines)."""
    return decoded(name, current(root, name))


def decoded(name: str, raw: str) -> str:
    """Return RAW, setting NAME's text as written in the Lua, as people write it."""
    return DECODERS.get(SETTINGS[name].kind, unescape_lua)(raw)


def encoded(name: str, value: str) -> str:
    """Return VALUE as it's written into the Lua for setting NAME (checked and escaped)."""
    try:
        return ENCODERS[SETTINGS[name].kind](value)
    except ValueError as exc:
        raise ValueError(f"--{OPTION_NAMES.get(name, name.replace('_', '-'))}: {exc}") from None


# Settings written by an option of another name, one line each time it's given.
OPTION_NAMES = {"perks": "perk", "bios": "bio"}


# --------------------------------------------------------------------------- finding values


def pattern(root: Path, text: str) -> re.Pattern[str]:
    """Return the regular expression TEXT with the character's id filled in, matching line by line."""
    return re.compile(
        text.replace("{id}", re.escape(root.name)).replace("{ID}", re.escape(root.name.upper())), re.MULTILINE
    )


def matches(root: Path, text: str, place: Place) -> list[re.Match[str]]:
    """Return every place in TEXT where one of PLACE's patterns matches."""
    return [found for wanted in place.patterns for found in pattern(root, wanted).finditer(text)]


READABLE = (
    (VERSION_TEXT, "1.0.0"),
    (LUA_TEXT, "..."),
    (NUMBER, "N"),
    (WORD, "..."),
    (r"\s*=\s*", " = "),
    (r",\s*", ", "),
    ('\\\\"', "\x00"),
    ("\\", ""),
    ("\x00", '\\"'),
    ("^", ""),
)


def readable(root: Path, place: Place) -> str:
    """Return PLACE's line as people write it, like `TUNING.BEA_HEALTH = N`."""
    text = place.patterns[0]
    for regex, plain in READABLE:
        text = text.replace(regex, plain)
    return text.replace("{id}", root.name).replace("{ID}", root.name.upper())


def only_match(root: Path, text: str, place: Place) -> re.Match[str]:
    """Return the one line PLACE describes in TEXT, or raise saying what's wrong."""
    found = matches(root, text, place)
    if len(found) != 1:
        where = place.file.replace("{id}", root.name)
        count = "can't find" if not found else f"found {len(found)} of"
        raise ValueError(f"{where}: {count} the line `{readable(root, place)}` (changed by hand?)")
    return found[0]


def file_of(root: Path, place: Place) -> Path:
    """Return the path of the file PLACE writes in, for the character at ROOT."""
    return root / place.file.replace("{id}", root.name)


def current(root: Path, name: str) -> str:
    """Return setting NAME's value as written in the character's Lua (still escaped)."""
    place = SETTINGS[name].places[0]
    return only_match(root, read(file_of(root, place)), place).group(1)


def replaced(root: Path, text: str, place: Place, value: str) -> str:
    """Return TEXT with the value on PLACE's line replaced by VALUE.

    Raises ValueError unless the line is found exactly once.
    """
    found = only_match(root, text, place)
    return text[: found.start(1)] + value + text[found.end(1) :]


# --------------------------------------------------------------------------- set


def bumped(version: str, part: str) -> str:
    """Return VERSION with PART (major, minor or patch) counted up, and the parts after it reset."""
    numbers = [int(number) for number in check_version(version).split(".")]
    index = PARTS.index(part)
    return ".".join(str(n) for n in [*numbers[:index], numbers[index] + 1, *[0] * (2 - index)])


def planned_texts(root: Path, changes: Mapping[str, str]) -> dict[Path, str]:
    """Return every file CHANGES touch, with its new text. Raises before anything is written."""
    texts: dict[Path, str] = {}
    for name, value in changes.items():
        texts = with_setting(root, texts, name, encoded(name, value))
    return texts


def with_setting(root: Path, texts: Mapping[Path, str], name: str, value: str) -> dict[Path, str]:
    """Return TEXTS with setting NAME's new VALUE written into each file it lives in."""
    new = dict(texts)
    for place in SETTINGS[name].places:
        path = file_of(root, place)
        text = new.get(path) or read(path)
        new[path] = replaced(root, text, place, with_newlines(value, newline_of(text)))
    return new


def differing(texts: Mapping[Path, str]) -> list[Path]:
    """Return the paths whose new text is different from what is on disk."""
    return [path for path, text in texts.items() if read(path) != text]


def write_changed(texts: Mapping[Path, str]) -> list[Path]:
    """Write the files whose text changed. Returns them."""
    changed = differing(texts)
    for path in changed:
        write(path, texts[path])
    return changed


def name_lines_setting(root: Path, full_name: str) -> character.Settings | None:
    """Return character.json with new nameplate text for FULL_NAME, or None if it has none."""
    settings = character.read_settings(root)
    ui = settings.get("ui", {})
    if "name_lines" not in ui:
        return None
    return {**settings, "ui": {**ui, "name_lines": name_lines(full_name)}}


def name_lines(full_name: str) -> list[str]:
    """Return the nameplate text: one line, or two for names of more than one word."""
    words = full_name.upper().split()
    middle = (len(words) + 1) // 2
    return [" ".join(part) for part in (words[:middle], words[middle:]) if part]


def update_name_lines(root: Path, full_name: str) -> bool:
    """Put FULL_NAME on the nameplates' settings. Returns whether that changed anything."""
    settings = name_lines_setting(root, full_name)
    if settings is None or settings == character.read_settings(root):
        return False
    character.write_settings(root, settings)
    return True


@dataclass(frozen=True)
class Result:
    """What `set` changed, and what has to happen next."""

    changed: list[str]
    rebuild: bool
    refresh_addons: bool


def apply_set(root: Path, changes: Mapping[str, str]) -> Result:
    """Change the character's settings. Returns what changed."""
    changed = write_changed(planned_texts(root, changes))
    plates = NAMEPLATE in changes and update_name_lines(root, changes[NAMEPLATE])
    paths = relative_paths(root, changed) + ["character.json"] * plates
    return Result(paths, rebuild=plates, refresh_addons=ADDON_INPUT in changes and bool(changed))


def relative_paths(root: Path, paths: Iterable[Path]) -> list[str]:
    """Return PATHS relative to ROOT, with forward slashes."""
    return [path.relative_to(root).as_posix() for path in paths]


# --------------------------------------------------------------------------- starting items


def items_pattern(root: Path) -> re.Pattern[str]:
    """Match the starting items list: its first line, its item lines, and its closing brace.

    The list must be written with `{` ending the first line and `}` on a line of its own;
    every line between them is indented or blank.
    """
    name = rf"^TUNING\.GAMEMODE_STARTING_ITEMS\.DEFAULT\.{re.escape(root.name.upper())}"
    head = rf"{name}\s*=\s*\{{[ \t]*(?:--[^\n]*)?\r?\n"
    return re.compile(rf"({head})((?:[ \t]+[^\n]*\n|[ \t]*\r?\n)*)(^\}})", re.MULTILINE)


def items_block(root: Path, text: str) -> re.Match[str]:
    """Return the match for the starting items list in TEXT, raising ValueError if it can't be found."""
    found = items_pattern(root).search(text)
    if found is None:
        raise ValueError(
            f"modmain.lua: can't find the starting items list. Write it as "
            f"`TUNING.GAMEMODE_STARTING_ITEMS.DEFAULT.{root.name.upper()} = {{`, one item per line, "
            "then `}` on a line of its own"
        )
    return found


def starting_items(root: Path) -> list[str]:
    """Return the items the character starts with (not counting add-ons' items)."""
    body = LUA_COMMENT.sub("", items_block(root, read(root / "modmain.lua")).group(2))
    return re.findall(r'"([a-z0-9_]+)"', body)


def check_item(item: str) -> str:
    """Check ITEM looks like a game item name, and return it."""
    if not ITEM.fullmatch(item):
        raise ValueError(f"{item!r}: an item is the game's name for it, like flint or spear")
    return item


def with_item(body: str, item: str, newline: str) -> str:
    """Return BODY with ITEM added as its last line."""
    return with_last_comma(body) + f'    "{check_item(item)}",{newline}'


def with_last_comma(body: str) -> str:
    """Return BODY with a comma after its last item, so another can follow it."""
    return LAST_ITEM.sub(r"\1,\2", body, count=1)


def without_item(body: str, item: str) -> str:
    """Return BODY without its last line for ITEM. Raises if there's none."""
    lines = re.findall(rf'^[ \t]*"{re.escape(item)}",?[ \t]*(?:--[^\n]*)?\r?\n', body, re.MULTILINE)
    if not lines:
        raise ValueError(f"the character doesn't start with {item}")
    index = body.rindex(lines[-1])
    return body[:index] + body[index + len(lines[-1]) :]


def edited_items(body: str, add: Iterable[str], remove: Iterable[str], newline: str) -> str:
    """Return BODY with the items in REMOVE taken out and then the items in ADD put in."""
    for item in remove:
        body = without_item(body, item)
    for item in add:
        body = with_item(body, item, newline)
    return body


def change_items(root: Path, add: Sequence[str], remove: Sequence[str]) -> list[str]:
    """Add and remove starting items. Returns the new list."""
    path = root / "modmain.lua"
    text = read(path)
    found = items_block(root, text)
    body = edited_items(found.group(2), add, remove, newline_of(text))
    write(path, text[: found.start(2)] + body + text[found.end(2) :])
    return starting_items(root)
