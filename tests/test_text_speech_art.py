"""Tests for the lobby bios, the Mods-screen and wardrobe text, `dst speech` and the item art check."""

import re
import shutil
import sys
import unittest
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tools"))
sys.path.insert(0, str(REPO / "tests"))

from test_cli import Scratch

import addons
import anim_rename
import edit
import item_art
import nextsteps
import speech
from bildfmt import kleihash
from textfiles import read, write

WATNISS = REPO / "watniss"


class Bios(Scratch):
    """Tests for lobby bio entries and the starter-text checks."""

    def test_bios_round_trip_with_hostile_text(self) -> None:
        """Check that bios with quotes, backslashes and brackets are written safely and read back."""
        root = self.new()
        tricky = 'Favorite Thing: "quotes" \\ and ]] brackets'
        self.assert_ok("set", "brave_bea", "--bio", "Favorite Color: Green", "--bio", tricky)
        self.assertEqual(edit.value_of(root, "bios"), f"Favorite Color: Green\n{tricky}")
        self.assertIn(
            '{ title = "Favorite Thing", desc = "\\"quotes\\" \\\\ and ]] brackets" },',
            read(root / "modmain.lua"),
        )
        self.assert_ok("set", "brave_bea")
        self.assertIn("bio: Favorite Color: Green\n", self.out)

    def test_keeps_windows_line_endings(self) -> None:
        """Check that setting bios in a file with CRLF line endings leaves every line ending CRLF."""
        root = self.new()
        main = root / "modmain.lua"
        write(main, read(main).replace("\n", "\r\n"))
        self.assert_ok("set", "brave_bea", "--bio", "A: b", "--bio", "C: d")
        self.assertNotRegex(read(main), r"[^\r]\n")
        self.assertEqual(edit.value_of(root, "bios"), "A: b\nC: d")

    def test_refuses_bad_bios(self) -> None:
        """Check that badly formed bios, too many bios, or --bio with --bios are refused."""
        self.new()
        for says, *bios in (
            ("write a bio entry as Title: what it says", "No colon here"),
            ("write a bio entry as Title: what it says", ": no title"),
            ("write a bio entry as Title: what it says", "No text:  "),
            ("at most 3", "A: 1", "B: 2", "C: 3", "D: 4"),
        ):
            with self.subTest(bios=bios):
                self.assert_refused(says, "set", "brave_bea", *(f"--bio={bio}" for bio in bios))
                self.assertIn("--bio:", self.err)
        self.assert_refused("not --bios as well", "set", "brave_bea", "--bio", "A: b", "--bios", "C: d")

    def test_description_counts_as_starter_text_after_a_new_name(self) -> None:
        """Check that the description counts as starter text until it is set by hand."""
        root = self.new()
        self.assertIn("description", nextsteps.starter_text(root))
        self.assert_ok("set", "brave_bea", "--full-name", "Bold Bea", "--name", "Bold")
        self.assertEqual(edit.value_of(root, "description"), "Play as Brave Bea!")
        found = nextsteps.starter_text(root)
        self.assertIn("description", found)
        self.assertIn("skin_description", found)
        self.assert_ok(
            "set", "brave_bea", "--description", "Bold and brave", "--skin-description", "Her coat."
        )
        self.assertNotIn("description", nextsteps.starter_text(root))
        self.assertNotIn("skin_description", nextsteps.starter_text(root))

    def test_speech_is_starter_until_a_line_changes(self) -> None:
        """Check that the speech file counts as starter text until one of its lines is changed."""
        root = self.new()
        path = root / "scripts/speech_brave_bea.lua"
        write(path, read(path).replace("\n", "\r\n").replace("-- What", "-- Notes about what"))
        self.assertTrue(nextsteps.has_starter_speech(root))
        write(path, read(path).replace('"A carrot!"', '"Crunchy."'))
        self.assertFalse(nextsteps.has_starter_speech(root))


