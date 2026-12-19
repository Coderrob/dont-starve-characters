#!/usr/bin/env bash
#
# tests/install_test.sh: positive and negative tests for install.sh.
#
# Every test builds its own fake repository and fake game install in a temporary folder and
# runs install.sh against them. The testing hooks in install.sh point Steam detection, the
# drive search and the questions at the fake files, so the real game is never touched.
#
# Run:  bash tests/install_test.sh            (all tests)
#       bash tests/install_test.sh reinstall  (only tests whose name contains "reinstall")

set -uo pipefail

readonly REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
readonly WORK="$(mktemp -d "${TMPDIR:-/tmp}/install-test.XXXXXX")"
trap 'rm -rf "$WORK"' EXIT

# ============================================================================ fixtures

# new_dir
#   Prints a new empty folder for one test.
new_dir() { mktemp -d "$WORK/t.XXXXXX"; }

# make_character DIR NAME
#   Makes a small but complete character mod in DIR, plus mod-making files that must not be
#   installed (tools/, README.md, a concept image) and a copy of install.sh.
make_character() {
    mkdir -p "$1/anim" "$1/images" "$1/scripts/prefabs" "$1/tools"
    printf 'name = "Test %s"\napi_version = 10\nicon_atlas = "modicon.xml"\nicon = "modicon.tex"\n' "$2" >"$1/modinfo.lua"
    printf 'Assets = {\n    Asset("ANIM", "anim/%s.zip"),\n    Asset("ATLAS", "images/%s.xml"),\n}\n' "$2" "$2" >"$1/modmain.lua"
    printf 'zip for %s\n' "$2" >"$1/anim/$2.zip"
    printf '<Atlas/>\n' >"$1/images/$2.xml"
    printf 'icon\n' | tee "$1/modicon.xml" >"$1/modicon.tex"
    printf 'return {}\n' >"$1/scripts/prefabs/$2.lua"
    printf 'print("dev")\n' >"$1/tools/dev.py"
    printf '{"id":"%s"}\n' "$2" >"$1/character.json"
    printf '# readme\n' >"$1/README.md"
    printf 'art\n' >"$1/${2}_concept.png"
    cp "$REPO/install.sh" "$1/install.sh"
}

# new_repo NAME...
#   Prints a new fake repository holding install.sh and the named characters.
new_repo() {
    local repo name
    repo="$(new_dir)/repo"
    mkdir -p "$repo" && cp "$REPO/install.sh" "$repo/install.sh"
    for name in "$@"; do make_character "$repo/$name" "$name"; done
    printf '%s\n' "$repo"
}

# make_game DIR
#   Makes a fake Don't Starve Together install (Windows layout) in DIR.
make_game() {
    mkdir -p "$1/bin64" "$1/mods"
    : >"$1/bin64/dontstarve_steam_x64.exe"
    : >"$1/mods/dedicated_server_mods_setup.lua"
}

# new_game
#   Prints a new fake game folder (its name has spaces and an apostrophe, like the real one).
new_game() {
    local game
    game="$(new_dir)/Don't Starve Together"
    make_game "$game"
    printf '%s\n' "$game"
}

# windows_form PATH
#   Prints PATH the way Windows writes it, where that can be done; else PATH.
windows_form() { command -v cygpath >/dev/null 2>&1 && cygpath -w "$1" || printf '%s\n' "$1"; }

# make_steam STEAM LIBRARY INSTALLDIR
#   Makes a fake Steam folder whose library list points at LIBRARY, with an install record
#   naming INSTALLDIR (no record if INSTALLDIR is "-"). Also lists an app size entry, like
#   the real file.
make_steam() {
    local escaped
    mkdir -p "$1/steamapps" "$2/steamapps/common"
    escaped="$(windows_form "$2" | sed 's/\\/\\\\/g')"
    printf '"libraryfolders"\n{\n\t"0"\n\t{\n\t\t"path"\t\t"%s"\n\t\t"apps"\n\t\t{\n\t\t\t"322330"\t\t"123456"\n\t\t}\n\t}\n}\n' "$escaped" \
        >"$1/steamapps/libraryfolders.vdf"
    [ "$3" = - ] || printf '"AppState"\n{\n\t"appid"\t\t"322330"\n\t"installdir"\t\t"%s"\n}\n' "$3" \
        >"$2/steamapps/appmanifest_322330.acf"
}

