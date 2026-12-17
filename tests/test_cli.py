"""The dst command line, run in a scratch repository: new characters, add-ons, set, items, art, rename."""

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tools"))

import addons
import character
import dst
import edit
import lua_libs
import scaffold
import stamp
from textfiles import read

ISLA = REPO / "awesome_isla"


def snapshot(root: Path) -> dict[str, bytes]:
    """Every file under ROOT except its art, by path."""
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

    def run_dst(self, *argv: str) -> int:
        with patch("sys.stdout"), patch("sys.stderr"):
            return dst.main(list(argv))

    def new(self, name: str = "brave_bea", full_name: str = "Brave Bea", *more: str) -> Path:
        code = self.run_dst("new", name, "--name", full_name, "--no-build", "--author", "t", *more)
        self.assertEqual(code, 0)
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

    def test_name_lines(self) -> None:
        self.assertEqual(edit.name_lines("Bea"), ["BEA"])
        self.assertEqual(edit.name_lines("Brave Little Bea"), ["BRAVE LITTLE", "BEA"])

    def test_refuses_bad_or_taken_names(self) -> None:
        self.new()
        for argv in (
            ("brave_bea", "--name", "Bea"),
            ("Brave", "--name", "Bea"),
            ("dot_bea", "--name", "Bea."),
            ("end", "--name", "End"),  # a Lua word
            ("wilson", "--name", "Wilson"),  # one of the game's characters
            ("long_bea", "--name", "Bea", "--author", "x" * 61),
            ("pet_bea", "--name", "Bea", "--with", "nothing"),
            ("perk_bea", "--name", "Bea", "--with", "perk:nope"),
            ("perk_bea", "--name", "Bea", "--with", "perk"),  # perks have no default: name one
        ):
            self.assertEqual(self.run_dst("new", *argv, "--no-build"), 2, argv)
        self.assertEqual(sorted(path.name for path in self.repo.iterdir()), ["brave_bea", "install.sh"])

    def test_escapes_names_in_lua(self) -> None:
        root = self.new("oneil", "Bea O'Neil", "--author", 'Rob "the" O\\Brien')
        modinfo = read(root / "modinfo.lua")
        self.assertIn('author = "Rob \\"the\\" O\\\\Brien"', modinfo)

    def test_a_failure_leaves_nothing_behind(self) -> None:
        with patch.object(scaffold, "copy_art", side_effect=OSError("disk full")):
            self.assertEqual(self.run_dst("new", "brave_bea", "--name", "Brave Bea", "--no-build"), 2)
        self.assertEqual([path.name for path in self.repo.iterdir()], ["install.sh"])
        self.new()  # and trying again works

    def test_with_addons(self) -> None:
        root = self.new("brave_bea", "Brave Bea", "--with", "pet", "--with", "perk:damage")
        self.assertEqual(sorted(addons.installed(root)), [("perk", "damage"), ("pet", "tallbird")])