class Speech(Scratch):
    """Tests for `dst speech`."""

    def fake_game(self, text: str) -> Path:
        """Make a fake game folder holding the given Wilson speech text, and return its path."""
        game = self.repo / "game"
        (game / "data/databundles").mkdir(parents=True)
        with zipfile.ZipFile(game / speech.BUNDLE, "w") as bundle:
            bundle.writestr(speech.WILSON, text)
        return game

    def test_reports_add_on_lines_and_wilson_coverage(self) -> None:
        """Check that `speech` reports add-on lines as default or own, and Wilson's line coverage."""
        root = self.new("brave_bea", "Brave Bea", "--with", "perk:fishing")
        wilson = """return {
          ANNOUNCE_HUNGRY = "Hungry.", ANNOUNCE_COLD = "Cold.",
          DESCRIBE = { CARROT = "A carrot.", EVERGREEN = { GENERIC = "Tree.", BURNT = "Burnt." },
                       ROCK = "Rock." },
          ANNOUNCE_RANDOM = { "One.", "Two." },
        }"""
        self.assert_ok("speech", "brave_bea", "--game-dir", str(self.fake_game(wilson)), "--missing")
        self.assertIn("brave_bea has 4 lines of its own", self.out)
        self.assertIn("ANNOUNCE_BONUS_FISH: add-on default (perk fishing)", self.out)
        # It has ANNOUNCE_HUNGRY, DESCRIBE.CARROT and one line for every state of EVERGREEN.
        self.assertIn("Wilson's lines: has 4 of 7 (57%)", self.out)
        self.assertIn("  ANNOUNCE_COLD\n", self.out)
        self.assertNotIn("  DESCRIBE.EVERGREEN.BURNT\n", self.out)
        path = root / "scripts/speech_brave_bea.lua"
        write(path, read(path).replace("return {", 'return {\n  ANNOUNCE_BONUS_FISH = "Two fish!",'))
        self.assert_ok("speech", "brave_bea")
        self.assertIn("ANNOUNCE_BONUS_FISH: own line (perk fishing)", self.out)
        self.assertIn("add --game-dir", self.out)

    def test_explains_a_wrong_game_folder_and_bad_speech(self) -> None:
        """Check that a wrong game folder or a speech file that fails to load is refused."""
        root = self.new()
        self.assert_refused("give the game's folder", "speech", "brave_bea", "--game-dir", str(self.repo))
        write(root / "scripts/speech_brave_bea.lua", "return {")
        self.assert_refused("speech_brave_bea.lua", "speech", "brave_bea")

    def test_an_empty_table_is_not_a_line(self) -> None:
        """Check that `DESCRIBE = {}` covers nothing, so add-on descriptions stay add-on defaults."""
        root = self.new("brave_bea", "Brave Bea", "--with", "item:trident")
        write(
            root / "scripts/speech_brave_bea.lua",
            'return {\n  ANNOUNCE_HUNGRY = "Hm.",\n  DESCRIBE = {},\n}\n',
        )
        self.assertEqual(speech.own_lines(root), {"ANNOUNCE_HUNGRY"})
        self.assert_ok("speech", "brave_bea")
        self.assertIn("DESCRIBE.BRAVE_BEA_TRIDENT: add-on default", self.out)

    def test_refuses_a_speech_file_that_returns_nothing(self) -> None:
        """Check that a speech file with no `return` gets a plain message, not a traceback."""
        root = self.new()
        write(root / "scripts/speech_brave_bea.lua", 'local lines = { ANNOUNCE_HUNGRY = "Hm." }\n')
        self.assert_refused("must end by returning a table", "speech", "brave_bea")
        write(root / "scripts/speech_brave_bea.lua", "return { DESCRIBE = nil + 1 }\n")
        self.assert_refused("speech_brave_bea.lua:1", "speech", "brave_bea")

    def test_missing_needs_the_game(self) -> None:
        """Check that --missing without --game-dir is refused, since only the game has Wilson's lines."""
        self.new()
        self.assert_refused("--missing needs --game-dir", "speech", "brave_bea", "--missing")

    def test_add_ons_declare_the_lines_they_say(self) -> None:
        """Each add-on's addon.json "speech" lists exactly the lines its modmain.lua fills in."""
        said = re.compile(r'ANNOUNCE_[A-Z_]+|DESCRIBE\.\{\{ID\}\}_[A-Z_]+|(?<=, ")\{\{ID\}\}_[A-Z_]+(?=",)')
        for kind in ("item", "perk", "pet"):
            for preset in addons.presets(kind):
                with self.subTest(addon=f"{kind} {preset}"):
                    text = read(addons.preset_folder(kind, preset) / "modmain.lua")
                    found = {
                        key if key.startswith(("ANNOUNCE", "DESCRIBE")) else f"DESCRIBE.{key}"
                        for key in said.findall(text)
                    }
                    self.assertEqual(found, set(addons.manifest(kind, preset).get("speech", [])))


class Robustness(Scratch):
    """Odd but possible states give plain answers, never tracebacks."""

    def test_an_art_only_project_has_no_text_or_items_to_check(self) -> None:
        """Check that a character with no modmain.lua yet has no starter text, add-ons or items to report."""
        root = self.new()
        (root / "modmain.lua").unlink()
        self.assertNotIn("title", nextsteps.placeholders(root))
        self.assertEqual(addons.installed(root), [])
        self.assertEqual(item_art.items(root), [])

    def test_a_missing_item_definition_counts_as_stand_in_art(self) -> None:
        """Check that `dst list` still works when an item's definition file was deleted."""
        root = self.new("brave_bea", "Brave Bea", "--with", "item:trident")
        (root / "scripts/brave_bea_trident_def.lua").unlink()
        self.assertEqual(item_art.art_state(root, "trident"), item_art.STAND_IN)
        self.assert_ok("list")
        self.assertIn("item trident (stand-in art)", self.out)

    def test_own_art_is_found_however_require_is_written(self) -> None:
        """Check that `require "x"`, `require('x')` and `require ( "x" )` all count as using the item art."""
        for text in ('require "bea_item_art"', "require('bea_item_art')", 'require ( "bea_item_art" )'):
            with self.subTest(text=text):
                self.assertTrue(item_art.requires_art(text, "bea"))
        self.assertFalse(item_art.requires_art('require("bea_item_art_old")', "bea"))

    def test_refuses_a_voice_the_game_does_not_have(self) -> None:
        """Check that `--voice` takes only the game's voices, since any other plays no sound."""
        self.new()
        self.assert_refused("isn't one of the game's voices", "set", "brave_bea", "--voice", "wilsn")
        self.assert_refused(
            "isn't one of the game's voices", "new", "bold_bo", "--full-name", "Bo", "--voice", "x"
        )