# answers LINE...
#   Prints a new file of answers to the script's questions, one per line.
answers() {
    local file
    file="$(new_dir)/answers"
    printf '%s\n' "$@" >"$file"
    printf '%s\n' "$file"
}

# ============================================================================ running the script

# run SCRIPT ANSWERS [ARGS...]
#   Runs an install.sh with an answers file ("none" means no terminal at all). Sets OUT
#   (everything it printed) and CODE (its exit status). Steam and search look in empty
#   folders unless STEAM_ROOTS / SEARCH_ROOTS are set.
run() {
    local script="$1" tty_in="$2"
    shift 2
    [ "$tty_in" = none ] && tty_in="$WORK/no-terminal-here"
    mkdir -p "$WORK/empty" "$WORK/tmp"
    OUT="$(INSTALL_SH_TTY_IN="$tty_in" INSTALL_SH_TTY_OUT="$WORK/tty-out" \
        INSTALL_SH_STEAM_ROOTS="${STEAM_ROOTS:-$WORK/empty}" INSTALL_SH_SEARCH_ROOTS="${SEARCH_ROOTS:-$WORK/empty}" \
        TMPDIR="$WORK/tmp" "$script" "$@" 2>&1 </dev/null)"
    CODE=$?
}

# in_script CODE
#   Runs bash CODE with install.sh's functions loaded (sourced, so main doesn't run).
in_script() {
    local code="$1"
    ( set --; INSTALL_SH_TTY_IN="$WORK/no-terminal-here"; source "$REPO/install.sh"; eval "$code" ) 2>&1
}

# ============================================================================ assertions

# fail_because MESSAGE
#   Explains why a test failed (with the script's output) and fails.
fail_because() {
    printf '      %s\n' "$1" >&2
    printf '%s\n' "${OUT:-}" | sed 's/^/      | /' >&2
    return 1
}

# expect_code N / expect_out TEXT / expect_no_out TEXT
#   Check the exit status and the output of the last run.
expect_code()   { [ "$CODE" = "$1" ] || fail_because "expected exit status $1, got $CODE"; }
expect_out()    { printf '%s\n' "$OUT" | grep -qF -- "$1" || fail_because "expected output to contain: $1"; }
expect_no_out() { ! printf '%s\n' "$OUT" | grep -qF -- "$1" || fail_because "expected output not to contain: $1"; }

# expect_file PATH / expect_no_file PATH
#   Check that PATH exists / doesn't exist.
expect_file()    { [ -e "$1" ] || fail_because "expected $1 to exist"; }
expect_no_file() { [ ! -e "$1" ] || fail_because "expected $1 not to exist"; }

# expect_same FILE_A FILE_B
#   Check that two files have the same contents.
expect_same() { cmp -s "$1" "$2" || fail_because "expected $1 and $2 to match"; }

# expect_equal ACTUAL EXPECTED
#   Check that two strings are equal.
expect_equal() { [ "$1" = "$2" ] || fail_because "expected \"$2\", got \"$1\""; }

# skip MESSAGE
#   Marks a test as skipped (it can't run on this system).
skip() { printf '      skipped: %s\n' "$1" >&2; return 77; }

# ============================================================================ positive tests

test_help_shows_usage_and_exits_zero() {
    run "$(new_repo isla)/install.sh" none --help
    expect_code 0 && expect_out "Usage: ./install.sh"
}

test_installs_only_game_files() {
    local repo game; repo="$(new_repo isla)"; game="$(new_game)"
    run "$repo/install.sh" none --game-dir "$game"
    expect_code 0 && expect_out "Installed isla" \
        && expect_same "$repo/isla/anim/isla.zip" "$game/mods/isla/anim/isla.zip" \
        && expect_file "$game/mods/isla/modinfo.lua" \
        && expect_no_file "$game/mods/isla/tools" && expect_no_file "$game/mods/isla/README.md" \
        && expect_no_file "$game/mods/isla/character.json" \
        && expect_no_file "$game/mods/isla/isla_concept.png" && expect_no_file "$game/mods/isla/install.sh" \
        && expect_no_file "$game/mods/.isla.installing"
}