class AddOns(Scratch):
    def test_add_is_repeatable_and_remove_undoes_it(self) -> None:
        root = self.new()
        before = snapshot(root)
        self.assertEqual(self.run_dst("add", "pet", "brave_bea"), 0)
        added = snapshot(root)
        self.assertIn("scripts/prefabs/brave_bea_tallbird.lua", added)
        self.assertIn("scripts/brave_bea_petkit/pet.lua", added)
        self.assertEqual(addons.installed(root), [("pet", "tallbird")])
        self.assertEqual(self.run_dst("add", "pet", "brave_bea"), 0)
        self.assertEqual(snapshot(root), added)
        self.assertEqual(self.run_dst("remove", "pet", "brave_bea"), 0)
        self.assertEqual(snapshot(root), before)
        self.assertEqual(self.run_dst("add", "pet", "brave_bea"), 0)
        self.assertEqual(snapshot(root), added)

    def test_keeps_line_endings(self) -> None:
        root = self.new()
        main = root / "modmain.lua"
        main.write_bytes(main.read_bytes().replace(b"\n", b"\r\n"))
        self.run_dst("add", "pet", "brave_bea")
        text = main.read_bytes()
        self.assertIn(b"dst add-on", text)
        self.assertEqual(text.count(b"\n"), text.count(b"\r\n"))

    def test_never_overwrites_or_deletes_edited_files_unless_forced(self) -> None:
        for name in ("scripts/prefabs/brave_bea_tallbird.lua", "scripts/brave_bea_tallbird_def.lua"):
            with self.subTest(name=name):
                self.check_edited_file_is_kept(name)

    def check_edited_file_is_kept(self, name: str) -> None:
        shutil.rmtree(self.repo / "brave_bea", ignore_errors=True)
        root = self.new()
        self.run_dst("add", "pet", "brave_bea")
        prefab = root / name
        made = prefab.read_bytes()
        prefab.write_bytes(made + b"-- mine\n")
        self.run_dst("add", "pet", "brave_bea")
        self.assertTrue(prefab.read_bytes().endswith(b"-- mine\n"))
        self.run_dst("remove", "pet", "brave_bea")
        self.assertTrue(prefab.read_bytes().endswith(b"-- mine\n"))
        self.run_dst("add", "pet", "brave_bea", "--force")
        self.assertEqual(prefab.read_bytes(), made)
        prefab.write_bytes(made + b"-- mine\n")
        self.run_dst("remove", "pet", "brave_bea", "--force")
        self.assertFalse(prefab.exists())

    def test_refreshes_files_it_wrote_when_the_name_changes(self) -> None:
        root = self.new()
        self.run_dst("add", "pet", "brave_bea")
        self.assertEqual(self.run_dst("set", "brave_bea", "--name", "Bee"), 0)
        self.assertIn("Bee's Tallbird", read(root / "modmain.lua"))
        self.assertEqual(addons.problems(root), [])

    def test_nothing_changes_when_it_fails(self) -> None:
        root = self.new()
        (root / "character.json").write_text('{"id": "brave_bea", "lua": ["nope"]}', encoding="utf-8")
        before = snapshot(root)
        self.assertEqual(self.run_dst("add", "pet", "brave_bea"), 2)
        self.assertEqual(snapshot(root), before)

    def test_reads_character_json_with_a_bom(self) -> None:
        root = self.new()
        settings = root / "character.json"
        settings.write_bytes(b"\xef\xbb\xbf" + settings.read_bytes())
        self.assertEqual(self.run_dst("add", "pet", "brave_bea"), 0)
        data = character.read_settings(root)
        self.assertEqual(list(data)[:2], ["id", "lua"])
        self.assertEqual(data["ui"]["head_box"], "auto")

    def test_a_damaged_block_is_reported_not_doubled(self) -> None:
        root = self.new()
        self.run_dst("add", "pet", "brave_bea")
        main = root / "modmain.lua"
        main.write_text(read(main).replace("-- [end add-on: pet tallbird]", "-- the end"), encoding="utf-8")
        self.assertEqual(self.run_dst("add", "pet", "brave_bea"), 2)
        self.assertEqual(self.run_dst("remove", "pet", "brave_bea"), 2)
        self.assertEqual(read(main).count("[dst add-on: pet tallbird]"), 1)

    def test_remove_keeps_libraries_the_character_still_uses(self) -> None:
        root = self.isla()
        self.assertEqual(self.run_dst("remove", "pet", "awesome_isla"), 0)
        self.assertEqual(character.config(root)["lua"], ["lines"])
        self.assertFalse((root / "scripts/awesome_isla_petkit").exists())
        self.assertEqual(lua_libs.problems(root, ["lines"]), [])

    def test_remove_finds_requires_however_they_are_written(self) -> None:
        root = self.new()
        self.run_dst("add", "pet", "brave_bea")
        prefab = root / "scripts/prefabs/brave_bea.lua"
        prefab.write_text(
            read(prefab) + "\nlocal Lines = require('brave_bea_lines/lines')\n", encoding="utf-8"
        )
        self.run_dst("remove", "pet", "brave_bea")
        self.assertEqual(character.config(root)["lua"], ["lines"])

    def test_remove_drops_settings_left_empty(self) -> None:
        root = self.new()
        before = set(character.read_settings(root))
        self.run_dst("add", "pet", "brave_bea")
        self.run_dst("remove", "pet", "brave_bea")
        self.assertEqual(set(character.read_settings(root)), before)

    def test_remove_needs_the_add_on(self) -> None:
        self.new()
        self.assertEqual(self.run_dst("remove", "pet", "brave_bea"), 2)

    def test_settings_are_checked_and_remembered(self) -> None:
        root = self.new()
        self.assertEqual(self.run_dst("add", "perk", "brave_bea", "armor", "--set", "share=2"), 2)
        self.assertEqual(self.run_dst("add", "perk", "brave_bea", "armor", "--set", "colour=red"), 2)
        self.assertEqual(self.run_dst("add", "perk", "brave_bea", "armor", "--set", "share=0.3"), 0)
        self.assertIn("SetModifier(inst, 0.3,", read(root / "modmain.lua"))
        self.assertEqual(self.run_dst("add", "perk", "brave_bea", "armor"), 0)
        self.assertIn("SetModifier(inst, 0.3,", read(root / "modmain.lua"))

    def test_stale_blocks_are_found(self) -> None:
        root = self.new()
        self.run_dst("add", "perk", "brave_bea", "damage")
        self.assertEqual(addons.problems(root), [])
        main = root / "modmain.lua"
        main.write_text(
            read(main).replace("SetModifier(inst, 1.25,", "SetModifier(inst, 9,"), encoding="utf-8"
        )
        self.assertNotEqual(addons.problems(root), [])

    def test_isla_is_in_step_with_the_preset(self) -> None:
        # Isla's pet is the tallbird preset exactly: change the preset, then run `dst add pet awesome_isla`.
        self.assertEqual(addons.problems(ISLA), [])
        fills = addons.values(ISLA, {})
        for path, made in addons.planned_files(ISLA, "pet", "tallbird", fills).items():
            self.assertEqual(read(path), made, path)


