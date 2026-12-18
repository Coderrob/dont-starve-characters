"""The dst command line, run in a scratch repository: new characters, add-ons, set, items, art, rename.

Every refusal is checked by its message too, so a test can't pass because the command
failed for some other reason.
"""

import io
import json
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import MagicMock, patch

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tools"))

import addons
import character
import dst
import edit
import lua_libs
import rename
import scaffold
import stamp
from textfiles import read, write
from verify import installer_problems

ISLA = REPO / "awesome_isla"
UNUSABLE = 2


def snapshot(root: Path) -> dict[str, bytes]:
    """Return every file under ROOT except its art, by path."""
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in sorted(root.rglob("*"))
        if path.is_file() and "exported" not in path.parts
    }


def text_files(root: Path) -> dict[str, bytes]:
    """Return the character's code and settings (no pictures, builds or build stamp)."""
    return {
        name: data
        for name, data in snapshot(root).items()
        if name.endswith((".lua", ".json", ".md")) and not name.endswith("build-stamp.json")
    }


class Scratch(unittest.TestCase):
    """A scratch repository holding install.sh, with dst pointed at it."""

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name).resolve()
        shutil.copyfile(REPO / "install.sh", self.repo / "install.sh")
        repo = patch.object(character, "REPO", self.repo)
        repo.start()
        self.addCleanup(repo.stop)
        self.out = self.err = ""

    def run_dst(self, *argv: str) -> int:
        """Run dst, keeping what it printed in self.out and self.err."""
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = dst.main(list(argv))
        self.out, self.err = out.getvalue(), err.getvalue()
        return code

    def assert_ok(self, *argv: str) -> None:
        self.assertEqual(self.run_dst(*argv), 0, self.err)

    def assert_refused(self, says: str, *argv: str) -> None:
        """Assert dst refuses ARGV (exit 2) with a message containing SAYS."""
        self.assertEqual(self.run_dst(*argv), UNUSABLE, (argv, self.out, self.err))
        self.assertIn(says, self.err, argv)

    def new(self, name: str = "brave_bea", full_name: str = "Brave Bea", *more: str) -> Path:
        self.assert_ok("new", name, "--name", full_name, "--no-build", "--author", "t", *more)
        return self.repo / name

    def isla(self) -> Path:
        root = self.repo / "awesome_isla"
        shutil.copytree(
            ISLA, root, ignore=shutil.ignore_patterns("exported", "anim", "images", "bigportraits")
        )
        return root


class New(Scratch):
    def test_fills_every_placeholder(self) -> None:
        root = self.new()
        for path, data in snapshot(root).items():
            if path.endswith((".lua", ".json", ".md")):
                self.assertNotIn("{{", data.decode("utf-8"), path)
        self.assertIn('STRINGS.NAMES.BRAVE_BEA = "Bea"', read(root / "modmain.lua"))
        self.assertTrue((root / "exported/brave_bea/brave_bea.scml").is_file())
        self.assertTrue((root / "exported/ghost_brave_bea_build/ghost_brave_bea_build.scml").is_file())
        self.assertEqual((root / "install.sh").read_bytes(), (REPO / "install.sh").read_bytes())
        self.assertEqual(character.config(root)["ui"]["head_box"], "auto")
        self.assertIn("Next: python -m uv run tools/dst.py build brave_bea", self.out)

    def test_a_recorded_font_may_be_missing_elsewhere(self) -> None:
        made = scaffold.ui_settings("bea", "Bea", "impact.ttf")
        self.assertEqual((made["font"], made["reuse_nameplates_if_font_missing"]), ("impact.ttf", True))
        self.assertNotIn("reuse_nameplates_if_font_missing", scaffold.ui_settings("bea", "Bea", None))

    def test_name_lines(self) -> None:
        self.assertEqual(edit.name_lines("Bea"), ["BEA"])
        self.assertEqual(edit.name_lines("Brave Little Bea"), ["BRAVE LITTLE", "BEA"])

    def test_refuses_bad_or_taken_names(self) -> None:
        self.new()
        for says, argv in (
            ("already exists", ("brave_bea", "--name", "Bea")),
            ("lowercase letters", ("Brave", "--name", "Bea")),
            ("a name is up to 30", ("dot_bea", "--name", "Bea.")),
            ("a name is up to 30", ("long_bea", "--name", "B" * 31)),
            ("a name is up to 30", ("empty_bea", "--name", "")),
            ("taken by the game or by Lua", ("end", "--name", "End")),
            ("taken by the game or by Lua", ("wilson", "--name", "Wilson")),
            ("taken by the game or by Lua", ("con", "--name", "Con")),
            ("author:", ("long_bea", "--name", "Bea", "--author", "x" * 61)),
            ("author:", ("tab_bea", "--name", "Bea", "--author", "a\tb")),
            ("no add-on kind 'nothing'", ("pet_bea", "--name", "Bea", "--with", "nothing")),
            ("no perk preset 'nope'", ("perk_bea", "--name", "Bea", "--with", "perk:nope")),
            ("choose a perk preset", ("perk_bea", "--name", "Bea", "--with", "perk")),
        ):
            self.assert_refused(says, "new", *argv, "--no-build")
        self.assertEqual(sorted(path.name for path in self.repo.iterdir()), ["brave_bea", "install.sh"])

    def test_accepts_the_longest_name(self) -> None:
        self.new("long_bea", "B" * 30)

    def test_escapes_the_author_in_lua(self) -> None:
        root = self.new("oneil", "Bea O'Neil", "--author", 'Rob "the" O\\Brien')
        self.assertIn('author = "Rob \\"the\\" O\\\\Brien"', read(root / "modinfo.lua"))

    def test_uses_no_author_without_git(self) -> None:
        with patch("shutil.which", return_value=None):
            self.assert_ok("new", "bea", "--name", "Bea", "--no-build")
        self.assertIn('author = ""', read(self.repo / "bea" / "modinfo.lua"))

    def test_a_failure_leaves_nothing_behind(self) -> None:
        with patch.object(scaffold, "copy_art", side_effect=OSError("disk full")):
            self.assert_refused("disk full", "new", "brave_bea", "--name", "Brave Bea", "--author", "t")
        self.assertEqual([path.name for path in self.repo.iterdir()], ["install.sh"])
        self.new()  # and trying again works

    def test_with_addons(self) -> None:
        root = self.new("brave_bea", "Brave Bea", "--with", "pet", "--with", "perk:damage")
        self.assertEqual(sorted(addons.installed(root)), [("perk", "damage"), ("pet", "tallbird")])

    def test_builds_unless_told_not_to(self) -> None:
        with patch.object(dst, "build", return_value="built") as build:
            self.assert_ok("new", "bea", "--name", "Bea", "--author", "t")
        build.assert_called_once()
        self.assertIn("Next: python -m uv run tools/dst.py install bea", self.out)
        with patch.object(dst, "build", side_effect=ValueError("bad art")):
            self.assertEqual(self.run_dst("new", "zed", "--name", "Zed", "--author", "t"), 1)
        self.assertIn("bad art", self.err)