test_accepts_the_mods_folder_with_trailing_slash() {
    local repo game; repo="$(new_repo isla)"; game="$(new_game)"
    run "$repo/install.sh" none --game-dir "$game/mods/"
    expect_code 0 && expect_file "$game/mods/isla/modinfo.lua"
}

test_accepts_a_windows_style_path() {
    command -v cygpath >/dev/null 2>&1 || { skip "no cygpath (not Windows)"; return; }
    local repo game; repo="$(new_repo isla)"; game="$(new_game)"
    run "$repo/install.sh" none "--game-dir=$(cygpath -w "$game")"
    expect_code 0 && expect_file "$game/mods/isla/modinfo.lua"
}

test_dry_run_changes_nothing() {
    local repo game; repo="$(new_repo isla)"; game="$(new_game)"
    run "$repo/install.sh" none --dry-run --game-dir "$game"
    expect_code 0 && expect_out "(dry run) Would install isla" && expect_out "Dry run: nothing was changed" \
        && expect_no_file "$game/mods/isla"
}

test_reinstall_with_yes_backs_up_and_replaces() {
    local repo game; repo="$(new_repo isla)"; game="$(new_game)"
    run "$repo/install.sh" none --game-dir "$game"
    printf 'old\n' >"$game/mods/isla/old-file.txt"
    run "$repo/install.sh" none --yes --game-dir "$game"
    expect_code 0 && expect_out "Yes (--yes)" && expect_out "Old version backed up to" \
        && expect_no_file "$game/mods/isla/old-file.txt" && expect_no_file "$game/mods/.isla.replacing" \
        && expect_file "$(ls -d "$WORK"/tmp/dst-character-backups/isla-*/old-file.txt | head -n 1)"
}

test_override_backs_up_and_replaces_only_the_selected_mod() {
    local repo game
    repo="$(new_repo isla wes)"; game="$(new_game)"
    run "$repo/install.sh" none --all --game-dir "$game"
    : >"$game/mods/isla/old-file.txt"
    : >"$game/mods/wes/old-file.txt"
    run "$repo/install.sh" none --override --character isla --game-dir "$game"
    expect_code 0 && expect_out "Old version backed up to" && expect_out "Installed: isla" \
        && expect_no_file "$game/mods/isla/old-file.txt" && expect_file "$game/mods/wes/old-file.txt" \
        && expect_file "$(ls -d "$WORK"/tmp/dst-character-backups/isla-*/old-file.txt | head -n 1)"
}

test_override_dry_run_keeps_the_old_version() {
    local repo game; repo="$(new_repo isla)"; game="$(new_game)"
    run "$repo/install.sh" none --game-dir "$game"
    : >"$game/mods/isla/old-file.txt"
    run "$repo/install.sh" none --override --dry-run --game-dir "$game"
    expect_code 0 && expect_out "(after backup)" && expect_file "$game/mods/isla/old-file.txt"
}

test_reinstall_answering_yes_replaces() {
    local repo game; repo="$(new_repo isla)"; game="$(new_game)"
    run "$repo/install.sh" none --game-dir "$game"
    printf 'old\n' >"$game/mods/isla/old-file.txt"
    run "$repo/install.sh" "$(answers y)" --game-dir "$game"
    expect_code 0 && expect_out "Installed: isla" && expect_no_file "$game/mods/isla/old-file.txt"
}

test_reinstall_answering_no_keeps_the_old_version() {
    local repo game; repo="$(new_repo isla)"; game="$(new_game)"
    run "$repo/install.sh" none --game-dir "$game"
    printf 'old\n' >"$game/mods/isla/old-file.txt"
    run "$repo/install.sh" "$(answers n)" --game-dir "$game"
    expect_code 0 && expect_out "Skipped isla: kept the installed version" && expect_file "$game/mods/isla/old-file.txt"
}

