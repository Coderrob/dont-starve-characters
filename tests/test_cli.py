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
import nextsteps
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
        """Make a scratch repository holding a copy of install.sh and point dst at it."""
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
        """Check that dst runs ARGV and exits 0."""
        self.assertEqual(self.run_dst(*argv), 0, self.err)

    def assert_refused(self, says: str, *argv: str) -> None:
        """Assert dst refuses ARGV (exit 2) with a message containing SAYS."""
        self.assertEqual(self.run_dst(*argv), UNUSABLE, (argv, self.out, self.err))
        self.assertIn(says, self.err, argv)

    def new(self, name: str = "brave_bea", full_name: str = "Brave Bea", *more: str) -> Path:
        """Make a new character with `dst new` (no build) and return its folder."""
        self.assert_ok("new", name, "--full-name", full_name, "--no-build", "--author", "t", *more)
        return self.repo / name

    def isla(self) -> Path:
        """Copy Isla into the scratch repository (without her art) and return her folder."""
        root = self.repo / "awesome_isla"
        shutil.copytree(
            ISLA, root, ignore=shutil.ignore_patterns("exported", "anim", "images", "bigportraits")
        )
        return root


class New(Scratch):
    """Tests for `dst new`."""

    def test_fills_every_placeholder(self) -> None:
        """Check that no `{{placeholder}}` is left in the files a new character gets."""
        root = self.new()
        for path, data in snapshot(root).items():
            if path.endswith((".lua", ".json", ".md")):
                self.assertNotIn("{{", data.decode("utf-8"), path)
        self.assertIn('STRINGS.NAMES.BRAVE_BEA = "Bea"', read(root / "modmain.lua"))
        self.assertTrue((root / "exported/brave_bea/brave_bea.scml").is_file())
        self.assertTrue((root / "exported/ghost_brave_bea_build/ghost_brave_bea_build.scml").is_file())
        self.assertEqual((root / "install.sh").read_bytes(), (REPO / "install.sh").read_bytes())
        self.assertEqual(character.config(root)["ui"]["head_box"], "auto")
        self.assertIn("build its art: python -m uv run tools/dst.py build brave_bea", self.out)
        self.assertIn("Next steps for brave_bea", self.out)

    def test_a_recorded_font_may_be_missing_elsewhere(self) -> None:
        """Check that a recorded font is kept, and flagged as optional, when the font is missing elsewhere."""
        made = scaffold.ui_settings("bea", "Bea", "impact.ttf")
        self.assertEqual((made["font"], made["reuse_nameplates_if_font_missing"]), ("impact.ttf", True))
        self.assertNotIn("reuse_nameplates_if_font_missing", scaffold.ui_settings("bea", "Bea", None))

    def test_name_lines(self) -> None:
        """Check that a full name is split into nameplate lines."""
        self.assertEqual(edit.name_lines("Bea"), ["BEA"])
        self.assertEqual(edit.name_lines("Brave Little Bea"), ["BRAVE LITTLE", "BEA"])

    def test_uses_a_folder_holding_only_its_concept(self) -> None:
        """Check that `dst new` keeps a concept painting dropped in first, but refuses any other folder."""
        concept = self.repo / "dr_wholly" / "dr_wholly-concept.png"
        concept.parent.mkdir()
        concept.write_bytes(b"painting")
        root = self.new("dr_wholly", "Dr Wholly")
        self.assertEqual(concept.read_bytes(), b"painting")
        self.assertTrue((root / "character.json").is_file())
        (self.repo / "taken").mkdir()
        (self.repo / "taken" / "notes.txt").write_text("mine", encoding="utf-8")
        self.assert_refused("taken/ already exists", "new", "taken", "--full-name", "Taken")
        self.assertEqual(sorted(p.name for p in (self.repo / "taken").iterdir()), ["notes.txt"])

    def test_override_writes_into_a_folder_and_keeps_other_files(self) -> None:
        """Check that `--override` replaces files of the same name, keeps the rest, and says which."""
        folder = self.repo / "taken"
        (folder / "art").mkdir(parents=True)
        (folder / "art" / "draft.png").write_bytes(b"draft")
        (folder / "modmain.lua").write_text("-- old", encoding="utf-8")
        self.assert_ok("new", "taken", "--full-name", "Taken", "--override", "--no-build", "--author", "t")
        self.assertEqual((folder / "art" / "draft.png").read_bytes(), b"draft")
        self.assertIn("AddModCharacter", read(folder / "modmain.lua"))
        self.assertIn("--override replaced 1 of your files (modmain.lua) and kept 1", self.out)

    def test_dry_run_names_the_folder_not_a_scratch_copy(self) -> None:
        """Check that a refused dry run names the character's folder, not the temporary copy."""
        self.new()
        self.assert_refused(
            "brave_bea/ already exists", "new", "brave_bea", "--full-name", "Bea", "--dry-run"
        )
        self.assertNotIn("dst-dry-run", self.err)

    def test_refuses_bad_or_taken_names(self) -> None:
        """Check that `dst new` refuses bad, reserved or taken names and makes nothing."""
        self.new()
        for says, argv in (
            ("already exists", ("brave_bea", "--full-name", "Bea")),
            ("lowercase letters", ("Brave", "--full-name", "Bea")),
            ("a name is up to 30", ("dot_bea", "--full-name", "Bea.")),
            ("a name is up to 30", ("long_bea", "--full-name", "B" * 31)),
            ("a name is up to 30", ("empty_bea", "--full-name", "")),
            ("taken by the game or by Lua", ("end", "--full-name", "End")),
            ("taken by the game or by Lua", ("wilson", "--full-name", "Wilson")),
            ("taken by the game or by Lua", ("con", "--full-name", "Con")),
            ("author:", ("long_bea", "--full-name", "Bea", "--author", "x" * 61)),
            ("author:", ("tab_bea", "--full-name", "Bea", "--author", "a\tb")),
            ("no add-on kind 'nothing'", ("pet_bea", "--full-name", "Bea", "--with", "nothing")),
            ("no perk preset 'nope'", ("perk_bea", "--full-name", "Bea", "--with", "perk:nope")),
            ("choose a perk preset", ("perk_bea", "--full-name", "Bea", "--with", "perk")),
        ):
            self.assert_refused(says, "new", *argv, "--no-build")
        self.assertEqual(sorted(path.name for path in self.repo.iterdir()), ["brave_bea", "install.sh"])

    def test_accepts_the_longest_name(self) -> None:
        """Check that a name of exactly 30 characters is accepted."""
        self.new("long_bea", "B" * 30)

    def test_escapes_the_author_in_lua(self) -> None:
        """Check that quotes and backslashes in the author are escaped in modinfo.lua."""
        root = self.new("oneil", "Bea O'Neil", "--author", 'Rob "the" O\\Brien')
        self.assertIn('author = "Rob \\"the\\" O\\\\Brien"', read(root / "modinfo.lua"))

    def test_uses_no_author_without_git(self) -> None:
        """Check that the author is left empty when git isn't installed."""
        with patch("shutil.which", return_value=None):
            self.assert_ok("new", "bea", "--full-name", "Bea", "--no-build")
        self.assertIn('author = ""', read(self.repo / "bea" / "modinfo.lua"))

    def test_a_failure_leaves_nothing_behind(self) -> None:
        """Check that a failed `dst new` removes the half-made folder, so trying again works."""
        with patch.object(scaffold, "copy_art", side_effect=OSError("disk full")):
            self.assert_refused("disk full", "new", "brave_bea", "--full-name", "Brave Bea", "--author", "t")
        self.assertEqual([path.name for path in self.repo.iterdir()], ["install.sh"])
        self.new()  # and trying again works

    def test_with_addons(self) -> None:
        """Check that `--with` installs add-ons while making the character."""
        root = self.new("brave_bea", "Brave Bea", "--with", "pet", "--with", "perk:damage")
        self.assertEqual(sorted(addons.installed(root)), [("perk", "damage"), ("pet", "tallbird")])

    def test_builds_unless_told_not_to(self) -> None:
        """Check that `dst new` builds the art unless told not to, and reports a failed build."""
        with patch.object(dst, "build", return_value="built") as build:
            self.assert_ok("new", "bea", "--full-name", "Bea", "--author", "t")
        build.assert_called_once()
        self.assertIn("try it in the game: python -m uv run tools/dst.py install bea", self.out)
        self.assertNotIn("build its art", self.out)
        with patch.object(dst, "build", side_effect=ValueError("bad art")):
            self.assertEqual(self.run_dst("new", "zed", "--full-name", "Zed", "--author", "t"), 1)
        self.assertIn("bad art", self.err)