class AddOns(Scratch):
    def test_add_is_repeatable_and_remove_undoes_it(self) -> None:
        root = self.new()
        before = snapshot(root)
        self.assert_ok("add", "pet", "brave_bea")
        added = snapshot(root)
        self.assertIn("scripts/prefabs/brave_bea_tallbird.lua", added)
        self.assertIn("scripts/brave_bea_petkit/pet.lua", added)
        self.assertEqual(addons.installed(root), [("pet", "tallbird")])
        self.assert_ok("add", "pet", "brave_bea")
        self.assertEqual(snapshot(root), added)
        self.assert_ok("remove", "pet", "brave_bea")
        self.assertEqual(snapshot(root), before)
        self.assert_ok("add", "pet", "brave_bea")
        self.assertEqual(snapshot(root), added)

    def test_keeps_line_endings(self) -> None:
        root = self.new()
        main = root / "modmain.lua"
        main.write_bytes(main.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
        self.assert_ok("add", "pet", "brave_bea")
        text = main.read_bytes()
        self.assertIn(b"dst add-on", text)
        self.assertEqual(text.count(b"\n"), text.count(b"\r\n"))

    def test_a_windows_checkout_of_its_files_is_still_its_own(self) -> None:
        root = self.new()
        self.assert_ok("add", "pet", "brave_bea")
        for name in addons.record(character.read_settings(root), "pet", "tallbird")["files"]:
            path = root / name
            path.write_bytes(path.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
        self.assert_ok("set", "brave_bea", "--name", "Bee")
        self.assertNotIn("kept your", self.out)
        self.assertIn("Bee's pet Tallbird", read(root / "scripts/brave_bea_tallbird_def.lua"))

    def test_never_overwrites_or_deletes_edited_files_unless_forced(self) -> None:
        for name in ("scripts/prefabs/brave_bea_tallbird.lua", "scripts/brave_bea_tallbird_def.lua"):
            with self.subTest(name=name):
                self.check_edited_file_is_kept(name)

    def check_edited_file_is_kept(self, name: str) -> None:
        shutil.rmtree(self.repo / "brave_bea", ignore_errors=True)
        root = self.new()
        self.assert_ok("add", "pet", "brave_bea")
        mine = root / name
        made = mine.read_bytes()
        mine.write_bytes(made + b"-- mine\n")
        self.assert_ok("add", "pet", "brave_bea")
        self.assertIn("kept your", self.out)
        self.assertTrue(mine.read_bytes().endswith(b"-- mine\n"))
        self.assert_ok("remove", "pet", "brave_bea")
        self.assertIn("left your changed", self.out)
        self.assertTrue(mine.read_bytes().endswith(b"-- mine\n"))
        self.assertNotIn("dst add-on", read(root / "modmain.lua"))
        self.assert_ok("add", "pet", "brave_bea", "--force")
        self.assertEqual(mine.read_bytes(), made)
        mine.write_bytes(made + b"-- mine\n")
        self.assert_ok("remove", "pet", "brave_bea", "--force")
        self.assertFalse(mine.exists())

    def test_refreshes_files_it_wrote_when_the_name_changes(self) -> None:
        root = self.new()
        self.assert_ok("add", "pet", "brave_bea")
        self.assert_ok("set", "brave_bea", "--name", "Bee")
        self.assertIn("Bee's pet Tallbird", read(root / "scripts/brave_bea_tallbird_def.lua"))
        self.assertEqual(addons.problems(root), [])

    def test_nothing_changes_when_it_fails(self) -> None:
        root = self.new()
        character.write_settings(root, {**character.read_settings(root), "lua": ["nope"]})
        before = snapshot(root)
        self.assert_refused("unknown shared Lua libraries ['nope']", "add", "pet", "brave_bea")
        self.assertEqual(snapshot(root), before)

    def test_a_damaged_record_is_reported(self) -> None:
        root = self.new("brave_bea", "Brave Bea", "--with", "pet")
        damaged_records: tuple[object, ...] = ([], {"pet tallbird": 1}, {"pet tallbird": {"files": []}})
        for damaged in damaged_records:
            character.write_settings(root, {**character.read_settings(root), "addons": damaged})
            self.assert_refused('"addons" is damaged', "add", "pet", "brave_bea")
            self.assertEqual(self.run_dst("verify", "brave_bea"), 1)
            self.assertIn('"addons" is damaged', self.err)

    def test_reads_character_json_with_a_bom(self) -> None:
        root = self.new()
        settings = root / "character.json"
        settings.write_bytes(b"\xef\xbb\xbf" + settings.read_bytes())
        self.assert_ok("add", "pet", "brave_bea")
        data = character.read_settings(root)
        self.assertEqual(list(data)[:2], ["id", "lua"])
        self.assertEqual(data["ui"]["head_box"], "auto")

    def test_a_damaged_block_is_reported_not_doubled(self) -> None:
        root = self.new()
        self.assert_ok("add", "pet", "brave_bea")
        main = root / "modmain.lua"
        write(main, read(main).replace("-- [end add-on: pet tallbird]", "-- the end"))
        self.assert_refused("block is damaged", "add", "pet", "brave_bea")
        self.assert_refused("block is damaged", "remove", "pet", "brave_bea")
        self.assertEqual(read(main).count("[dst add-on: pet tallbird]"), 1)

    def test_remove_keeps_libraries_the_character_still_uses(self) -> None:
        root = self.isla()
        self.assert_ok("remove", "pet", "awesome_isla")
        self.assertEqual(character.config(root)["lua"], ["lines"])
        self.assertFalse((root / "scripts/awesome_isla_petkit").exists())
        self.assertEqual(lua_libs.problems(root, ["lines"]), [])

    def test_remove_finds_requires_however_they_are_written(self) -> None:
        root = self.new()
        self.assert_ok("add", "pet", "brave_bea")
        prefab = root / "scripts/prefabs/brave_bea.lua"
        write(prefab, read(prefab) + "\nlocal Lines = require('brave_bea_lines/lines')\n")
        self.assert_ok("remove", "pet", "brave_bea")
        self.assertEqual(character.config(root)["lua"], ["lines"])

    def test_remove_drops_settings_left_empty(self) -> None:
        root = self.new()
        before = character.read_settings(root)
        self.assert_ok("add", "pet", "brave_bea")
        self.assertIn("addons", character.read_settings(root))
        self.assert_ok("remove", "pet", "brave_bea")
        self.assertEqual(character.read_settings(root), before)

    def test_remove_needs_the_add_on(self) -> None:
        self.new()
        self.assert_refused("has no pet tallbird", "remove", "pet", "brave_bea", "tallbird")
        self.assert_refused("name the perk to remove: none installed", "remove", "perk", "brave_bea")

    def test_remove_picks_the_only_perk_or_asks(self) -> None:
        root = self.new()
        self.assert_ok("add", "perk", "brave_bea", "damage")
        self.assert_ok("add", "perk", "brave_bea", "armor", "--set", "share=0.3")
        self.assert_refused("name the perk to remove", "remove", "perk", "brave_bea")
        self.assert_ok("remove", "perk", "brave_bea", "damage")
        self.assertEqual(addons.installed(root), [("perk", "armor")])
        armor = addons.record(character.read_settings(root), "perk", "armor")
        self.assertEqual(armor["settings"], {"share": "0.3"})
        self.assertEqual(addons.problems(root), [])
        self.assert_ok("remove", "perk", "brave_bea")
        self.assertEqual(addons.installed(root), [])

    def test_add_needs_a_known_preset_and_character(self) -> None:
        self.new()
        self.assert_refused("choose a perk preset", "add", "perk", "brave_bea")
        self.assert_refused("no perk preset 'nope'", "add", "perk", "brave_bea", "nope")
        self.assert_refused("no character 'nobody'", "add", "pet", "nobody")

    def test_settings_are_checked_and_remembered(self) -> None:
        root = self.new()
        for says, value in (
            ("from 0 to 0.9", "share=0.91"),
            ("from 0 to 0.9", "share=-0.1"),
            ("must be a number", "share=.5"),
            ("must be a number", "share=1e3"),
            ("unknown settings", "colour=red"),
            ("--set wants name=value", "share"),
        ):
            self.assert_refused(says, "add", "perk", "brave_bea", "armor", "--set", value)
        self.assert_refused("takes none", "add", "pet", "brave_bea", "--set", "size=2")
        self.assertEqual(addons.installed(root), [])
        self.assert_ok("add", "perk", "brave_bea", "armor", "--set", "share=0.9")
        self.assert_ok("add", "perk", "brave_bea", "armor", "--set", "share=0.3")
        self.assertIn("SetModifier(inst, 0.3,", read(root / "modmain.lua"))
        self.assert_ok("add", "perk", "brave_bea", "armor")
        self.assertIn("SetModifier(inst, 0.3,", read(root / "modmain.lua"))
        self.assert_ok("add", "perk", "brave_bea", "sanity_regen", "--set", "points=-2")

    def test_refreshing_keeps_the_order_of_records(self) -> None:
        root = self.new("brave_bea", "Brave Bea", "--with", "pet", "--with", "perk:damage")
        before = (root / "character.json").read_bytes()
        self.assert_ok("add", "pet", "brave_bea")
        self.assertEqual((root / "character.json").read_bytes(), before)

    def test_stale_blocks_and_missing_files_are_found_with_their_fix(self) -> None:
        root = self.new("brave_bea", "Brave Bea", "--with", "pet", "--with", "perk:damage")
        self.assertEqual(addons.problems(root), [])
        main = root / "modmain.lua"
        write(main, read(main).replace("SetModifier(inst, 1.25,", "SetModifier(inst, 9,"))
        (root / "scripts/prefabs/brave_bea_tallbird.lua").unlink()
        found = "\n".join(addons.problems(root))
        self.assertIn("run `dst add perk brave_bea damage`", found)
        self.assertIn("scripts/prefabs/brave_bea_tallbird.lua is missing", found)
        self.assert_ok("add", "perk", "brave_bea", "damage")
        self.assert_ok("add", "pet", "brave_bea")
        self.assertEqual(addons.problems(root), [])

    def test_an_unknown_block_is_reported(self) -> None:
        root = self.new()
        main = root / "modmain.lua"
        write(main, read(main) + "-- [dst add-on: pet nope]\n-- [end add-on: pet nope]\n")
        self.assertEqual(addons.problems(root), ["unknown add-on pet nope in modmain.lua"])

    def test_isla_is_in_step_with_the_preset(self) -> None:
        # Isla's pet is the tallbird preset exactly: change the preset, then run `dst add pet awesome_isla`.
        self.assertEqual(addons.problems(ISLA), [])
        fills = addons.values(ISLA, {})
        for path, made in addons.planned_files(ISLA, "pet", "tallbird", fills).items():
            self.assertEqual(addons.unix(read(path)), addons.unix(made), path)


class Set(Scratch):
    def test_setting_the_same_values_changes_nothing(self) -> None:
        root = self.isla()  # hand-written, with Windows line endings
        before = snapshot(root)
        values = {name: addons.unescape_lua(edit.current(root, name)) for name in edit.SETTINGS}
        self.assertEqual(edit.apply_set(root, values).changed, [])
        self.assertEqual(snapshot(root), before)

    def test_shows_every_setting_unescaped(self) -> None:
        root = self.new()
        self.assert_ok("set", "brave_bea", "--quote", 'Say "hi"')
        self.assert_ok("set", "brave_bea")
        self.assertIn('quote: Say "hi"', self.out)
        main = root / "modmain.lua"
        write(main, read(main).replace("STRINGS.CHARACTER_TITLES", "-- STRINGS.CHARACTER_TITLES"))
        self.assert_ok("set", "brave_bea")
        self.assertIn("title: (can't find its line", self.out)
        self.assertIn("version: 1.0.0", self.out)

    def test_changes_only_the_value(self) -> None:
        root = self.new()
        before = read(root / "modmain.lua")
        self.assert_ok("set", "brave_bea", "--health", "175", "--gender", "MALE")
        after = read(root / "modmain.lua")
        self.assertIn("TUNING.BRAVE_BEA_HEALTH = 175", after)
        self.assertIn('AddModCharacter("brave_bea", "MALE"', after)
        self.assertEqual(len(after.splitlines()), len(before.splitlines()))

    def test_perk_lines(self) -> None:
        root = self.new()
        self.assert_ok("set", "brave_bea", "--perk", "Brave", "--perk", 'Says "hi"')
        self.assertIn(
            'CHARACTER_DESCRIPTIONS.brave_bea = "*Brave\\n*Says \\"hi\\""', read(root / "modmain.lua")
        )
        self.assert_refused("not --perks as well", "set", "brave_bea", "--perk", "A", "--perks", "B")

    def test_full_name_updates_every_place_and_the_nameplates(self) -> None:
        root = self.new()
        with patch.object(dst, "build_one", return_value=0) as rebuild:
            self.assert_ok("set", "brave_bea", "--full-name", "Bold Bea")
        rebuild.assert_called_once()
        self.assertEqual(character.config(root)["ui"]["name_lines"], ["BOLD", "BEA"])
        self.assertIn('name = "Bold Bea"', read(root / "modinfo.lua"))
        main = read(root / "modmain.lua")
        self.assertIn('STRINGS.CHARACTER_NAMES.brave_bea = "Bold Bea"', main)
        self.assertIn('STRINGS.SKIN_NAMES.brave_bea_none = "Bold Bea"', main)

    def test_full_name_without_nameplate_settings_doesnt_rebuild(self) -> None:
        root = self.new()
        character.write_settings(root, {"id": "brave_bea"})
        with patch.object(dst, "build_one", return_value=0) as rebuild:
            self.assert_ok("set", "brave_bea", "--full-name", "Bold Bea")
        rebuild.assert_not_called()

    def test_bad_values_are_refused_and_nothing_changes(self) -> None:
        root = self.new()
        before = snapshot(root)
        for says, option, value in (
            ("isn't a number", "--health", "lots"),
            ("must be more than 0", "--health", "-5"),
            ("must be more than 0", "--speed", "0"),
            ("a name is up to 30", "--name", ""),
            ("a name is up to 30", "--full-name", "B" * 31),
            ("a name is up to 30", "--full-name", "Bea\nZed"),
            ("one line of ordinary text", "--title", ""),
            ("one line of ordinary text", "--quote", "a\nb"),
            ("use letters, digits and _", "--voice", "wil son"),
            ("a version looks like 1.0.1", "--version", "1.0"),
            ("gender must be one of", "--gender", "bogus"),
        ):
            self.assert_refused(says, "set", "brave_bea", option, value)
        self.assert_refused(
            "use --version or --bump", "set", "brave_bea", "--version", "2.0.0", "--bump", "patch"
        )
        self.assertEqual(snapshot(root), before)

    def test_a_hand_edited_line_is_named(self) -> None:
        root = self.new()
        prefab = root / "scripts/prefabs/brave_bea.lua"
        write(prefab, read(prefab).replace("local WALK_SPEED = 1", "local SPEED = 1"))
        before = snapshot(root)
        says = "can't find the line `local WALK_SPEED = N`"
        self.assert_refused(says, "set", "brave_bea", "--health", "175", "--speed", "2")
        self.assertEqual(snapshot(root), before)

    def test_bump(self) -> None:
        root = self.new()
        self.assert_ok("set", "brave_bea", "--bump", "minor")
        self.assertEqual(edit.current(root, "version"), "1.1.0")
        self.assertEqual(edit.bumped("1.2.3", "major"), "2.0.0")
        self.assertEqual(edit.bumped("1.2.3", "patch"), "1.2.4")


class Items(Scratch):
    def test_add_list_and_remove(self) -> None:
        root = self.new()
        before = read(root / "modmain.lua")
        items = edit.starting_items(root)
        self.assert_ok("items", "brave_bea", "--add", "flint", "--add", "spear")
        self.assertEqual(edit.starting_items(root), [*items, "flint", "spear"])
        self.assert_ok("items", "brave_bea")
        self.assertIn("flint, spear", self.out)
        self.assert_ok("items", "brave_bea", "--remove", "flint", "--remove", "spear")
        self.assertEqual(read(root / "modmain.lua"), before)

    def test_refusals_change_nothing(self) -> None:
        root = self.new()
        before = snapshot(root)
        self.assert_refused("doesn't start with flint", "items", "brave_bea", "--remove", "flint")
        self.assert_refused("the game's name for it", "items", "brave_bea", "--add", "Flint!")
        self.assert_refused(
            "doesn't start with flint", "items", "brave_bea", "--add", "rope", "--remove", "flint"
        )
        self.assertEqual(snapshot(root), before)

    def test_removes_the_last_of_two(self) -> None:
        root = self.new()
        self.assert_ok("items", "brave_bea", "--add", "flint", "--add", "rope", "--add", "flint")
        self.assert_ok("items", "brave_bea", "--remove", "flint")
        self.assertEqual(edit.starting_items(root)[-2:], ["flint", "rope"])

    def test_a_missing_last_comma_is_added(self) -> None:
        root = self.new()
        main = root / "modmain.lua"
        write(main, read(main).replace('"torch",', '"torch"'))
        self.assert_ok("items", "brave_bea", "--add", "flint")
        self.assertIn('"torch",\n    "flint",\n}', addons.unix(read(main)))

    def test_commented_items_dont_count(self) -> None:
        root = self.new()
        main = root / "modmain.lua"
        write(main, read(main).replace('"torch",', '"torch",\n    -- "flint",'))
        self.assertEqual(edit.starting_items(root), ["torch"])

    def test_a_one_line_list_is_refused_not_misplaced(self) -> None:
        root = self.new()
        main = root / "modmain.lua"
        text = read(main)
        start = text.index("TUNING.GAMEMODE_STARTING_ITEMS.DEFAULT.BRAVE_BEA")
        end = text.index("\n}", start) + 2
        one_line = "TUNING.GAMEMODE_STARTING_ITEMS.DEFAULT.BRAVE_BEA = {}"
        write(main, text[:start] + one_line + text[end:])
        before = snapshot(root)
        self.assert_refused("can't find the starting items list", "items", "brave_bea", "--add", "flint")
        self.assertEqual(snapshot(root), before)


class Art(Scratch):
    def figure(self, root: Path) -> str:
        return str(root / "tools/concept/brave_bea_figure.png")

    def test_points_settings_at_copied_pictures(self) -> None:
        root = self.new()
        with patch.object(dst, "build_one", return_value=0):
            self.assert_ok(
                "art", "brave_bea", "--painting", self.figure(root), "--cutout", "--head-box", "1,2,3,4"
            )
        settings = character.config(root)
        self.assertEqual(settings["cutout"]["source"], "tools/concept/brave_bea_painting.png")
        self.assertEqual(settings["ui"]["figure"], "tools/concept/brave_bea_cutout.png")
        self.assertEqual(settings["ui"]["head_box"], [1, 2, 3, 4])
        copied = root / "tools/concept/brave_bea_painting.png"
        self.assertEqual(copied.read_bytes(), Path(self.figure(root)).read_bytes())

    def test_a_painting_without_cutout_and_a_ghost(self) -> None:
        root = self.new()
        with patch.object(dst, "build_one", return_value=0):
            self.assert_ok("art", "brave_bea", "--painting", self.figure(root), "--ghost", self.figure(root))
        settings = character.config(root)
        self.assertNotIn("cutout", settings)
        self.assertEqual(settings["ui"]["figure"], "tools/concept/brave_bea_painting.png")
        self.assertEqual(settings["ui"]["ghost"], "tools/concept/brave_bea_ghost.png")

    def test_copying_a_picture_onto_itself_is_fine(self) -> None:
        root = self.new()
        with patch.object(dst, "build_one", return_value=0):
            self.assert_ok("art", "brave_bea", "--painting", self.figure(root))
            self.assert_ok(
                "art", "brave_bea", "--painting", str(root / "tools/concept/brave_bea_painting.png")
            )

    def test_refusals_change_nothing(self) -> None:
        root = self.new()
        before = snapshot(root)
        for says, argv in (
            ("--head-box: use auto", ("--head-box", "top")),
            ("--head-box: use auto", ("--head-box", "1,2,3")),
            (
                "LEFT must be less than RIGHT",
                ("--painting", self.figure(root), "--head-box", "300,20,100,230"),
            ),
            ("give --painting, --ghost or --head-box", ()),
            ("--cutout goes with --painting", ("--cutout",)),
            ("no picture at", ("--painting", "nope.png")),
        ):
            self.assert_refused(says, "art", "brave_bea", *argv)
        self.assertEqual(snapshot(root), before)

    def test_a_setup_that_wont_build_is_put_back(self) -> None:
        root = self.new()
        character.write_settings(root, {"id": "brave_bea"})
        before = snapshot(root)
        self.assert_refused("ui requires figure and ghost", "art", "brave_bea", "--ghost", self.figure(root))
        self.assertEqual(snapshot(root), before)


class Rename(Scratch):
    def test_renaming_matches_making_it_with_the_new_name(self) -> None:
        self.new("aaa_bea", "Brave Bea", "--with", "pet", "--with", "perk:damage")
        self.assert_ok("rename", "aaa_bea", "zed_bea", "--no-build")
        self.assertFalse((self.repo / "aaa_bea").exists())
        renamed = text_files(self.repo / "zed_bea")
        shutil.rmtree(self.repo / "zed_bea")
        made = text_files(self.new("zed_bea", "Brave Bea", "--with", "pet", "--with", "perk:damage"))
        self.assertEqual(sorted(renamed), sorted(made))
        for name in made:
            self.assertEqual(renamed[name], made[name], name)

    def test_only_whole_ids_change(self) -> None:
        root = self.new("bea", "Bea")
        speech = root / "scripts/speech_bea.lua"
        write(speech, read(speech) + "-- beard, bea_none, BEA_HEALTH, abea\n")
        self.assert_ok("rename", "bea", "zed", "--no-build")
        self.assertIn("-- beard, zed_none, ZED_HEALTH, abea", read(self.repo / "zed/scripts/speech_zed.lua"))
        self.assertEqual(character.config(self.repo / "zed")["ui"]["name_lines"], ["BEA"])

    def test_refuses_bad_names_and_changes_nothing(self) -> None:
        self.new("bea", "Bea")
        self.new("zed", "Zed")
        self.new("skin", "Skin")
        self.new("tuning", "Tuning")
        before = {path.name: snapshot(path) for path in self.repo.iterdir() if path.is_dir()}
        for says, old, new in (
            ("already exists", "bea", "zed"),
            ("taken by the game", "bea", "wilson"),
            ("lowercase letters", "bea", "Zed2"),
            ("no character 'nobody'", "nobody", "amy"),
            ("no character 'bea/'", "bea/", "amy"),
            ("no character '../bea'", "../bea", "amy"),
            ("is also part of", "skin", "amy"),
            ("is also part of 'TUNING'", "tuning", "amy"),
        ):
            self.assert_refused(says, "rename", old, new, "--no-build")
        self.assertEqual({path.name: snapshot(path) for path in self.repo.iterdir() if path.is_dir()}, before)

    def test_a_failure_part_way_changes_nothing(self) -> None:
        root = self.new("bea", "Bea")
        before = snapshot(root)
        with patch.object(rename, "copy_file", side_effect=OSError("disk full")):
            self.assert_refused("disk full", "rename", "bea", "zed", "--no-build")
        self.assertEqual(snapshot(root), before)
        self.assertEqual(sorted(path.name for path in self.repo.iterdir()), ["bea", "install.sh"])

    def test_hand_edited_add_on_files_stay_yours(self) -> None:
        root = self.new("bea", "Bea", "--with", "pet")
        mine = root / "scripts/bea_tallbird_def.lua"
        write(mine, read(mine) + "-- mine\n")
        self.assert_ok("rename", "bea", "zed", "--no-build")
        self.assert_ok("add", "pet", "zed")
        self.assertIn("kept your", self.out)
        self.assertTrue(read(self.repo / "zed/scripts/zed_tallbird_def.lua").rstrip().endswith("-- mine"))


class Commands(Scratch):
    def test_install_passes_options_to_install_sh(self) -> None:
        with patch("subprocess.run", return_value=MagicMock(returncode=0)) as run:
            self.assert_ok("install", "--dry-run")
            self.assert_ok("install", "brave_bea", "--dry-run", "--yes")
        first, second = (call.args[0][1:] for call in run.call_args_list)
        self.assertEqual(first, [str(self.repo / "install.sh"), "--dry-run"])
        self.assertEqual(
            second, [str(self.repo / "install.sh"), "--character", "brave_bea", "--dry-run", "--yes"]
        )

    def test_install_options_keep_their_values(self) -> None:
        for argv, chosen, options in (
            (
                ["install", "--game-dir", "C:/Games/DST", "--dry-run"],
                None,
                ["--game-dir", "C:/Games/DST", "--dry-run"],
            ),
            (["install", "bea", "--log-file", "x.log"], "bea", ["--log-file", "x.log"]),
            (["install"], None, []),
        ):
            args = dst.parse(argv)
            self.assertEqual((args.character, args.options), (chosen, options), argv)
        with self.assertRaises(SystemExit), redirect_stdout(io.StringIO()):
            dst.parse(["install", "--dry-run", "--help"])

    def test_install_passes_on_failure_and_needs_bash(self) -> None:
        with patch("subprocess.run", return_value=MagicMock(returncode=3)):
            self.assertEqual(self.run_dst("install"), 3)
        with patch("shutil.which", return_value=None):
            self.assert_refused("Git Bash", "install")

    def test_other_commands_reject_unknown_options(self) -> None:
        with self.assertRaises(SystemExit) as stopped, redirect_stderr(io.StringIO()):
            dst.main(["list", "--dry-run"])
        self.assertEqual(stopped.exception.code, UNUSABLE)

    def test_build_and_verify_need_one_target(self) -> None:
        for command in ("build", "verify"):
            self.assert_refused("no characters in", command, "--all")
            self.new("bea", "Bea")
            self.assert_refused("name one character, or use --all", command)
            self.assert_refused("name one character, or use --all", command, "bea", "--all")
            shutil.rmtree(self.repo / "bea")

    def test_build_reports_each_failure_and_goes_on(self) -> None:
        self.new("bea", "Bea")
        self.new("zed", "Zed")
        with patch.object(dst, "build", side_effect=ValueError("broken")) as build:
            self.assertEqual(self.run_dst("build", "--all"), 1)
        self.assertEqual(build.call_count, 2)
        self.assertIn("bea: ValueError: broken", self.err)
        self.assertIn("zed: ValueError: broken", self.err)

    def test_verify_finds_what_is_out_of_date(self) -> None:
        root = self.new("bea", "Bea")
        self.assertEqual(self.run_dst("verify", "bea"), 1)
        self.assertIn("not built yet", self.err)
        self.assertEqual(installer_problems(root), [])
        (root / "install.sh").write_text("old\n", encoding="utf-8")
        self.assertIn("install.sh differs", installer_problems(root)[0])

    def test_verify_finds_unlisted_libraries(self) -> None:
        root = self.new("bea", "Bea", "--with", "pet")
        found = addons.library_problems(root, ["petkit"])
        self.assertEqual(len(found), 1)
        self.assertIn("shared library lines", found[0])
        self.assertEqual(addons.library_problems(root, ["lines", "petkit"]), [])
        own = root / "scripts/bea_helpers/util.lua"
        own.parent.mkdir()
        own.write_text("return {}\n", encoding="utf-8")
        prefab = root / "scripts/prefabs/bea.lua"
        write(prefab, read(prefab) + '\nlocal Util = require "bea_helpers/util"\n')
        self.assertEqual(addons.library_problems(root, ["lines", "petkit"]), [])

    def test_a_library_another_needs_counts(self) -> None:
        root = self.new("bea", "Bea")  # its own code requires only petkit; petkit needs lines
        prefab = root / "scripts/prefabs/bea.lua"
        write(prefab, read(prefab) + '\nlocal Pet = require "bea_petkit/pet"\n')
        self.assertIn("shared library lines", "\n".join(addons.library_problems(root, ["petkit"])))
        self.assertEqual(addons.library_problems(root, ["lines", "petkit"]), [])

    def test_list(self) -> None:
        self.new("bea", "Bea", "--with", "perk:damage")
        self.assert_ok("list")
        self.assertIn("bea (perk damage)", self.out)
        self.assertIn("--set multiplier=1.25", self.out)
        self.assertIn("pet tallbird:", self.out)

    def test_doctor(self) -> None:
        self.new("bea", "Bea")
        with (
            patch.object(dst, "verify_all", return_value="fine"),
            patch.object(scaffold, "find_font", return_value=None),
            patch.object(dst, "has_uv", return_value=True),
        ):
            self.assert_ok("doctor")
        self.assertIn("[ok] no bold font found", self.out)
        self.assertIn("[ok] bea: fine", self.out)
        with patch.object(dst, "verify_all", side_effect=ValueError("stale art")):
            self.assertEqual(self.run_dst("doctor"), 1)
        self.assertIn("[PROBLEM] bea: stale art", self.out)

    def test_check_runs_every_gate(self) -> None:
        results = [MagicMock(returncode=code) for code in (0, 1, 0, 0)]
        with patch.object(dst, "run", side_effect=results) as run:
            self.assertEqual(self.run_dst("check"), 1)
        self.assertEqual(run.call_count, len(dst.QUALITY_GATES))
        self.assertIn("[PROBLEM] linting", self.out)


class Stamp(Scratch):
    def test_finds_art_changed_since_the_last_build(self) -> None:
        root = self.new()
        settings = character.config(root)
        stamp.write_stamp(root, settings)
        self.assertEqual(stamp.problems(root, settings), [])
        figure = root / "tools/concept/brave_bea_figure.png"
        figure.write_bytes(figure.read_bytes() + b"\0")
        self.assertIn("dst build brave_bea", stamp.problems(root, settings)[0])
        stamp.write_stamp(root, settings)
        moved_head = {**settings, "ui": {**settings["ui"], "head_box": [1, 2, 3, 4]}}
        self.assertNotEqual(stamp.problems(root, moved_head), [])

    def test_shared_templates_and_banks_count(self) -> None:
        found = {path.as_posix() for path in stamp.inputs(ISLA, character.config(ISLA))}
        self.assertTrue(any("/templates/esctemplate_parts/" in path for path in found))
        self.assertTrue(any("/templates/ghost_parts/" in path for path in found))
        self.assertTrue(any(path.endswith("/templates/player_anim.bin") for path in found))

    def test_line_endings_dont_count(self) -> None:
        root = self.new()
        settings = character.config(root)
        stamp.write_stamp(root, settings)
        path = root / "character.json"
        path.write_bytes(path.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
        self.assertEqual(stamp.problems(root, settings), [])


class Settings(unittest.TestCase):
    def test_isla_settings_round_trip_exactly(self) -> None:
        text = (ISLA / "character.json").read_text(encoding="utf-8")
        self.assertEqual(character.format_settings(json.loads(text)), text.replace("\r\n", "\n"))

    def test_strings_are_kept_as_they_are(self) -> None:
        data = {"id": "x", "note": "a [1,  2] b", "flat": [1, "two"], "nested": [[1], {"k": []}], "empty": {}}
        self.assertEqual(json.loads(character.format_settings(data)), data)
        self.assertIn('"flat": [1, "two"]', character.format_settings(data))


if __name__ == "__main__":
    unittest.main()