test_reinstall_without_terminal_skips_safely_and_says_why() {
    local repo game; repo="$(new_repo isla)"; game="$(new_game)"
    run "$repo/install.sh" none --game-dir "$game"
    printf 'old\n' >"$game/mods/isla/old-file.txt"
    run "$repo/install.sh" none --game-dir "$game"
    expect_code 0 && expect_out "there is no terminal to ask on. Use --override" && expect_out "Skipped: isla" \
        && expect_file "$game/mods/isla/old-file.txt"
}

test_character_folder_script_installs_only_its_character() {
    local repo game; repo="$(new_repo isla wes)"; game="$(new_game)"
    run "$repo/isla/install.sh" none --game-dir "$game"
    expect_code 0 && expect_out "(character mode)" && expect_file "$game/mods/isla" && expect_no_file "$game/mods/wes"
}

test_character_folder_works_on_its_own() {
    local repo game loose; repo="$(new_repo isla)"; game="$(new_game)"; loose="$(new_dir)/isla"
    cp -R "$repo/isla" "$loose"
    run "$loose/install.sh" none --game-dir "$game"
    expect_code 0 && expect_file "$game/mods/isla/modinfo.lua"
}

test_character_option_installs_named_ones_once() {
    local repo game; repo="$(new_repo isla wes wolf)"; game="$(new_game)"
    run "$repo/install.sh" none --game-dir "$game" --character isla --character isla/ --character=wolf
    expect_code 0 && expect_out "Installed: isla, wolf" && expect_no_file "$game/mods/wes"
}

test_all_installs_every_character() {
    local repo game; repo="$(new_repo isla wes)"; game="$(new_game)"
    run "$repo/install.sh" "$(answers)" --all --game-dir "$game"
    expect_code 0 && expect_file "$game/mods/isla" && expect_file "$game/mods/wes"
}

test_picking_characters_by_number() {
    local repo game; repo="$(new_repo isla wes)"; game="$(new_game)"
    run "$repo/install.sh" "$(answers 2)" --game-dir "$game"
    expect_code 0 && expect_file "$game/mods/wes" && expect_no_file "$game/mods/isla"
}

test_a_bad_pick_is_asked_again() {
    local repo game; repo="$(new_repo isla wes)"; game="$(new_game)"
    run "$repo/install.sh" "$(answers 9 x 1)" --game-dir "$game"
    expect_code 0 && expect_out '"9" isn'"'"'t a list of numbers' && expect_file "$game/mods/isla" && expect_no_file "$game/mods/wes"
}

test_macos_layout() {
    local repo game; repo="$(new_repo isla)"; game="$(new_dir)/Don't Starve Together"
    mkdir -p "$game/dontstarve_steam.app/Contents/mods"
    : >"$game/dontstarve_steam.app/Contents/mods/dedicated_server_mods_setup.lua"
    run "$repo/install.sh" none --game-dir "$game"
    expect_code 0 && expect_file "$game/dontstarve_steam.app/Contents/mods/isla/modinfo.lua"
}

test_unverified_game_used_when_person_says_yes() {
    local repo game; repo="$(new_repo isla)"; game="$(new_dir)/ds"
    mkdir -p "$game/bin" "$game/mods" && : >"$game/bin/dontstarve_steam.exe"
    run "$repo/install.sh" "$(answers y)" --game-dir "$game"
    expect_code 0 && expect_out "can't tell whether it is Don't Starve Together" && expect_file "$game/mods/isla"
}

test_half_finished_copy_from_earlier_run_is_removed() {
    local repo game; repo="$(new_repo isla)"; game="$(new_game)"
    mkdir -p "$game/mods/.isla.installing" && : >"$game/mods/.isla.installing/junk"
    run "$repo/install.sh" none --game-dir "$game"
    expect_code 0 && expect_out "Removing a half-finished copy" && expect_no_file "$game/mods/.isla.installing" \
        && expect_file "$game/mods/isla/modinfo.lua"
}

