"""What's still placeholder in a character, and what to do next.

`dst new` makes a character that works straight away: the template's body art, a
simple drawn figure for the portraits, and starter text ("Hello, Constant!"). This
module finds what's still like that, so `dst verify`, `dst list` and `dst new` can say
so, and suggests the commands that replace it.
"""

import re
from functools import partial
from pathlib import Path

from PIL import Image

import addons
import character
import edit
import item_art
import scaffold
import speech
from textfiles import read

TOOLS = Path(__file__).resolve().parent
BODY_RIG = TOOLS / "templates" / "esctemplate_parts"
PLACEHOLDER_FIGURE = "tools/concept/{id}_figure.png"

# The text settings `dst new` starts with example text.
STARTER_TEXT = ("title", "quote", "perks", "about", "bios", "description", "skin_description")
TEMPLATE = TOOLS.parent / "common" / "templates" / "character"
SPEECH = speech.FILE
NAME_PLACEHOLDER = re.compile(r"\{\{(?:name|full_name)\}\}")

DST = "python -m uv run tools/dst.py"
GUIDES = {
    "start": "docs/2-start-your-character.md",
    "code": "docs/3-write-the-code.md",
    "art": "docs/4-make-the-art.md",
    "test": "docs/5-test-your-character.md",
    "share": "docs/6-share-your-character.md",
}


# --------------------------------------------------------------------------- art


def has_template_body(root: Path) -> bool:
    """Whether every body sprite is still the template rig's, byte for byte."""
    sprites = sorted((root / "exported" / root.name).rglob("*.png"))
    return bool(sprites) and all(is_rig_copy(root, sprite) for sprite in sprites)


def is_rig_copy(root: Path, sprite: Path) -> bool:
    """Return whether SPRITE is byte-for-byte the template rig's sprite of the same name."""
    rig = BODY_RIG / sprite.relative_to(root / "exported" / root.name)
    return rig.is_file() and rig.read_bytes() == sprite.read_bytes()


def has_placeholder_figure(root: Path) -> bool:
    """Whether the portraits are still made from the figure `dst new` drew."""
    figure = PLACEHOLDER_FIGURE.format(id=root.name)
    if character.read_settings(root).get("ui", {}).get("figure") != figure:
        return False
    return (root / figure).is_file() and is_starter_figure(root, root / figure)


def is_starter_figure(root: Path, figure: Path) -> bool:
    """Return whether the picture FIGURE is the one `dst new` drew for ROOT."""
    with Image.open(figure) as image:
        if image.size != scaffold.FIGURE_SIZE:
            return False
        # Renaming changes the colour chosen for new figures, but not their silhouette.
        return bool(
            image.convert("RGBA").getchannel("A") == scaffold.starter_figure(root.name).getchannel("A")
        )


# --------------------------------------------------------------------------- text


def template_text(root: Path, relative: str) -> str:
    """Return the template's RELATIVE file with the character's id filled in (names left as they are)."""
    return read(TEMPLATE / relative).replace("{{id}}", root.name).replace("{{ID}}", root.name.upper())


def starter_pattern(root: Path, name: str) -> re.Pattern[str]:
    """Return a pattern for the value `dst new` gave setting NAME, whatever the character's names."""
    place = edit.SETTINGS[name].places[0]
    raw = edit.only_match(root, template_text(root, place.file), place).group(1)
    parts = NAME_PLACEHOLDER.split(edit.decoded(name, raw))
    return re.compile(".+".join(re.escape(part) for part in parts), re.DOTALL)


def is_starter_text(root: Path, name: str) -> bool:
    """Return whether text setting NAME still has what `dst new` gave it (false if changed by hand)."""
    try:
        return bool(starter_pattern(root, name).fullmatch(edit.value_of(root, name)))
    except (ValueError, OSError):  # changed by hand, or no such file yet (an art-only project)
        return False


def has_starter_speech(root: Path) -> bool:
    """Tell whether the speech file still has only the template's example lines."""
    path = root / SPEECH.format(id=root.name)
    return path.is_file() and speech_lines(read(path)) == speech_lines(
        template_text(root, "scripts/speech_{{id}}.lua")
    )


def speech_lines(text: str) -> list[str]:
    """Return TEXT's lines of code: no comments, blank lines or line-ending differences."""
    return list(filter(is_code, (line.strip() for line in text.splitlines())))