class AddOns(Scratch):
    """Tests for `dst add` and `dst remove`."""

    def test_add_is_repeatable_and_remove_undoes_it(self) -> None:
        """Check that adding twice changes nothing more and removing restores the original files."""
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
        """Check that adding an add-on keeps a file's Windows line endings."""
        root = self.new()
        main = root / "modmain.lua"
        main.write_bytes(main.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
        self.assert_ok("add", "pet", "brave_bea")
        text = main.read_bytes()
        self.assertIn(b"dst add-on", text)
        self.assertEqual(text.count(b"\n"), text.count(b"\r\n"))

    def test_a_windows_checkout_of_its_files_is_still_its_own(self) -> None:
        """Check that add-on files with Windows line endings still count as untouched."""
        root = self.new()
        self.assert_ok("add", "pet", "brave_bea")
        for name in addons.record(character.read_settings(root), "pet", "tallbird")["files"]:
            path = root / name
            path.write_bytes(path.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
        self.assert_ok("set", "brave_bea", "--name", "Bee")
        self.assertNotIn("kept your", self.out)
        self.assertIn("Bee's pet Tallbird", read(root / "scripts/brave_bea_tallbird_def.lua"))

    def test_never_overwrites_or_deletes_edited_files_unless_forced(self) -> None:
        """Check that edited add-on files are kept on add and remove unless `--force` is given."""
        for name in ("scripts/prefabs/brave_bea_tallbird.lua", "scripts/brave_bea_tallbird_def.lua"):
            with self.subTest(name=name):
                self.check_edited_file_is_kept(name)

    def check_edited_file_is_kept(self, name: str) -> None:
        """Check that one edited add-on file is kept, then overwritten or deleted only with `--force`."""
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
        """Check that add-on files dst wrote are refreshed when the character's name changes."""
        root = self.new()
        self.assert_ok("add", "pet", "brave_bea")
        self.assert_ok("set", "brave_bea", "--name", "Bee")
        self.assertIn("Bee's pet Tallbird", read(root / "scripts/brave_bea_tallbird_def.lua"))
        self.assertEqual(addons.problems(root), [])

    def test_nothing_changes_when_it_fails(self) -> None:
        """Check that a failed add changes no files."""
        root = self.new()
        character.write_settings(root, {**character.read_settings(root), "lua": ["nope"]})
        before = snapshot(root)
        self.assert_refused("unknown shared Lua libraries ['nope']", "add", "pet", "brave_bea")
        self.assertEqual(snapshot(root), before)

    def test_a_damaged_record_is_reported(self) -> None:
        """Check that a damaged add-on record in character.json is reported by add and verify."""
        root = self.new("brave_bea", "Brave Bea", "--with", "pet")
        damaged_records: tuple[object, ...] = ([], {"pet tallbird": 1}, {"pet tallbird": {"files": []}})
        for damaged in damaged_records:
            character.write_settings(root, {**character.read_settings(root), "addons": damaged})
            self.assert_refused('"addons" is damaged', "add", "pet", "brave_bea")
            self.assertEqual(self.run_dst("verify", "brave_bea"), 1)
            self.assertIn('"addons" is damaged', self.err)

    def test_reads_character_json_with_a_bom(self) -> None:
        """Check that character.json with a byte order mark (BOM) is still read."""
        root = self.new()
        settings = root / "character.json"
        settings.write_bytes(b"\xef\xbb\xbf" + settings.read_bytes())
        self.assert_ok("add", "pet", "brave_bea")
        data = character.read_settings(root)
        self.assertEqual(list(data)[:2], ["id", "lua"])
        self.assertEqual(data["ui"]["head_box"], "auto")

    def test_a_damaged_block_is_reported_not_doubled(self) -> None:
        """Check that a damaged add-on block in modmain.lua is reported and never doubled."""
        root = self.new()
        self.assert_ok("add", "pet", "brave_bea")
        main = root / "modmain.lua"
        write(main, read(main).replace("-- [end add-on: pet tallbird]", "-- the end"))
        self.assert_refused("block is damaged", "add", "pet", "brave_bea")
        self.assert_refused("block is damaged", "remove", "pet", "brave_bea")
        self.assertEqual(read(main).count("[dst add-on: pet tallbird]"), 1)

    def test_remove_keeps_libraries_the_character_still_uses(self) -> None:
        """Check that removing an add-on keeps the shared libraries the character still uses."""
        root = self.isla()
        self.assert_ok("remove", "pet", "awesome_isla")
        self.assertEqual(character.config(root)["lua"], ["lines"])
        self.assertFalse((root / "scripts/awesome_isla_petkit").exists())
        self.assertEqual(lua_libs.problems(root, ["lines"]), [])

    def test_remove_finds_requires_however_they_are_written(self) -> None:
        """Check that removing an add-on notices `require` lines however they are written."""
        root = self.new()
        self.assert_ok("add", "pet", "brave_bea")
        prefab = root / "scripts/prefabs/brave_bea.lua"
        write(prefab, read(prefab) + "\nlocal Lines = require('brave_bea_lines/lines')\n")
        self.assert_ok("remove", "pet", "brave_bea")
        self.assertEqual(character.config(root)["lua"], ["lines"])

    def test_remove_drops_settings_left_empty(self) -> None:
        """Check that removing the last add-on drops the settings it left empty."""
        root = self.new()
        before = character.read_settings(root)
        self.assert_ok("add", "pet", "brave_bea")
        self.assertIn("addons", character.read_settings(root))
        self.assert_ok("remove", "pet", "brave_bea")
        self.assertEqual(character.read_settings(root), before)

    def test_remove_needs_the_add_on(self) -> None:
        """Check that removing an add-on that isn't installed is refused."""
        self.new()
        self.assert_refused("has no pet tallbird", "remove", "pet", "brave_bea", "tallbird")
        self.assert_refused("name the perk to remove: none installed", "remove", "perk", "brave_bea")

    def test_remove_picks_the_only_perk_or_asks(self) -> None:
        """Check that removing a perk picks the only one, or asks which when there are several."""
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
        """Check that adding needs a known preset and an existing character."""
        self.new()
        self.assert_refused("choose a perk preset", "add", "perk", "brave_bea")
        self.assert_refused("no perk preset 'nope'", "add", "perk", "brave_bea", "nope")
        self.assert_refused("no character 'nobody'", "add", "pet", "nobody")

    def test_settings_are_checked_and_remembered(self) -> None:
        """Check that `--set` values are checked, remembered and kept on later adds."""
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

    def test_whole_number_settings_refuse_decimals(self) -> None:
        """Check that whole-number settings refuse decimals and values out of range."""
        root = self.new()
        for value in ("2.5", "three", "-1", "21"):
            with self.subTest(value=value):
                says = "whole number" if value in ("2.5", "three") else "from 0 to 20"
                self.assert_refused(
                    says, "add", "item", "brave_bea", "rock_disguise", "--set", f"rocks={value}"
                )
        self.assert_ok("add", "item", "brave_bea", "rock_disguise", "--set", "rocks=5")
        self.assertEqual(
            addons.record(character.read_settings(root), "item", "rock_disguise")["settings"],
            {"rocks": "5", "start": "0"},
        )

    def test_refreshing_keeps_the_order_of_records(self) -> None:
        """Check that refreshing an add-on keeps the order of records in character.json."""
        root = self.new("brave_bea", "Brave Bea", "--with", "pet", "--with", "perk:damage")
        before = (root / "character.json").read_bytes()
        self.assert_ok("add", "pet", "brave_bea")
        self.assertEqual((root / "character.json").read_bytes(), before)

    def test_stale_blocks_and_missing_files_are_found_with_their_fix(self) -> None:
        """Check that stale blocks and missing add-on files are found, with the fix named."""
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
        """Check that an add-on block with an unknown name is reported."""
        root = self.new()
        main = root / "modmain.lua"
        write(main, read(main) + "-- [dst add-on: pet nope]\n-- [end add-on: pet nope]\n")
        self.assertEqual(addons.problems(root), ["unknown add-on pet nope in modmain.lua"])

    def test_isla_is_in_step_with_the_preset(self) -> None:
        """Check that Isla's pet matches the tallbird preset exactly."""
        # Isla's pet is the tallbird preset exactly: change the preset, then run `dst add pet awesome_isla`.
        self.assertEqual(addons.problems(ISLA), [])
        fills = addons.values(ISLA, {})
        for path, made in addons.planned_files(ISLA, "pet", "tallbird", fills).items():
            self.assertEqual(addons.unix(read(path)), addons.unix(made), path)


class Set(Scratch):
    """Tests for `dst set`."""

    def test_setting_the_same_values_changes_nothing(self) -> None:
        """Check that setting every setting to its current value changes no files."""
        root = self.isla()  # hand-written, with Windows line endings
        before = snapshot(root)
        values = {name: edit.value_of(root, name) for name in edit.SETTINGS}
        self.assertEqual(edit.apply_set(root, values).changed, [])
        self.assertEqual(snapshot(root), before)

    def test_shows_every_setting_unescaped(self) -> None:
        """Check that `dst set` with no options shows every setting as plain text."""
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
        """Check that setting a value changes only that value, not the line count."""
        root = self.new()
        before = read(root / "modmain.lua")
        self.assert_ok("set", "brave_bea", "--health", "175", "--gender", "MALE")
        after = read(root / "modmain.lua")
        self.assertIn("TUNING.BRAVE_BEA_HEALTH = 175", after)
        self.assertIn('AddModCharacter("brave_bea", "MALE"', after)
        self.assertEqual(len(after.splitlines()), len(before.splitlines()))

    def test_perk_lines(self) -> None:
        """Check that each `--perk` becomes one line in the character description."""
        root = self.new()
        self.assert_ok("set", "brave_bea", "--perk", "Brave", "--perk", 'Says "hi"')
        self.assertIn(
            'CHARACTER_DESCRIPTIONS.brave_bea = "*Brave\\n*Says \\"hi\\""', read(root / "modmain.lua")
        )
        self.assert_refused("not --perks as well", "set", "brave_bea", "--perk", "A", "--perks", "B")

    def test_full_name_updates_every_place_and_the_nameplates(self) -> None:
        """Check that a new full name is changed everywhere and rebuilds the nameplates."""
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
        """Check that a new full name doesn't rebuild when there are no nameplate settings."""
        root = self.new()
        character.write_settings(root, {"id": "brave_bea"})
        with patch.object(dst, "build_one", return_value=0) as rebuild:
            self.assert_ok("set", "brave_bea", "--full-name", "Bold Bea")
        rebuild.assert_not_called()

    def test_bad_values_are_refused_and_nothing_changes(self) -> None:
        """Check that bad values are refused with a clear message and nothing changes."""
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
            ("isn't one of the game's voices", "--voice", "wil son"),
            ("a version looks like 1.0.1", "--version", "1.0"),
            ("gender must be one of", "--gender", "bogus"),
        ):
            self.assert_refused(says, "set", "brave_bea", option, value)
        self.assert_refused(
            "use --version or --bump", "set", "brave_bea", "--version", "2.0.0", "--bump", "patch"
        )
        self.assertEqual(snapshot(root), before)

    def test_a_hand_edited_line_is_named(self) -> None:
        """Check that a hand-edited line dst can't find is named in the message."""
        root = self.new()
        prefab = root / "scripts/prefabs/brave_bea.lua"
        write(prefab, read(prefab).replace("local WALK_SPEED = 1", "local SPEED = 1"))
        before = snapshot(root)
        says = "can't find the line `local WALK_SPEED = N`"
        self.assert_refused(says, "set", "brave_bea", "--health", "175", "--speed", "2")
        self.assertEqual(snapshot(root), before)

    def test_bump(self) -> None:
        """Check that `--bump` raises the version by the part asked for."""
        root = self.new()
        self.assert_ok("set", "brave_bea", "--bump", "minor")
        self.assertEqual(edit.current(root, "version"), "1.1.0")
        self.assertEqual(edit.bumped("1.2.3", "major"), "2.0.0")
        self.assertEqual(edit.bumped("1.2.3", "patch"), "1.2.4")


class Items(Scratch):
    """Tests for `dst items`."""

    def test_add_list_and_remove(self) -> None:
        """Check that starting items can be added, listed and removed again."""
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
        """Check that refused item changes leave every file alone."""
        root = self.new()
        before = snapshot(root)
        self.assert_refused("doesn't start with flint", "items", "brave_bea", "--remove", "flint")
        self.assert_refused("the game's name for it", "items", "brave_bea", "--add", "Flint!")
        self.assert_refused(
            "doesn't start with flint", "items", "brave_bea", "--add", "rope", "--remove", "flint"
        )
        self.assertEqual(snapshot(root), before)

    def test_removes_the_last_of_two(self) -> None:
        """Check that removing an item that was added twice removes the last one."""
        root = self.new()
        self.assert_ok("items", "brave_bea", "--add", "flint", "--add", "rope", "--add", "flint")
        self.assert_ok("items", "brave_bea", "--remove", "flint")
        self.assertEqual(edit.starting_items(root)[-2:], ["flint", "rope"])

    def test_a_missing_last_comma_is_added(self) -> None:
        """Check that a missing comma after the last item is added."""
        root = self.new()
        main = root / "modmain.lua"
        write(main, read(main).replace('"torch",', '"torch"'))
        self.assert_ok("items", "brave_bea", "--add", "flint")
        self.assertIn('"torch",\n    "flint",\n}', addons.unix(read(main)))

    def test_commented_items_dont_count(self) -> None:
        """Check that commented-out items are not counted."""
        root = self.new()
        main = root / "modmain.lua"
        write(main, read(main).replace('"torch",', '"torch",\n    -- "flint",'))
        self.assertEqual(edit.starting_items(root), ["torch"])

    def test_a_one_line_list_is_refused_not_misplaced(self) -> None:
        """Check that a one-line items list is refused instead of being edited in the wrong place."""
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
    """Tests for `dst art`."""

    def figure(self, root: Path) -> str:
        """Return the path of the character's starter figure picture."""
        return str(root / "tools/concept/brave_bea_figure.png")

    def test_points_settings_at_copied_pictures(self) -> None:
        """Check that `dst art` copies the pictures and points the settings at the copies."""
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
        """Check that a painting can be used with no cutout, and a ghost picture set."""
        root = self.new()
        with patch.object(dst, "build_one", return_value=0):
            self.assert_ok("art", "brave_bea", "--painting", self.figure(root), "--ghost", self.figure(root))
        settings = character.config(root)
        self.assertNotIn("cutout", settings)
        self.assertEqual(settings["ui"]["figure"], "tools/concept/brave_bea_painting.png")
        self.assertEqual(settings["ui"]["ghost"], "tools/concept/brave_bea_ghost.png")

    def test_copying_a_picture_onto_itself_is_fine(self) -> None:
        """Check that giving a picture that is already in place works."""
        root = self.new()
        with patch.object(dst, "build_one", return_value=0):
            self.assert_ok("art", "brave_bea", "--painting", self.figure(root))
            self.assert_ok(
                "art", "brave_bea", "--painting", str(root / "tools/concept/brave_bea_painting.png")
            )

    def test_refusals_change_nothing(self) -> None:
        """Check that bad `dst art` options are refused and change nothing."""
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
        """Check that art settings that can't build are put back as they were."""
        root = self.new()
        character.write_settings(root, {"id": "brave_bea"})
        before = snapshot(root)
        self.assert_refused("ui requires figure and ghost", "art", "brave_bea", "--ghost", self.figure(root))
        self.assertEqual(snapshot(root), before)


class Rename(Scratch):
    """Tests for `dst rename`."""

    def test_renaming_matches_making_it_with_the_new_name(self) -> None:
        """Check that renaming gives the same files as making the character with the new name."""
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
        """Check that only whole ids are renamed, not words that merely contain the id."""
        root = self.new("bea", "Bea")
        speech = root / "scripts/speech_bea.lua"
        write(speech, read(speech) + "-- beard, bea_none, BEA_HEALTH, abea\n")
        self.assert_ok("rename", "bea", "zed", "--no-build")
        self.assertIn("-- beard, zed_none, ZED_HEALTH, abea", read(self.repo / "zed/scripts/speech_zed.lua"))
        self.assertEqual(character.config(self.repo / "zed")["ui"]["name_lines"], ["BEA"])

    def test_refuses_bad_names_and_changes_nothing(self) -> None:
        """Check that bad names are refused and no folder changes."""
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
        """Check that a rename that fails part way leaves the character untouched."""
        root = self.new("bea", "Bea")
        before = snapshot(root)
        with patch.object(rename, "copy_file", side_effect=OSError("disk full")):
            self.assert_refused("disk full", "rename", "bea", "zed", "--no-build")
        self.assertEqual(snapshot(root), before)
        self.assertEqual(sorted(path.name for path in self.repo.iterdir()), ["bea", "install.sh"])

    def test_hand_edited_add_on_files_stay_yours(self) -> None:
        """Check that hand-edited add-on files stay the modder's after a rename."""
        root = self.new("bea", "Bea", "--with", "pet")
        mine = root / "scripts/bea_tallbird_def.lua"
        write(mine, read(mine) + "-- mine\n")
        self.assert_ok("rename", "bea", "zed", "--no-build")
        self.assert_ok("add", "pet", "zed")
        self.assertIn("kept your", self.out)
        self.assertTrue(read(self.repo / "zed/scripts/zed_tallbird_def.lua").rstrip().endswith("-- mine"))


class Commands(Scratch):
    """Tests for the smaller commands: install, build, verify, list, doctor and check."""

    def test_install_passes_options_to_install_sh(self) -> None:
        """Check that `dst install` passes its options on to install.sh."""
        with patch("subprocess.run", return_value=MagicMock(returncode=0)) as run:
            self.assert_ok("install", "--dry-run")
            self.assert_ok("install", "brave_bea", "--dry-run", "--override")
        first, second = (call.args[0][1:] for call in run.call_args_list)
        self.assertEqual(first, [str(self.repo / "install.sh"), "--dry-run"])
        self.assertEqual(
            second, [str(self.repo / "install.sh"), "--character", "brave_bea", "--dry-run", "--override"]
        )

    def test_install_options_keep_their_values(self) -> None:
        """Check that install options keep their values and `--help` still works."""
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
        """Check that install passes on install.sh's exit code and needs Git Bash."""
        with patch("subprocess.run", return_value=MagicMock(returncode=3)):
            self.assertEqual(self.run_dst("install"), 3)
        with patch("shutil.which", return_value=None):
            self.assert_refused("Git Bash", "install")

    def test_other_commands_reject_unknown_options(self) -> None:
        """Check that commands other than install reject unknown options."""
        with self.assertRaises(SystemExit) as stopped, redirect_stderr(io.StringIO()):
            dst.main(["list", "--dry-run"])
        self.assertEqual(stopped.exception.code, UNUSABLE)

    def test_build_and_verify_need_one_target(self) -> None:
        """Check that build and verify need exactly one character or `--all`."""
        for command in ("build", "verify"):
            self.assert_refused("no characters in", command, "--all")
            self.new("bea", "Bea")
            self.assert_refused("name one character, or use --all", command)
            self.assert_refused("name one character, or use --all", command, "bea", "--all")
            shutil.rmtree(self.repo / "bea")

    def test_build_reports_each_failure_and_goes_on(self) -> None:
        """Check that `build --all` reports each failure and carries on with the rest."""
        self.new("bea", "Bea")
        self.new("zed", "Zed")
        with patch.object(dst, "build", side_effect=ValueError("broken")) as build:
            self.assertEqual(self.run_dst("build", "--all"), 1)
        self.assertEqual(build.call_count, 2)
        self.assertIn("bea: ValueError: broken", self.err)
        self.assertIn("zed: ValueError: broken", self.err)

    def test_verify_finds_what_is_out_of_date(self) -> None:
        """Check that verify reports an unbuilt character and an out-of-date install.sh."""
        root = self.new("bea", "Bea")
        self.assertEqual(self.run_dst("verify", "bea"), 1)
        self.assertIn("not built yet", self.err)
        self.assertEqual(installer_problems(root), [])
        (root / "install.sh").write_text("old\n", encoding="utf-8")
        self.assertIn("install.sh differs", installer_problems(root)[0])

    def test_verify_finds_unlisted_libraries(self) -> None:
        """Check that verify finds shared libraries missing from the character's list."""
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
        """Check that a library needed by another listed library counts as needed."""
        root = self.new("bea", "Bea")  # its own code requires only petkit; petkit needs lines
        prefab = root / "scripts/prefabs/bea.lua"
        write(prefab, read(prefab) + '\nlocal Pet = require "bea_petkit/pet"\n')
        self.assertIn("shared library lines", "\n".join(addons.library_problems(root, ["petkit"])))
        self.assertEqual(addons.library_problems(root, ["lines", "petkit"]), [])

    def test_list_skips_hidden_folders_and_survives_a_broken_one(self) -> None:
        """Check that `dst list` leaves out hidden folders and still lists the rest past a broken one."""
        self.new()
        self.new("bold_bo", "Bold Bo")
        (self.repo / "bold_bo" / "modmain.lua").write_text("not a character", encoding="utf-8")
        (self.repo / "bold_bo" / "modinfo.lua").unlink()
        hidden = self.repo / ".scratch"
        hidden.mkdir()
        (hidden / "character.json").write_text("{}", encoding="utf-8")
        self.assert_ok("list")
        self.assertIn("bold_bo (can't read it:", self.out)
        self.assertIn("brave_bea (v1.0.0", self.out)
        self.assertNotIn(".scratch", self.out)

    def test_list(self) -> None:
        """Check that `dst list` shows version, add-ons and placeholders."""
        self.new("bea", "Bea", "--with", "perk:damage")
        self.assert_ok("list")
        self.assertIn(
            f"bea (v1.0.0; perk damage; placeholder: {TEXT_PLACEHOLDERS})",
            self.out,
        )
        self.assertIn("--set multiplier=1.25", self.out)
        self.assertIn("pet tallbird:", self.out)

    def test_doctor(self) -> None:
        """Check that `dst doctor` reports each problem and each fine character."""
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
        """Check that `dst check` runs every quality gate and fails if one fails."""
        results = [MagicMock(returncode=code) for code in (0, 1, 0, 0)]
        with patch.object(dst, "run", side_effect=results) as run:
            self.assertEqual(self.run_dst("check"), 1)
        self.assertEqual(run.call_count, len(dst.QUALITY_GATES))
        self.assertIn("[PROBLEM] linting", self.out)


class NewInOneGo(Scratch):
    """`dst new` takes every `dst set` option, and says what it made and chose."""

    def test_takes_set_options(self) -> None:
        """Check that `dst new` accepts the `dst set` options and records them."""
        root = self.new(
            "watniss",
            "Watniss",
            "--gender",
            "FEMALE",
            "--name",
            "Wat",
            "--title",
            "The Kindled",
            "--quote",
            "I volunteer!",
            "--perk",
            "Never misses",
            "--perk",
            "Plays with fire",
            "--about",
            "She hunts.",
            "--health",
            "175",
            "--speed",
            "1.1",
            "--bio",
            "Favorite Color: Ember orange",
            "--bio",
            'Least Favorite Thing: "Odds"',
            "--description",
            "Play as Watniss",
            "--skin-description",
            "Hunting clothes.",
        )
        for name, value in (
            ("full_name", "Watniss"),
            ("name", "Wat"),
            ("title", "The Kindled"),
            ("quote", "I volunteer!"),
            ("perks", "*Never misses\\n*Plays with fire"),
            ("about", "She hunts."),
            ("health", "175"),
            ("speed", "1.1"),
            ("gender", "FEMALE"),
        ):
            self.assertEqual(edit.current(root, name), value, name)
        self.assertNotIn("Hello, Constant!", read(root / "modmain.lua"))  # the wardrobe quote too
        self.assertIn("  perk: Plays with fire", self.out)
        self.assertEqual(
            edit.value_of(root, "bios"), 'Favorite Color: Ember orange\nLeast Favorite Thing: "Odds"'
        )
        self.assertEqual(nextsteps.starter_text(root), ["speech"])

    def test_a_bad_setting_is_refused_before_anything_is_made(self) -> None:
        """Check that a bad setting is refused before anything is made."""
        self.assert_refused(
            "--health: '-1' must be more than 0", "new", "bea", "--full-name", "Bea", "--health", "-1"
        )
        self.assert_refused("--title:", "new", "bea", "--full-name", "Bea", "--title", "")
        self.assertEqual([path.name for path in self.repo.iterdir()], ["install.sh"])

    def test_needs_a_full_name(self) -> None:
        """Check that `dst new` asks for a full name."""
        self.assert_refused('give the full name, like --full-name "Brave Bea"', "new", "bea")

    def test_name_alone_is_still_the_full_name_with_a_note(self) -> None:
        """Check that `--name` alone becomes the full name, with a note that it changed meaning."""
        self.assert_ok("new", "bea", "--name", "Brave Bea", "--no-build", "--author", "t")
        root = self.repo / "bea"
        self.assertEqual(edit.current(root, "full_name"), "Brave Bea")
        self.assertEqual(edit.current(root, "name"), "Bea")
        self.assertIn("--name is now the short in-game name", self.err)

    def test_the_voice_is_picked_for_the_gender(self) -> None:
        """Check that the voice is picked from the gender unless one is given."""
        for gender, voice in edit.DEFAULT_VOICE.items():
            root = self.new(f"bea_{gender.lower()}", "Bea", "--gender", gender)
            self.assertEqual(edit.current(root, "voice"), voice)
            self.assertIn(f"voice: {voice} (picked for {gender})", self.out)
        root = self.new("bea_given", "Bea", "--gender", "FEMALE", "--voice", "wendy")
        self.assertEqual(edit.current(root, "voice"), "wendy")
        self.assertIn("voice: wendy\n", self.out)

    def test_says_where_the_author_came_from(self) -> None:
        """Check that `dst new` says whether the author came from git."""
        with patch.object(dst, "git_author", return_value="Rob"):
            self.assert_ok("new", "bea", "--full-name", "Bea", "--no-build")
        self.assertIn("author: Rob (from git's user.name)", self.out)
        with patch.object(dst, "git_author", return_value=""):
            self.assert_ok("new", "zed", "--full-name", "Zed", "--no-build")
        self.assertIn("author: none (git has no user.name)", self.out)


TEXT_PLACEHOLDERS = (
    "body art, portraits, title, quote, perks, about, bios, description, skin_description, speech"
)


class Transparency(Scratch):
    """What `set`, `list`, `verify` and `next` say."""

    def write_own_text(self, root: Path) -> None:
        """Replace all the starter text: select screen, lobby, Mods screen, wardrobe and speech."""
        self.assert_ok(
            "set", root.name, "--title", "T", "--quote", "Q", "--perk", "P", "--about", "A",
            "--bio", "Favorite Color: Green", "--description", "D", "--skin-description", "S",
        )  # fmt: skip
        speech = root / f"scripts/speech_{root.name}.lua"
        write(speech, read(speech).replace('"A tree."', '"Timber!"'))

    def test_set_shows_old_and_new_values(self) -> None:
        """Check that `dst set` shows each old and new value."""
        self.new()
        self.assert_ok("set", "brave_bea", "--title", "The Fearless", "--health", "150", "--perk", "Brave")
        self.assertIn("title: The Brand New -> The Fearless", self.out)
        self.assertIn("health: 150 (unchanged)", self.out)
        self.assertIn("perk: Is brand new / Has powers coming soon -> Brave", self.out)
        self.assertIn("(changed modmain.lua)", self.out)

    def test_quote_changes_the_wardrobe_quote_too(self) -> None:
        """Check that setting the quote also sets the wardrobe quote."""
        root = self.new()
        self.assert_ok("set", "brave_bea", "--quote", "Onward!")
        main = read(root / "modmain.lua")
        self.assertIn('STRINGS.CHARACTER_QUOTES.brave_bea = "\\"Onward!\\""', main)
        self.assertIn('STRINGS.SKIN_QUOTES.brave_bea_none = "\\"Onward!\\""', main)

    def test_settings_are_shown_like_their_options(self) -> None:
        """Check that settings are shown in the same form as their options."""
        self.new()
        self.assert_ok("set", "brave_bea")
        self.assertIn("  full-name: Brave Bea", self.out)
        self.assertIn("  perk: Is brand new\n  perk: Has powers coming soon", self.out)
        self.assertIn(
            f"still placeholder: {TEXT_PLACEHOLDERS} (see `dst next brave_bea`)",
            self.out,
        )

    def test_replacing_the_figure_in_place_clears_the_portrait_warning(self) -> None:
        """Check that replacing the figure in place clears the placeholder portrait warning."""
        root = self.new()
        figure = root / scaffold.FIGURE.format(id=root.name)
        self.assertTrue(nextsteps.has_placeholder_figure(root))
        shutil.copyfile(root / "exported/brave_bea/headbase/headbase-0.png", figure)
        self.assertFalse(nextsteps.has_placeholder_figure(root))

    def test_placeholders_go_as_they_are_replaced(self) -> None:
        """Check that placeholders disappear as the real text and art replace them."""
        root = self.new()
        self.assertEqual(
            nextsteps.placeholders(root), [part.strip() for part in TEXT_PLACEHOLDERS.split(",")]
        )
        self.write_own_text(root)
        with patch.object(dst, "build_one", return_value=0):
            self.assert_ok("art", "brave_bea", "--painting", str(root / "tools/concept/brave_bea_figure.png"))
        self.assertEqual(nextsteps.placeholders(root), ["body art"])
        sprite = next((root / "exported/brave_bea").rglob("*.png"))
        sprite.write_bytes(sprite.read_bytes() + b"\0")
        self.assertEqual(nextsteps.placeholders(root), [])
        self.assertEqual(nextsteps.placeholders(ISLA), [])

    def test_next_lists_only_what_is_left(self) -> None:
        """Check that `dst next` lists only the work that is left."""
        self.new()
        self.assert_ok("next", "brave_bea")
        self.assertIn(
            'set brave_bea --title "The ..." --quote "..." --perk "..." --perk "..." --about "..."', self.out
        )
        self.assertIn("art brave_bea --painting <picture>", self.out)
        self.assertIn("build its art: python -m uv run tools/dst.py build brave_bea", self.out)
        self.write_own_text(self.repo / "brave_bea")
        self.assert_ok("next", "brave_bea")
        self.assertNotIn("write its own text", self.out)
        self.assertNotIn("speech brave_bea", self.out)
        self.assertIn("give it powers", self.out)
        self.assert_ok("add", "perk", "brave_bea", "damage")
        self.assert_ok("next", "brave_bea")
        self.assertNotIn("give it powers", self.out)

    def test_verify_notes_placeholders_without_failing(self) -> None:
        """Check that verify mentions placeholders without failing."""
        self.new()
        with patch.object(dst, "verify_all", return_value="fine"):
            self.assert_ok("verify", "brave_bea")
        self.assertIn("still placeholder: body art", self.out + self.err)

    def test_list_shows_version_and_placeholders(self) -> None:
        """Check that `dst list` shows each character's version and placeholders."""
        self.new()
        self.assert_ok("list")
        self.assertIn("brave_bea (v1.0.0; no add-ons; placeholder: body art", self.out)


class DryRun(Scratch):
    """--dry-run works on a scratch copy and changes nothing."""

    def assert_nothing_changes(self, *argv: str) -> None:
        """Check that a dry run of ARGV changes no files and builds nothing."""
        before = {path.name: snapshot(path) for path in self.repo.iterdir() if path.is_dir()}
        with patch.object(dst, "build") as build:
            self.assert_ok(*argv, "--dry-run")
        build.assert_not_called()
        self.assertEqual({path.name: snapshot(path) for path in self.repo.iterdir() if path.is_dir()}, before)
        self.assertIn("Dry run: nothing will be changed", self.out)
        self.assertEqual(character.REPO, self.repo)

    def test_each_command(self) -> None:
        """Check that every command that changes files has a harmless dry run."""
        root = self.new()
        figure = str(root / "tools/concept/brave_bea_figure.png")
        for argv in (
            ("set", "brave_bea", "--title", "The Fearless", "--full-name", "Bold Bea"),
            ("items", "brave_bea", "--add", "flint"),
            ("add", "pet", "brave_bea"),
            ("art", "brave_bea", "--painting", figure),
            ("new", "zed", "--full-name", "Zed"),
            ("rename", "brave_bea", "bold_bea"),
        ):
            with self.subTest(argv=argv):
                self.assert_nothing_changes(*argv)
        self.assertIn("would rename brave_bea/ to bold_bea/", self.out)
        self.assertIn("would change", self.out)

    def test_says_what_would_change(self) -> None:
        """Check that a dry run says what would change."""
        self.new()
        self.assert_ok("set", "brave_bea", "--title", "The Fearless", "--dry-run")
        self.assertIn("title: The Brand New -> The Fearless", self.out)
        self.assertIn("would change 1: brave_bea/modmain.lua", self.out)
        self.assert_ok("set", "brave_bea", "--title", "The Brand New", "--dry-run")
        self.assertIn("would change nothing", self.out)
        self.assert_ok("add", "pet", "brave_bea", "--dry-run")
        self.assertIn("would add", self.out)
        self.assertIn("would add 9: brave_bea/scripts/brave_bea_lines/lines.lua", self.out)
        self.assertIn("and 1 more", self.out)  # 8 of each kind are listed
        self.assertIn("would change 2: brave_bea/character.json, brave_bea/modmain.lua", self.out)

    def test_remove_dry_run(self) -> None:
        """Check that `dst remove --dry-run` changes nothing."""
        self.new("brave_bea", "Brave Bea", "--with", "pet")
        self.assert_nothing_changes("remove", "pet", "brave_bea")
        self.assertIn("would remove", self.out)

    def test_refusals_still_refuse(self) -> None:
        """Check that a dry run still refuses bad values."""
        self.new()
        self.assert_refused("must be more than 0", "set", "brave_bea", "--health", "0", "--dry-run")
        self.assertEqual(character.REPO, self.repo)
        self.assert_refused(
            "needs a character's folder name", "set", "../brave_bea", "--title", "T", "--dry-run"
        )


class Guidance(Scratch):
    """Help and errors say where to read more."""

    def help_of(self, *argv: str) -> str:
        """Return the `--help` text for the command ARGV."""
        out = io.StringIO()
        with self.assertRaises(SystemExit), redirect_stdout(out):
            dst.parse([*argv, "--help"])
        return out.getvalue()

    def test_every_command_names_its_guide(self) -> None:
        """Check that every command's help names its guide."""
        for command, guide in dst.COMMAND_GUIDES.items():
            with self.subTest(command=command):
                self.assertIn(f"Guide: {nextsteps.GUIDES[guide]}", self.help_of(command))

    def test_top_level_help_says_where_to_start(self) -> None:
        """Check that the top-level help says where to start."""
        self.assertIn("New here? Start with docs/README.md", self.help_of())

    def test_setting_help_gives_the_rules(self) -> None:
        """Check that `dst set --help` gives the rules for each setting."""
        text = " ".join(self.help_of("set").split())
        self.assertIn("up to 30 letters, digits, spaces, ' or -", text)
        self.assertIn("Slim, Grim or None", text)
        self.assertIn("death announcements", text)
        self.assertIn("any number above 0", text)

    def test_errors_point_to_help_and_the_guide(self) -> None:
        """Check that errors point to the command's help and guide."""
        self.new()
        self.assert_refused(
            "(help: dst set --help; guide: docs/2-start-your-character.md)",
            "set",
            "brave_bea",
            "--health",
            "x",
        )


class Stamp(Scratch):
    """Tests for the build stamp that spots out-of-date art."""

    def test_finds_art_changed_since_the_last_build(self) -> None:
        """Check that art changed since the last build is found."""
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
        """Check that the shared templates and animation banks count as build inputs."""
        found = {path.as_posix() for path in stamp.inputs(ISLA, character.config(ISLA))}
        self.assertTrue(any("/templates/esctemplate_parts/" in path for path in found))
        self.assertTrue(any("/templates/ghost_parts/" in path for path in found))
        self.assertTrue(any(path.endswith("/templates/player_anim.bin") for path in found))

    def test_line_endings_dont_count(self) -> None:
        """Check that line endings don't count as a change."""
        root = self.new()
        settings = character.config(root)
        stamp.write_stamp(root, settings)
        path = root / "character.json"
        path.write_bytes(path.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
        self.assertEqual(stamp.problems(root, settings), [])


class Settings(unittest.TestCase):
    """Tests for reading and writing character.json."""

    def test_isla_settings_round_trip_exactly(self) -> None:
        """Check that Isla's settings are written back exactly as they were read."""
        text = (ISLA / "character.json").read_text(encoding="utf-8")
        self.assertEqual(character.format_settings(json.loads(text)), text.replace("\r\n", "\n"))

    def test_strings_are_kept_as_they_are(self) -> None:
        """Check that strings, lists and empty values survive writing and reading."""
        data = {"id": "x", "note": "a [1,  2] b", "flat": [1, "two"], "nested": [[1], {"k": []}], "empty": {}}
        self.assertEqual(json.loads(character.format_settings(data)), data)
        self.assertIn('"flat": [1, "two"]', character.format_settings(data))


if __name__ == "__main__":
    unittest.main()