test_interrupted_replace_puts_old_version_back_first() {
    local repo game; repo="$(new_repo isla)"; game="$(new_game)"
    run "$repo/install.sh" none --game-dir "$game"
    mv "$game/mods/isla" "$game/mods/.isla.replacing"
    run "$repo/install.sh" "$(answers n)" --game-dir "$game"
    expect_code 0 && expect_out "Putting the old version back first" && expect_file "$game/mods/isla/modinfo.lua" \
        && expect_no_file "$game/mods/.isla.replacing"
}

test_interrupted_replace_leftover_is_removed() {
    local repo game; repo="$(new_repo isla)"; game="$(new_game)"
    run "$repo/install.sh" none --game-dir "$game"
    cp -R "$game/mods/isla" "$game/mods/.isla.replacing"
    run "$repo/install.sh" "$(answers n)" --game-dir "$game"
    expect_code 0 && expect_out "Removing an old version left from an interrupted run" && expect_no_file "$game/mods/.isla.replacing"
}

test_running_from_the_installed_copy_is_skipped() {
    local repo game; repo="$(new_repo isla)"; game="$(new_game)"
    cp -R "$repo/isla" "$game/mods/isla"
    run "$game/mods/isla/install.sh" none --game-dir "$game"
    expect_code 0 && expect_out "this copy is already the installed one" && expect_file "$game/mods/isla/install.sh"
}

test_finds_the_game_through_steam_library_list() {
    local repo root; repo="$(new_repo isla)"; root="$(new_dir)"
    make_steam "$root/Steam" "$root/Library" "Don't Starve Together"
    make_game "$root/Library/steamapps/common/Don't Starve Together"
    STEAM_ROOTS="$root/Steam" run "$repo/install.sh" none
    expect_code 0 && expect_out "Steam found: $root/Steam" && expect_out "Checking library:" \
        && expect_file "$root/Library/steamapps/common/Don't Starve Together/mods/isla"
}

test_finds_the_game_without_an_install_record() {
    local repo root; repo="$(new_repo isla)"; root="$(new_dir)"
    make_steam "$root/Steam" "$root/Library" -
    make_game "$root/Library/steamapps/common/Renamed Game Folder"
    STEAM_ROOTS="$root/Steam" run "$repo/install.sh" none
    expect_code 0 && expect_file "$root/Library/steamapps/common/Renamed Game Folder/mods/isla"
}

test_install_record_naming_a_missing_folder_falls_back_to_looking() {
    local repo root; repo="$(new_repo isla)"; root="$(new_dir)"
    make_steam "$root/Steam" "$root/Library" "Gone"
    make_game "$root/Library/steamapps/common/Moved Here"
    STEAM_ROOTS="$root/Steam" run "$repo/install.sh" none
    expect_code 0 && expect_out 'names the folder "Gone", but it isn' && expect_file "$root/Library/steamapps/common/Moved Here/mods/isla"
}

test_two_games_found_asks_which_one() {
    local repo root; repo="$(new_repo isla)"; root="$(new_dir)"
    make_steam "$root/SteamA" "$root/LibA" "Game"; make_game "$root/LibA/steamapps/common/Game"
    make_steam "$root/SteamB" "$root/LibB" "Game"; make_game "$root/LibB/steamapps/common/Game"
    STEAM_ROOTS="$(printf '%s\n%s' "$root/SteamA" "$root/SteamB")" run "$repo/install.sh" "$(answers 2)"
    expect_code 0 && expect_out "Found 2 copies of the game" && expect_file "$root/LibB/steamapps/common/Game/mods/isla" \
        && expect_no_file "$root/LibA/steamapps/common/Game/mods/isla"
}

test_search_finds_the_game_and_asks_to_confirm() {
    local repo root; repo="$(new_repo isla)"; root="$(new_dir)"
    make_game "$root/Games/Don't Starve Together"
    SEARCH_ROOTS="$root" run "$repo/install.sh" "$(answers y)"
    expect_code 0 && expect_out "Searching $root" && expect_file "$root/Games/Don't Starve Together/mods/isla"
}