class Set(Scratch):
    def test_setting_the_same_values_changes_nothing(self) -> None:
        root = self.isla()  # hand-written, with Windows line endings
        before = snapshot(root)
        values = {name: edit.current(root, name) for name in edit.SETTINGS}
        unescaped = {name: value.replace('\\"', '"').replace("\\n", "\n") for name, value in values.items()}
        self.assertEqual(edit.apply_set(root, unescaped).changed, [])
        self.assertEqual(snapshot(root), before)

    def test_changes_only_the_value(self) -> None:
        root = self.new()
        before = read(root / "modmain.lua")
        self.assertEqual(self.run_dst("set", "brave_bea", "--health", "175", "--gender", "MALE"), 0)
        after = read(root / "modmain.lua")
        self.assertIn("TUNING.BRAVE_BEA_HEALTH = 175", after)
        self.assertIn('AddModCharacter("brave_bea", "MALE"', after)
        self.assertEqual(len(after.splitlines()), len(before.splitlines()))

    def test_full_name_updates_the_nameplates_settings(self) -> None:
        root = self.new()
        with patch.object(dst, "build_one", return_value=0) as rebuild:
            self.assertEqual(self.run_dst("set", "brave_bea", "--full-name", "Bold Bea"), 0)
        rebuild.assert_called_once()
        self.assertEqual(character.config(root)["ui"]["name_lines"], ["BOLD", "BEA"])
        self.assertIn('name = "Bold Bea"', read(root / "modinfo.lua"))

    def test_bad_values_and_hand_edited_lines_are_refused(self) -> None:
        root = self.new()
        self.assertEqual(self.run_dst("set", "brave_bea", "--health", "lots"), 2)
        prefab = root / "scripts/prefabs/brave_bea.lua"
        prefab.write_text(read(prefab).replace("local WALK_SPEED = 1", "local SPEED = 1"), encoding="utf-8")
        before = snapshot(root)
        self.assertEqual(self.run_dst("set", "brave_bea", "--health", "175", "--speed", "2"), 2)
        self.assertEqual(snapshot(root), before)

    def test_bump(self) -> None:
        root = self.new()
        self.run_dst("set", "brave_bea", "--bump", "minor")
        self.assertEqual(edit.current(root, "version"), "1.1.0")
        self.assertEqual(edit.bumped("1.2.3", "major"), "2.0.0")
        self.assertEqual(edit.bumped("1.2.3", "patch"), "1.2.4")