@unittest.skipUnless((WATNISS / "scripts/watniss_item_art.lua").is_file(), "needs Watniss's own item art")
class ItemArt(Scratch):
    """Tests for the item art check, using a copy of Watniss's own item art."""

    def copy_watniss(self) -> Path:
        """Copy Watniss into the scratch repository, without its large art folders, and return the copy."""
        root = self.repo / "watniss"
        shutil.copytree(WATNISS, root, ignore=shutil.ignore_patterns("exported", "bigportraits", "concept"))
        return root

    def bindings(self, root: Path) -> Path:
        """Return the path of the character's item art bindings file."""
        return root / "scripts/watniss_item_art.lua"

    def test_watniss_uses_her_own_art_without_problems(self) -> None:
        """Check that Watniss's item art has no problems and the bow is using its own art."""
        root = self.copy_watniss()
        self.assertEqual(item_art.problems(root), [])
        self.assertEqual(item_art.art_state(root, "bow"), item_art.OWN)

    def test_catches_each_kind_of_typo(self) -> None:
        """Check that a typo in each kind of item art name is reported with a matching message."""
        for wrong, right, says in (
            ('bank = "watniss_bow"', 'bank = "watniss_bwo"', "bank 'watniss_bwo' has no animations"),
            ('build = "watniss_bow"', 'build = "watniss_bwo"', "build 'watniss_bwo' isn't a build"),
            (
                'swap_symbol = "swap_watniss_bow"',
                'swap_symbol = "swap_watniss_bwo"',
                "isn't in build 'watniss_bow'",
            ),
            (
                'anim = "flight"',
                'anim = "flyght"',
                "anim 'flyght' isn't an animation in bank 'watniss_arrow'",
            ),
            ('image = "watniss_quiver"', 'image = "watniss_quivr"', "image 'watniss_quivr.tex' isn't in"),
            ('"anim/watniss_quiver.zip"', '"anim/watniss_quivr.zip"', "no file anim/watniss_quivr.zip"),
            ('    anim = "idle",\n', "", "has no anim (the stand-in art has)"),
        ):
            with self.subTest(says=says):
                root = self.copy_watniss()
                text = read(self.bindings(root)).replace("\r\n", "\n")
                self.assertIn(wrong, text)
                write(self.bindings(root), text.replace(wrong, right, 1))
                found = item_art.problems(root)
                self.assertTrue(any(says in problem for problem in found), found)
                shutil.rmtree(root)

    def test_the_games_own_names_are_not_checked(self) -> None:
        """Check that names that belong to the game (such as its UI bank) are not reported as problems."""
        root = self.copy_watniss()
        text = read(self.bindings(root))
        write(self.bindings(root), text.replace('ui_bank = "ui_icepack_2x3"', 'ui_bank = "some_game_bank"'))
        self.assertEqual(item_art.problems(root), [])

    def test_rename_renames_the_names_inside_item_rigs(self) -> None:
        """Check that a rig's anim.bin gets the new bank and symbol names, so the renamed item still plays."""
        data = (WATNISS / "tools/items/watniss_bow/anim.bin").read_bytes()
        renamed = anim_rename.renamed_anim(data, lambda name: name.replace("watniss", "wattie"))
        names = anim_rename.name_table(anim_rename.walked(anim_rename.Patcher(renamed, {})))
        self.assertIn("wattie_bow", names.values())
        self.assertFalse([name for name in names.values() if "watniss" in name])
        self.assertEqual({bank for _, bank in item_art.animations(renamed)}, {kleihash("wattie_bow")})

    def test_states_and_the_next_step(self) -> None:
        """Check the art state of an item (own, ready, stand-in) and the next step suggested for each."""
        root = self.copy_watniss()
        definition = root / "scripts/watniss_bow_def.lua"
        write(definition, read(definition).replace('require("watniss_item_art")', "nil"))
        self.assertEqual(item_art.art_state(root, "bow"), item_art.READY)
        self.assertIn("add item watniss bow", " ".join(nextsteps.item_art_steps(root)))
        shutil.rmtree(root / "tools/items/watniss_bow")
        self.assertEqual(item_art.art_state(root, "bow"), item_art.STAND_IN)
        self.assertIn("draw the bow's own art", " ".join(nextsteps.item_art_steps(root)))


if __name__ == "__main__":
    unittest.main()