test_search_declined_then_path_typed() {
    local repo root game; repo="$(new_repo isla)"; root="$(new_dir)"; game="$(new_game)"
    make_game "$root/Other/Don't Starve Together"
    SEARCH_ROOTS="$root" run "$repo/install.sh" "$(answers n "$game")"
    expect_code 0 && expect_out "Please tell me where" && expect_file "$game/mods/isla" \
        && expect_no_file "$root/Other/Don't Starve Together/mods/isla"
}

test_typed_path_is_asked_again_until_it_works() {
    local repo game; repo="$(new_repo isla)"; game="$(new_game)"
    run "$repo/install.sh" "$(answers "$WORK/nope" "$game")" --no-search
    expect_code 0 && expect_out "Not searching the drives (--no-search)" && expect_out "that folder doesn't exist" \
        && expect_out "Please try again" && expect_file "$game/mods/isla"
}

test_verbose_and_log_file_record_every_step() {
    local repo game log; repo="$(new_repo isla)"; game="$(new_game)"; log="$(new_dir)/install.log"
    run "$repo/install.sh" none --verbose --log-file "$log" --game-dir "$game"
    expect_code 0 && expect_out "· [run] Settings:" && expect_out "files match" \
        && grep -q "start \[run\] install.sh" "$log" && grep -q "debug \[install\] Checked the copy of isla" "$log" \
        || fail_because "log file is missing entries"
}

test_full_copies_mod_making_files_too() {
    local repo game; repo="$(new_repo isla)"; game="$(new_game)"
    run "$repo/install.sh" none --full --game-dir "$game"
    expect_code 0 && expect_file "$game/mods/isla/tools/dev.py" && expect_file "$game/mods/isla/README.md" \
        && expect_file "$game/mods/isla/character.json"
}

# ============================================================================ negative tests

test_unknown_option_is_rejected() {
    run "$(new_repo isla)/install.sh" none --bogus
    expect_code 2 && expect_out "Unknown option: --bogus" && expect_out "--help"
}

test_option_without_value_is_rejected() {
    run "$(new_repo isla)/install.sh" none --game-dir --yes
    expect_code 2 && expect_out "--game-dir needs a value" || return 1
    run "$(new_repo isla)/install.sh" none --character
    expect_code 2 && expect_out "--character needs a value"
}

test_empty_value_is_rejected() {
    run "$(new_repo isla)/install.sh" none --game-dir ""
    expect_code 2 && expect_out "--game-dir was given an empty value"
}

test_repeated_game_dir_is_rejected() {
    run "$(new_repo isla)/install.sh" none --game-dir a --game-dir=b
    expect_code 2 && expect_out "Give --game-dir only once"
}

test_all_with_character_is_rejected() {
    run "$(new_repo isla)/install.sh" none --all --character isla
    expect_code 2 && expect_out "Use either --all or --character, not both"
}

test_unknown_character_is_rejected_with_choices() {
    run "$(new_repo isla wes)/install.sh" none --character nobody --game-dir "$(new_game)"
    expect_code 1 && expect_out "There is no character named 'nobody'" && expect_out "Use one of: isla, wes"
}

test_character_path_outside_repository_is_rejected() {
    run "$(new_repo isla)/install.sh" none --character ../isla --game-dir "$(new_game)"
    expect_code 1 && expect_out "There is no character named '../isla'"
}

test_character_folder_script_refuses_other_characters() {
    local repo; repo="$(new_repo isla wes)"
    run "$repo/isla/install.sh" none --character wes --game-dir "$(new_game)"
    expect_code 1 && expect_out "Use one of: isla"
}

test_missing_game_folder_is_explained() {
    run "$(new_repo isla)/install.sh" none --game-dir "$WORK/nowhere"
    expect_code 1 && expect_out "that folder doesn't exist" && expect_out "How to fix:"
}

test_game_folder_that_is_a_file_is_explained() {
    local file; file="$(new_dir)/file"; : >"$file"
    run "$(new_repo isla)/install.sh" none --game-dir "$file"
    expect_code 1 && expect_out "it's a file, not a folder"
}