class Items(Scratch):
    def test_add_and_remove(self) -> None:
        root = self.new()
        before = read(root / "modmain.lua")
        items = edit.starting_items(root)
        self.run_dst("items", "brave_bea", "--add", "flint", "--add", "spear")
        self.assertEqual(edit.starting_items(root), [*items, "flint", "spear"])
        self.run_dst("items", "brave_bea", "--remove", "flint", "--remove", "spear")
        self.assertEqual(read(root / "modmain.lua"), before)
        self.assertEqual(self.run_dst("items", "brave_bea", "--remove", "flint"), 2)
        self.assertEqual(self.run_dst("items", "brave_bea", "--add", "Flint!"), 2)


class Art(Scratch):
    def test_points_settings_at_copied_pictures(self) -> None:
        root = self.new()
        painting = root / "tools/concept/brave_bea_figure.png"
        with patch.object(dst, "build_one", return_value=0):
            code = self.run_dst(
                "art", "brave_bea", "--painting", str(painting), "--cutout", "--head-box", "1,2,3,4"
            )
        self.assertEqual(code, 0)
        settings = character.config(root)
        self.assertEqual(settings["cutout"]["source"], "tools/concept/brave_bea_painting.png")
        self.assertEqual(settings["ui"]["figure"], "tools/concept/brave_bea_cutout.png")
        self.assertEqual(settings["ui"]["head_box"], [1, 2, 3, 4])
        self.assertEqual(self.run_dst("art", "brave_bea", "--head-box", "top"), 2)
        self.assertEqual(self.run_dst("art", "brave_bea"), 2)
        self.assertEqual(self.run_dst("art", "brave_bea", "--cutout"), 2)


class Rename(Scratch):
    def test_renaming_matches_making_it_with_the_new_name(self) -> None:
        self.new("aaa_bea", "Brave Bea", "--with", "pet")
        self.assertEqual(self.run_dst("rename", "aaa_bea", "zed_bea", "--no-build"), 0)
        self.assertFalse((self.repo / "aaa_bea").exists())
        renamed = text_files(self.repo / "zed_bea")
        shutil.rmtree(self.repo / "zed_bea")
        made = text_files(self.new("zed_bea", "Brave Bea", "--with", "pet"))
        self.assertEqual(sorted(renamed), sorted(made))
        for name in made:
            self.assertEqual(renamed[name], made[name], name)

    def test_only_whole_ids_change(self) -> None:
        root = self.new("bea", "Bea")
        speech = root / "scripts/speech_bea.lua"
        speech.write_text(read(speech) + "-- beard, bea_none, BEA_HEALTH, abea\n", encoding="utf-8")
        self.run_dst("rename", "bea", "zed", "--no-build")
        self.assertIn("-- beard, zed_none, ZED_HEALTH, abea", read(self.repo / "zed/scripts/speech_zed.lua"))

    def test_refuses_taken_names(self) -> None:
        self.new("bea", "Bea")
        self.new("zed", "Zed")
        self.assertEqual(self.run_dst("rename", "bea", "zed", "--no-build"), 2)
        self.assertEqual(self.run_dst("rename", "bea", "wilson", "--no-build"), 2)
        self.assertTrue((self.repo / "bea").is_dir())


class Install(Scratch):
    def test_passes_options_to_install_sh(self) -> None:
        with patch("subprocess.run", return_value=MagicMock(returncode=0)) as run:
            self.assertEqual(self.run_dst("install", "--dry-run"), 0)
            self.assertEqual(self.run_dst("install", "brave_bea", "--dry-run", "--yes"), 0)
        first, second = (call.args[0][1:] for call in run.call_args_list)
        self.assertEqual(first, [str(self.repo / "install.sh"), "--dry-run"])
        self.assertEqual(
            second, [str(self.repo / "install.sh"), "--character", "brave_bea", "--dry-run", "--yes"]
        )

    def test_other_commands_reject_unknown_options(self) -> None:
        with self.assertRaises(SystemExit):
            self.run_dst("list", "--dry-run")

    def test_failures_exit_with_one(self) -> None:
        self.new("bea", "Bea")
        self.new("zed", "Zed")
        with patch.object(dst, "build", side_effect=ValueError("broken")):
            self.assertEqual(self.run_dst("build", "--all"), 1)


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


class Settings(unittest.TestCase):
    def test_isla_settings_round_trip_exactly(self) -> None:
        text = (ISLA / "character.json").read_text(encoding="utf-8")
        self.assertEqual(character.format_settings(json.loads(text)), text.replace("\r\n", "\n"))


if __name__ == "__main__":
    unittest.main()