def is_code(line: str) -> bool:
    """Return whether LINE is code, not blank or a comment."""
    return bool(line) and not line.startswith("--")


def starter_text(root: Path) -> list[str]:
    """Return the text settings that still have what `dst new` gave them, and "speech" if it's the example."""
    found = list(filter(partial(is_starter_text, root), STARTER_TEXT))
    return found + (["speech"] if has_starter_speech(root) else [])


# --------------------------------------------------------------------------- summary


def placeholders(root: Path) -> list[str]:
    """Return what's still placeholder: "body art", "portraits", and starter text settings."""
    art = [
        label
        for label, found in (
            ("body art", has_template_body(root)),
            ("portraits", has_placeholder_figure(root)),
        )
        if found
    ]
    return art + starter_text(root)


def note(root: Path) -> str:
    """Return a short note on what's still placeholder, or "" when nothing is."""
    found = placeholders(root)
    return f"still placeholder: {', '.join(found)} (see `dst next {root.name}`)" if found else ""


def next_steps(root: Path, *, built: bool) -> list[str]:
    """Return the commands that would take ROOT from where it is to playable and its own."""
    found = [*placeholders(root), *missing_powers(root)]
    steps = [step for wanted, step in steps_for(root.name, found) if wanted]
    art = [*item_art_steps(root), *item_art_problem_step(root)]
    return [*steps, *art, *build_step(root.name, built=built), install_step(root.name)]


def item_art_problem_step(root: Path) -> list[str]:
    """Return a step to fix the items' own art when `dst verify` would find a wrong name in it."""
    try:
        found = item_art.problems(root)
    except (ValueError, OSError) as error:
        found = [str(error)]
    return [f"fix its item art ({found[0]}): {DST} verify {root.name} lists it all"] if found else []


def item_art_steps(root: Path) -> list[str]:
    """Return a step for each item still on the game's stand-in art, or not using its own art yet."""
    return list(filter(None, (item_art_step(root, preset) for preset in item_art.items(root))))


def item_art_step(root: Path, preset: str) -> str:
    """Return the step for one item's art, or "" when it uses its own."""
    step = ITEM_ART_STEPS.get(item_art.art_state(root, preset), "")
    return step.format(dst=DST, id=root.name, preset=preset, guide=GUIDES["art"])


ITEM_ART_STEPS = {
    item_art.STAND_IN: "draw the {preset}'s own art (it borrows the game's now)  (guide: {guide})",
    item_art.READY: "use the {preset}'s own art: {dst} add item {id} {preset}  (guide: {guide})",
}


def missing_powers(root: Path) -> list[str]:
    """Return ["powers"] when the character has no add-ons yet."""
    return [] if addons.installed(root) else ["powers"]


def build_step(character_id: str, *, built: bool) -> list[str]:
    """Return the step to build the art, or none if it's already built."""
    return [] if built else [f"build its art: {DST} build {character_id}"]


def install_step(character_id: str) -> str:
    """Return the step to try the character in the game."""
    return f"try it in the game: {DST} install {character_id}  (guide: {GUIDES['test']})"


def steps_for(character_id: str, found: list[str]) -> list[tuple[bool, str]]:
    """Return (whether it's needed, the step) for each kind of step, in the order to do them."""
    options = text_options(found)
    start, art, code = (f"(guide: {GUIDES[name]})" for name in ("start", "art", "code"))
    return [
        (bool(options), f"write its own text: {DST} set {character_id} {options}  {start}"),
        ("portraits" in found, f"use your painting: {DST} art {character_id} --painting <picture>  {art}"),
        ("body art" in found, f"draw its body sprites in exported/{character_id}/  {art}"),
        (
            "speech" in found,
            f"write what it says in {SPEECH.format(id=character_id)}: {DST} speech {character_id}  {code}",
        ),
        ("powers" in found, f"give it powers: `{DST} list` shows the perks, pets and items  {code}"),
    ]


def text_options(found: list[str]) -> str:
    """Return the `dst set` options for the starter text settings in FOUND."""
    return " ".join(TEXT_OPTIONS[name] for name in found if name in TEXT_OPTIONS)


TEXT_OPTIONS = {
    "title": '--title "The ..."',
    "quote": '--quote "..."',
    "perks": '--perk "..." --perk "..."',
    "about": '--about "..."',
    "bios": '--bio "Favorite Color: ..." --bio "Favorite Thing: ..."',
    "description": '--description "..."',
    "skin_description": '--skin-description "..."',
}