test_folder_without_game_program_is_explained() {
    local dir; dir="$(new_dir)"; mkdir -p "$dir/mods"
    run "$(new_repo isla)/install.sh" none --game-dir "$dir"
    expect_code 1 && expect_out "no game program in it"
}

test_game_without_mods_folder_is_explained() {
    local dir; dir="$(new_dir)"; mkdir -p "$dir/bin64" && : >"$dir/bin64/dontstarve_steam_x64.exe"
    run "$(new_repo isla)/install.sh" none --game-dir "$dir"
    expect_code 1 && expect_out "has the game program but no mods folder"
}

test_override_does_not_approve_unverified_game() {
    local repo game; repo="$(new_repo isla)"; game="$(new_dir)/ds"
    mkdir -p "$game/bin" "$game/mods" && : >"$game/bin/dontstarve_steam.exe"
    run "$repo/install.sh" none --override --game-dir "$game"
    expect_code 1 && expect_out "isn't confirmed to be Don't Starve Together" && expect_no_file "$game/mods/isla"
}

test_unverified_game_refused_when_person_says_no() {
    local repo game; repo="$(new_repo isla)"; game="$(new_dir)/ds"
    mkdir -p "$game/bin" "$game/mods" && : >"$game/bin/dontstarve_steam.exe"
    run "$repo/install.sh" "$(answers n)" --game-dir "$game"
    expect_code 1 && expect_no_file "$game/mods/isla"
}

test_unwritable_mods_folder_is_explained() {
    local repo game; repo="$(new_repo isla)"; game="$(new_game)"
    chmod a-w "$game/mods"
    [ -w "$game/mods" ] && { chmod u+w "$game/mods"; skip "this system ignores folder permissions"; return; }
    run "$repo/install.sh" none --game-dir "$game"
    chmod u+w "$game/mods"
    expect_code 1 && expect_out "Can't write to the mods folder"
}

test_missing_asset_stops_before_copying() {
    local repo game; repo="$(new_repo isla)"; game="$(new_game)"
    rm "$repo/isla/anim/isla.zip"
    run "$repo/install.sh" none --game-dir "$game"
    expect_code 1 && expect_out "missing file anim/isla.zip (the mod asks for it)" && expect_out "Not installing anything" \
        && expect_no_file "$game/mods/isla"
}

test_missing_modinfo_setting_is_reported() {
    local repo; repo="$(new_repo isla)"
    sed -i.bak '/api_version/d' "$repo/isla/modinfo.lua"
    run "$repo/install.sh" none --game-dir "$(new_game)"
    expect_code 1 && expect_out "modinfo.lua has no api_version setting"
}

test_asset_path_leaving_the_mod_is_reported() {
    local repo; repo="$(new_repo isla)"
    printf 'Assets = { Asset("IMAGE", "../outside.tex") }\n' >>"$repo/isla/modmain.lua"
    run "$repo/install.sh" none --game-dir "$(new_game)"
    expect_code 1 && expect_out "asset path leaves the mod folder: ../outside.tex"
}

test_file_in_the_way_blocks_and_is_left_alone() {
    local repo game; repo="$(new_repo isla)"; game="$(new_game)"
    printf 'keep me\n' >"$game/mods/isla"
    run "$repo/install.sh" none --game-dir "$game"
    expect_code 1 && expect_out "is a file, not a folder" && expect_out "Blocked: isla" && expect_equal "$(cat "$game/mods/isla")" "keep me"
}

test_non_mod_folder_in_the_way_blocks_and_is_left_alone() {
    local repo game; repo="$(new_repo isla)"; game="$(new_game)"
    mkdir -p "$game/mods/isla" && : >"$game/mods/isla/precious.txt"
    run "$repo/install.sh" none --override --game-dir "$game"
    expect_code 1 && expect_out "isn't a mod" && expect_file "$game/mods/isla/precious.txt"
}

test_one_blocked_character_does_not_stop_the_others() {
    local repo game; repo="$(new_repo isla wes)"; game="$(new_game)"
    : >"$game/mods/wes"
    run "$repo/install.sh" none --all --game-dir "$game"
    expect_code 1 && expect_out "Installed: isla" && expect_out "Blocked: wes" && expect_file "$game/mods/isla/modinfo.lua"
}

test_repository_without_characters_is_explained() {
    run "$(new_repo)/install.sh" none --game-dir "$(new_game)"
    expect_code 1 && expect_out "No character folders found"
}

test_unwritable_log_file_is_rejected() {
    run "$(new_repo isla)/install.sh" none --log-file "$WORK/no/such/folder/log.txt" --game-dir "$(new_game)"
    expect_code 2 && expect_out "Can't write the log file"
}

test_empty_typed_path_quits_cleanly() {
    run "$(new_repo isla)/install.sh" "$(answers "")" --no-search
    expect_code 1 && expect_out "No game folder given, so nothing was installed"
}

test_nothing_found_without_terminal_is_explained() {
    run "$(new_repo isla)/install.sh" none
    expect_code 1 && expect_out "no terminal to ask on" && expect_out "Couldn't find Don't Starve Together"
}

test_two_games_with_yes_asks_for_game_dir() {
    local repo root; repo="$(new_repo isla)"; root="$(new_dir)"
    make_steam "$root/SteamA" "$root/LibA" "Game"; make_game "$root/LibA/steamapps/common/Game"
    make_steam "$root/SteamB" "$root/LibB" "Game"; make_game "$root/LibB/steamapps/common/Game"
    STEAM_ROOTS="$(printf '%s\n%s' "$root/SteamA" "$root/SteamB")" run "$repo/install.sh" none --yes --no-search
    expect_code 1 && expect_out "More than one game folder was found" && expect_out "--game-dir PATH"
}

# ============================================================================ tests of single parts

test_part_copy_check_catches_changed_and_missing_files() {
    local repo stage; repo="$(new_repo isla)"; stage="$(new_dir)"
    OUT="$(in_script "tar_copy '$repo/isla' '$stage'; printf changed >'$stage/anim/isla.zip'; rm '$stage/modinfo.lua'; verify_stage '$repo/isla' '$stage' isla; echo status=\$?")"
    expect_out "different anim/isla.zip" && expect_out "missing modinfo.lua" && expect_out "status=1"
}

test_part_library_list_ignores_app_sizes() {
    local root; root="$(new_dir)"
    make_steam "$root/Steam" "$root/Library" -
    OUT="$(in_script "library_paths_in_vdf '$root/Steam/steamapps/libraryfolders.vdf'")"
    expect_equal "$OUT" "$root/Library"
}

test_part_platform_names() {
    OUT="$(in_script 'for k in Darwin "Linux x" "Linux microsoft" MINGW64_NT CYGWIN_NT SunOS; do platform_name "$k" ""; done | tr "\n" " "')"
    expect_equal "$OUT" "mac linux wsl windows windows unknown " || return 1
    OUT="$(in_script 'platform_name Linux "Linux version 5.15 (Microsoft)"')"
    expect_equal "$OUT" "wsl"
}

# ============================================================================ runner

# run_test NAME
#   Runs one test in its own subshell and prints its result. Prints the result word on
#   stdout (pass, fail or skip) for the tally.
run_test() {
    ( "$1" ) >/dev/null
    local status=$?
    [ "$status" = 0 ] && { printf '  ok    %s\n' "$1" >&2; echo pass; return; }
    [ "$status" = 77 ] && { printf '  skip  %s\n' "$1" >&2; echo skip; return; }
    printf '  FAIL  %s\n' "$1" >&2
    echo fail
}

# main [FILTER]
#   Runs every test whose name contains FILTER, then prints the totals. Fails if any failed.
main() {
    local results
    printf 'install.sh tests (%s)\n' "$REPO/install.sh" >&2
    results="$(declare -F | awk '{ print $3 }' | grep '^test_' | grep -F -- "${1:-}" | while IFS= read -r t; do run_test "$t"; done)"
    printf '\n%s passed, %s failed, %s skipped\n' "$(grep -c pass <<<"$results")" "$(grep -c fail <<<"$results")" "$(grep -c skip <<<"$results")" >&2
    ! grep -q fail <<<"$results"
}

main "$@"
