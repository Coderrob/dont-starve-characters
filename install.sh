#!/usr/bin/env bash
#
# install.sh: install the character mods in this repository into Don't Starve Together.
#
# The same file works in two places:
#   - At the top of the repository, it installs any of the characters in it.
#   - Inside one character's folder (next to its modinfo.lua), it installs only that
#     character, so a character folder can be shared and installed on its own.
#
# Finding the game, in order (the first strategy that works wins):
#   1. --game-dir PATH, if you give one.
#   2. Default places: find Steam (Windows registry, then Steam's usual folders), read Steam's
#      own list of game libraries, and use the game's install record (appmanifest_322330.acf)
#      to get its real folder.
#   3. Search the drives, and ask you to confirm what it finds.
#   4. Ask you to type the path.
# Every folder is checked to really be Don't Starve Together before anything is copied.
#
# Works in Git Bash or Cygwin on Windows, WSL, Linux and macOS (bash 3.2 or newer).
# Run ./install.sh --help for options.
#
# How the code is written:
#   - Settings are worked out once, from the command line, into read-only values.
#   - Functions take their inputs as arguments (or lines on stdin), print their results on
#     stdout, and report success through their exit status. Messages for people go to stderr.
#   - Every function makes at most two decisions (cyclomatic complexity under 4).
#   - No "set -e": failures are checked where they matter, so a "no" from a yes/no check never
#     ends the script by accident. A die() inside $(...) only ends that subshell, so its
#     caller always checks the status.

set -uo pipefail

# ============================================================================ output

# ansi CODE
#   Prints the terminal escape for CODE when stderr is a terminal, else nothing.
ansi() {
    [ -t 2 ] && printf '\033[%sm' "$1"
    return 0
}

# log_info TEXT... / log_step TEXT... / log_ok TEXT... / log_warn TEXT...
#   Print a message for the person running the script (on stderr).
log_info() { printf '  %s\n' "$*" >&2; }
log_step() { printf '\n%s==> %s%s\n' "$BOLD" "$*" "$RESET" >&2; }
log_ok()   { printf '  %s✓%s %s\n' "$GREEN" "$RESET" "$*" >&2; }
log_warn() { printf '  %s!%s %s\n' "$YELLOW" "$RESET" "$*" >&2; }

# die TEXT...
#   Prints an error and exits (inside $(...) this exits only that subshell).
die() {
    printf '%sError:%s %s\n' "$RED" "$RESET" "$*" >&2
    exit 1
}

# usage
#   Prints the help text.
usage() {
    cat <<EOF
Usage: ./install.sh [options]

Copies the character mods in this repository into Don't Starve Together's mods folder.

Options:
  --character NAME   Install only this character folder (can be given more than once).
  --all              Install every character without asking.
  --game-dir PATH    Use this game folder instead of looking for one.
  --no-search        Don't search the drives if the game isn't in a default place.
  --full             Also copy the mod-making files (tools/, exported/, README, concept art).
  --dry-run          Show what would happen, but change nothing.
  -y, --yes          Answer yes to questions (it never guesses a path).
  -h, --help         Show this help.
EOF
}

# ============================================================================ small stream helpers

# map_lines COMMAND [ARGS...]
#   Runs COMMAND ARGS... LINE once for every line on stdin.
map_lines() {
    local line
    while IFS= read -r line; do "$@" "$line"; done
}

# non_empty_lines
#   Copies stdin to stdout without its empty lines.
non_empty_lines() { awk 'NF'; }

# unique_paths
#   Copies path lines from stdin, dropping repeats. Case is ignored, because Windows and
#   macOS folders don't care about it (C:\Program Files and c:\program files are the same).
unique_paths() { awk '!seen[tolower($0)]++'; }

# unique_by_last_field
#   Copies tab-separated lines from stdin, dropping repeats of the same last field (ignoring case).
unique_by_last_field() { awk -F'\t' '!seen[tolower($NF)]++'; }

# count_lines TEXT
#   Prints how many lines TEXT has (0 for empty text).
count_lines() {
    [ -z "$1" ] && echo 0 && return 0
    printf '%s\n' "$1" | wc -l | tr -d ' '
}

# line_at NUMBER TEXT
#   Prints line NUMBER of TEXT.
line_at() { printf '%s\n' "$2" | sed -n "${1}p"; }

# list_numbered TEXT
#   Shows the lines of TEXT as a numbered list (on stderr).
list_numbered() { printf '%s\n' "$1" | awk '{ printf "    %d) %s\n", NR, $0 }' >&2; }

# first_success COMMAND...
#   Runs each COMMAND in turn until one succeeds. Fails if none does.
first_success() {
    local command
    for command in "$@"; do "$command" && return 0; done
    return 1
}

# ============================================================================ command line

# flag_enabled PATTERN ARGS...
#   Succeeds if one of ARGS is exactly a flag matched by the regex PATTERN (like "-y|--yes").
flag_enabled() { printf '%s\n' "${@:2}" | grep -qxE -- "$1"; }

# flag_value PATTERN ARGS...
#   Prints 1 if the flag is given, else 0.
flag_value() { flag_enabled "$@" && echo 1 || echo 0; }

# option_values NAME ARGS...
#   Prints every value given for option NAME, as "NAME value" or "NAME=value", one per line.
option_values() {
    printf '%s\n' "${@:2}" | awk -v name="$1" '
        take { print; take = 0; next }
        $0 == name { take = 1; next }
        index($0, name "=") == 1 { print substr($0, length(name) + 2) }'
}

# first_unknown_option ARGS...
#   Prints the first argument that isn't a known option or an option's value.
first_unknown_option() {
    printf '%s\n' "$@" | awk '
        skip { skip = 0; next }
        /^--(character|game-dir)$/ { skip = 1; next }
        /^--(character|game-dir)=/ { next }
        /^(--all|--no-search|--full|--dry-run|-y|--yes|-h|--help)$/ { next }
        { print; exit }'
}

# ============================================================================ prompts

# tty_flag
#   Prints 1 if there is a terminal to ask questions on, else 0.
tty_flag() { { : </dev/tty; } 2>/dev/null && echo 1 || echo 0; }

# ask QUESTION
#   Asks QUESTION on the terminal and prints the answer.
ask() {
    [ "$HAVE_TTY" = 1 ] || die "I need to ask: \"$1\", but there is no terminal. Run with --game-dir PATH."
    printf '  %s ' "$1" >/dev/tty
    local reply=""
    IFS= read -r reply </dev/tty
    printf '%s\n' "$reply"
}

# is_yes ANSWER
#   Succeeds if ANSWER means yes.
is_yes() { [[ $1 =~ ^[yY]([eE][sS])?$ ]]; }

# ask_yes_no QUESTION
#   Succeeds if the person answers yes (or --yes was given).
ask_yes_no() {
    [ "$ASSUME_YES" = 1 ] && return 0
    is_yes "$(ask "$1 [y/N]")"
}

# is_number_in_range TEXT MAX
#   Succeeds if TEXT is a whole number from 1 to MAX.
is_number_in_range() {
    [[ $1 =~ ^[0-9]+$ ]] && [ "$1" -ge 1 ] && [ "$1" -le "$2" ]
}

# answer_is_final ANSWER MAX
#   Succeeds if ANSWER is empty (skip) or a number from 1 to MAX.
answer_is_final() { [ -z "$1" ] || is_number_in_range "$1" "$2"; }

# ask_number MAX
#   Asks for a number from 1 to MAX until one is given. Prints it, or nothing to skip.
ask_number() {
    local reply
    while reply="$(ask "Which one? (1-$1, or Enter to skip)")"; do
        answer_is_final "$reply" "$1" && { printf '%s\n' "$reply"; return 0; }
        log_info "Please type a number from 1 to $1."
    done
    return 1
}

# require_interactive MESSAGE
#   Dies with MESSAGE when questions can't be asked (no terminal, or --yes).
require_interactive() {
    [ "$HAVE_TTY" = 1 ] && [ "$ASSUME_YES" = 0 ] && return 0
    die "$1"
}

# ============================================================================ platform and paths

# platform_name KERNEL PROC_VERSION
#   Prints windows, wsl, linux, mac or unknown.
platform_name() {
    printf '%s %s\n' "$1" "$2" | sed -E \
        -e 's/^Darwin.*/mac/' \
        -e 's/^Linux.*[Mm]icrosoft.*/wsl/' \
        -e 's/^Linux.*/linux/' \
        -e 's/^(MINGW|MSYS|CYGWIN).*/windows/' \
        -e '/^(mac|wsl|linux|windows)$/!s/.*/unknown/'
}

# for_platform NAME [ARGS...]
#   Runs the version of NAME for this platform: NAME_windows, NAME_wsl, NAME_linux, ...
for_platform() { "${1}_${PLATFORM}" "${@:2}"; }

# is_windows_path PATH
#   Succeeds if PATH is written the Windows way, like C:\Games or c:/games.
is_windows_path() { [[ $1 =~ ^[A-Za-z]:([\\/]|$) ]]; }

# convert_path_<platform> PATH
#   Prints a Windows-style PATH the way this shell writes it.
convert_path_windows() { cygpath -u "$1"; }
convert_path_wsl()     { wslpath -u "$1"; }
convert_path_linux()   { printf '%s\n' "$1"; }
convert_path_mac()     { printf '%s\n' "$1"; }
convert_path_unknown() { printf '%s\n' "$1"; }

# to_shell_path PATH
#   Prints PATH in a form this shell can use (Windows paths are converted).
to_shell_path() {
    if is_windows_path "$1"; then for_platform convert_path "$1"; else printf '%s\n' "$1"; fi
}

# normalize_path PATH
#   Prints PATH with ~ expanded, converted for this shell, without a trailing slash.
normalize_path() {
    local expanded="${1/#\~/$HOME}"
    to_shell_path "$expanded" | sed -E 's:(.)/+$:\1:'
}

# game_dir_from_mods_path PATH
#   Prints the game folder for PATH, which may be the game folder or its mods folder.
game_dir_from_mods_path() {
    printf '%s\n' "$1" | sed -E -e 's:/dontstarve_steam\.app/Contents/mods$::' -e 's:/mods$::'
}

# ============================================================================ recognising the game

# has_game_program DIR
#   Succeeds if DIR holds a Don't Starve game program (Windows or Linux layout).
has_game_program() {
    local program
    for program in "${GAME_PROGRAMS[@]}"; do [ -e "$1/$program" ] && return 0; done
    return 1
}

# print_if_dir DIR
#   Prints DIR if it is a folder. Succeeds only then.
print_if_dir() { [ -d "$1" ] && printf '%s\n' "$1"; }

# pc_mods_dir_of DIR
#   Prints DIR/mods if DIR has the Windows/Linux game layout.
pc_mods_dir_of() { has_game_program "$1" && print_if_dir "$1/mods"; }

# mods_dir_of DIR
#   Prints the mods folder of the game in DIR (macOS or Windows/Linux layout).
mods_dir_of() { print_if_dir "$1/dontstarve_steam.app/Contents/mods" || pc_mods_dir_of "$1"; }

# is_together MODS_DIR
#   Succeeds if the mods folder belongs to Don't Starve Together, not the single-player game
#   (they share program names; only Together ships this file).
is_together() { [ -f "$1/dedicated_server_mods_setup.lua" ]; }

# is_together_game DIR
#   Succeeds if DIR is a Don't Starve Together game folder.
is_together_game() {
    local mods
    mods="$(mods_dir_of "$1")" && is_together "$mods"
}

# ask_use_unverified DIR
#   Warns that DIR might be the single-player game and asks whether to use it anyway.
ask_use_unverified() {
    log_warn "$1 looks like Don't Starve, but I can't tell whether it is Don't Starve Together"
    log_warn "(its mods folder has no dedicated_server_mods_setup.lua)."
    ask_yes_no "Use it anyway?"
}

# confirm_together KIND DIR MODS_DIR
#   Succeeds if the game is known to be Together: by its files, by Steam's install record
#   (KIND is "steam"), or by the person saying so.
confirm_together() {
    is_together "$3" || [ "$1" = steam ] || ask_use_unverified "$2"
}

# writable_mods_dir MODS_DIR
#   Prints MODS_DIR if this user can write to it; otherwise explains why not and fails.
writable_mods_dir() {
    [ -w "$1" ] && printf '%s\n' "$1" && return 0
    log_warn "I can't write to the mods folder $1. Try running as the owner of that folder."
    return 1
}

# usable_mods_dir KIND DIR
#   Prints the mods folder of DIR if DIR is a Don't Starve Together folder this user can
#   install into. KIND says where DIR came from (steam, found, typed or given).
usable_mods_dir() {
    local mods
    mods="$(mods_dir_of "$2")" || return 1
    confirm_together "$1" "$2" "$mods" || return 1
    writable_mods_dir "$mods"
}

# ============================================================================ strategy: default places

# reg_value KEY NAME
#   Prints a value from the Windows registry, or nothing where there is no registry.
reg_value() {
    command -v reg.exe >/dev/null 2>&1 || return 0
    MSYS2_ARG_CONV_EXCL='*' reg.exe query "$1" /v "$2" 2>/dev/null \
        | tr -d '\r' | sed -n -E 's/.*REG_[A-Z_]+[[:space:]]+//p' | head -n 1
}

# steam_roots_<platform>
#   Prints the places Steam is usually installed on this platform.
steam_roots_windows() {
    {
        reg_value 'HKCU\Software\Valve\Steam' SteamPath
        reg_value 'HKLM\SOFTWARE\WOW6432Node\Valve\Steam' InstallPath
        reg_value 'HKLM\SOFTWARE\Valve\Steam' InstallPath
        printf '%s\n' 'C:\Program Files (x86)\Steam' 'C:\Program Files\Steam'
    } | non_empty_lines | map_lines normalize_path
}
steam_roots_wsl() { steam_roots_windows; }
steam_roots_linux() {
    printf '%s\n' "$HOME/.steam/steam" "$HOME/.steam/root" "$HOME/.local/share/Steam" \
        "$HOME/.var/app/com.valvesoftware.Steam/.local/share/Steam" \
        "$HOME/snap/steam/common/.local/share/Steam"
}
steam_roots_mac() { printf '%s\n' "$HOME/Library/Application Support/Steam"; }
steam_roots_unknown() { return 0; }

# report_steam_root DIR
#   Prints DIR if Steam is installed there, and says whether it was found.
report_steam_root() {
    if [ -d "$1/steamapps" ]; then log_ok "Steam found: $1"; printf '%s\n' "$1"; return 0; fi
    log_info "- no Steam here: $1"
}

# library_paths_in_vdf FILE
#   Prints the library folders listed in Steam's libraryfolders.vdf FILE.
library_paths_in_vdf() {
    [ -f "$1" ] || return 0
    tr -d '\r' <"$1" \
        | sed -n -E 's/^[[:space:]]*"(path|[0-9]+)"[[:space:]]+"(.*)"[[:space:]]*$/\2/p' \
        | sed 's/\\\\/\\/g' | awk '/^(\/|[A-Za-z]:)/' | map_lines normalize_path
}

# libraries_of STEAM_DIR
#   Prints every Steam library folder: STEAM_DIR itself, plus the ones it lists.
libraries_of() {
    printf '%s\n' "$1"
    library_paths_in_vdf "$1/steamapps/libraryfolders.vdf"
    library_paths_in_vdf "$1/config/libraryfolders.vdf"
}

# report_library DIR
#   Prints DIR if it is a working Steam library, and says what it is checking.
report_library() {
    if [ -d "$1/steamapps" ]; then log_info "- checking library: $1"; printf '%s\n' "$1"; return 0; fi
    log_info "- library listed but missing: $1"
}

# manifest_install_dir LIBRARY
#   Prints the game folder named in LIBRARY's install record for Don't Starve Together.
manifest_install_dir() {
    local name
    name="$(sed -n -E 's/^[[:space:]]*"installdir"[[:space:]]+"(.*)"[[:space:]]*$/\1/p' \
        "$1/steamapps/appmanifest_${DST_APPID}.acf" 2>/dev/null | tr -d '\r' | head -n 1)"
    [ -n "$name" ] && print_if_dir "$1/steamapps/common/$name"
}

# tag KIND DIR
#   Prints "KIND<tab>DIR", one candidate game folder.
tag() { printf '%s\t%s\n' "$1" "$2"; }

# together_games_in DIR
#   Prints every Don't Starve Together game folder directly inside DIR (found by its files,
#   not by guessing its name).
together_games_in() {
    local dir
    for dir in "$1"/*/; do is_together_game "${dir%/}" && tag found "${dir%/}"; done
    return 0
}

# games_in_library LIBRARY
#   Prints candidate game folders in a Steam library: the one in Steam's install record, or
#   else any folder that is the game.
games_in_library() {
    local dir
    dir="$(manifest_install_dir "$1")"
    [ -n "$dir" ] && tag steam "$dir" && return 0
    together_games_in "$1/steamapps/common"
}

# default_candidates
#   Prints candidate game folders from Steam's default places and libraries.
default_candidates() {
    for_platform steam_roots | unique_paths | map_lines report_steam_root | map_lines libraries_of \
        | unique_paths | map_lines report_library | map_lines games_in_library \
        | unique_by_last_field
}

# ============================================================================ strategy: search

# existing_dirs DIR...
#   Prints each DIR that exists.
existing_dirs() {
    local dir
    for dir in "$@"; do print_if_dir "$dir"; done
    return 0
}

# search_roots_<platform>
#   Prints where to search for the game on this platform.
search_roots_windows() { existing_dirs /[a-z] /cygdrive/[a-z]; }
search_roots_wsl()     { existing_dirs /mnt/[a-z]; }
search_roots_linux()   { existing_dirs "$HOME" /mnt /media /run/media /opt /games; }
search_roots_mac()     { existing_dirs "$HOME" /Applications /Volumes; }
search_roots_unknown() { return 0; }

# find_markers DIR
#   Prints files under DIR that mark a Don't Starve Together install: Steam install records
#   and the game's dedicated-server mod setup file.
find_markers() {
    log_info "- searching $1"
    find "$1" -maxdepth 7 \
        \( -name 'Windows' -o -name '$Recycle.Bin' -o -name 'System Volume Information' \
           -o -name 'AppData' -o -name 'ProgramData' -o -name 'node_modules' -o -name '.git' \
           -o -path '/proc' -o -path '/sys' \) -prune \
        -o \( -name "appmanifest_${DST_APPID}.acf" -o -name 'dedicated_server_mods_setup.lua' \) \
        -print 2>/dev/null
    return 0
}

# candidates_from_marker FILE
#   Prints the candidate game folder that a marker FILE points to.
candidates_from_marker() {
    case "$1" in
        *.acf) games_in_library "$(dirname "$(dirname "$1")")" ;;
        *) tag found "$(game_dir_from_mods_path "$(dirname "$1")")" ;;
    esac
}

# search_candidates
#   Prints candidate game folders found by searching the drives.
search_candidates() {
    for_platform search_roots | map_lines find_markers | map_lines candidates_from_marker \
        | unique_by_last_field
}

# ============================================================================ choosing a candidate

# keep_if_game KIND_TAB_DIR
#   Prints the candidate line if its folder has the game's layout; says so if not.
keep_if_game() {
    mods_dir_of "${1#*$'\t'}" >/dev/null && printf '%s\n' "$1" && return 0
    log_info "- ${1#*$'\t'} is not a game folder (no game program and mods folder)"
}

# use_candidate KIND_TAB_DIR
#   Prints the mods folder for one candidate line, if it is usable.
use_candidate() { usable_mods_dir "${1%%$'\t'*}" "${1#*$'\t'}"; }

# confirm_candidate SOURCE DIR
#   Succeeds if a lone candidate may be used: default places are trusted, search results
#   are confirmed by the person.
confirm_candidate() {
    [ "$1" = default ] || ask_yes_no "Is $2 the right game folder?"
}

# choose_from_none SOURCE LINES / choose_from_one SOURCE LINES / choose_from_many SOURCE LINES
#   Pick the game from zero, one or several candidates. Print its mods folder.
choose_from_none() { return 1; }
choose_from_one() {
    log_ok "Don't Starve Together found: ${2#*$'\t'}"
    confirm_candidate "$1" "${2#*$'\t'}" || return 1
    use_candidate "$2"
}
choose_from_many() {
    log_info "I found more than one copy of the game:"
    list_numbered "$(printf '%s\n' "$2" | cut -f2)"
    require_interactive "More than one game folder was found. Pick one with --game-dir PATH."
    local pick
    pick="$(ask_number "$(count_lines "$2")")"
    [ -n "$pick" ] || return 1
    use_candidate "$(line_at "$pick" "$2")"
}

# size_class COUNT
#   Prints none, one or many.
size_class() {
    printf '%s\n' "$1" | sed -E -e 's/^0$/none/' -e 's/^1$/one/' -e 's/^[0-9]+$/many/'
}

# choose_candidate SOURCE
#   Reads candidate lines on stdin, keeps the real game folders, and lets the person pick.
#   Prints the chosen mods folder.
choose_candidate() {
    local lines
    lines="$(map_lines keep_if_game)"
    "choose_from_$(size_class "$(count_lines "$lines")")" "$1" "$lines"
}

# ============================================================================ the four strategies

# mods_from_argument
#   Uses --game-dir when given. Prints the mods folder.
mods_from_argument() {
    [ -n "$GAME_DIR_ARG" ] || return 1
    log_step "Checking the game folder you gave"
    usable_mods_dir given "$(game_dir_from_mods_path "$(normalize_path "$GAME_DIR_ARG")")" \
        || die "$GAME_DIR_ARG is not a usable Don't Starve Together folder."
}

# mods_from_defaults
#   Looks in Steam's default places. Prints the mods folder.
mods_from_defaults() {
    log_step "Looking for Steam and the game in their usual places"
    choose_candidate default < <(default_candidates)
}

# mods_from_search
#   Searches the drives (unless --no-search). Prints the mods folder.
mods_from_search() {
    [ "$NO_SEARCH" = 0 ] || return 1
    log_step "Searching the drives for Don't Starve Together (this can take a minute; Ctrl+C stops)"
    choose_candidate search < <(search_candidates)
}

# try_typed_path ANSWER
#   Prints the mods folder for a path the person typed, or explains why it won't work.
try_typed_path() {
    usable_mods_dir typed "$(game_dir_from_mods_path "$(normalize_path "$1")")" && return 0
    log_info "That isn't a Don't Starve Together folder I can install into: $1"
    return 1
}

# require_answer ANSWER
#   Stops the script if the person gave no answer.
require_answer() { [ -n "$1" ] || die "No game folder given, so nothing was installed."; }

# mods_from_prompt
#   Asks the person for the game folder until a usable one is given. Prints the mods folder.
mods_from_prompt() {
    log_step "Please tell me where Don't Starve Together is installed"
    log_info "In Steam: right-click Don't Starve Together > Manage > Browse local files,"
    log_info "then copy the folder path from the window that opens."
    local reply
    while reply="$(ask "Game folder (or Enter to quit):")"; do
        require_answer "$reply"
        try_typed_path "$reply" && return 0
    done
    return 1
}

# locate_mods_folder
#   Finds the game with the four strategies, in order. Prints its mods folder.
locate_mods_folder() {
    local mods
    mods="$(first_success "${GAME_STRATEGIES[@]}")" || die "Couldn't find Don't Starve Together, so nothing was installed."
    log_ok "Mods folder: $mods"
    printf '%s\n' "$mods"
}

# ============================================================================ characters

# is_character_dir DIR
#   Succeeds if DIR is a character mod (it has modinfo.lua and modmain.lua).
is_character_dir() { [ -f "$1/modinfo.lua" ] && [ -f "$1/modmain.lua" ]; }

# install_mode
#   Prints "character" when this script sits inside a character's folder, else "repository".
install_mode() { is_character_dir "$SCRIPT_DIR" && echo character || echo repository; }

# characters_root
#   Prints the folder that holds the character folders: the repository, or (in a character's
#   own folder) the folder around it.
characters_root() { [ "$MODE" = character ] && dirname "$SCRIPT_DIR" || printf '%s\n' "$SCRIPT_DIR"; }

# discover_characters_repository / discover_characters_character
#   Print the characters this script can install: every character folder in the repository,
#   or just the one this script is in.
discover_characters_repository() {
    local dir
    for dir in "$SCRIPT_DIR"/*/; do is_character_dir "$dir" && basename "$dir"; done
    return 0
}
discover_characters_character() { basename "$SCRIPT_DIR"; }

# discover_characters
#   Prints the name of every character this script can install.
discover_characters() { "discover_characters_$MODE"; }

# character_dir NAME
#   Prints the folder of character NAME.
character_dir() { printf '%s/%s\n' "$CHARACTERS_ROOT" "$1"; }

# modinfo_value DIR KEY
#   Prints the quoted value of KEY in DIR/modinfo.lua.
modinfo_value() {
    sed -n -E "s/^[[:space:]]*$2[[:space:]]*=[[:space:]]*\"([^\"]*)\".*/\1/p" "$1/modinfo.lua" | head -n 1
}

# modinfo_has DIR KEY
#   Succeeds if DIR/modinfo.lua sets KEY.
modinfo_has() { grep -qE "^[[:space:]]*$2[[:space:]]*=" "$1/modinfo.lua"; }

# is_character_name NAME
#   Succeeds if NAME is one of the characters this script can install.
is_character_name() { discover_characters | grep -qxF -- "$1"; }

# require_character NAME
#   Prints NAME (without a trailing slash) if it is a character folder in this repository;
#   otherwise stops the script.
require_character() {
    is_character_name "${1%/}" || die "There is no character folder named '$1'. Choices: $(discover_characters | tr '\n' ' ')"
    printf '%s\n' "${1%/}"
}

# should_ask_characters ALL
#   Succeeds if the person should pick from the characters in ALL.
should_ask_characters() {
    [ "$(count_lines "$1")" -gt 1 ] && [ "$ALL_CHARACTERS$ASSUME_YES$HAVE_TTY" = 001 ]
}

# numbers_are_valid NUMBERS MAX
#   Succeeds if every word in NUMBERS is a number from 1 to MAX.
numbers_are_valid() {
    local number
    for number in $1; do is_number_in_range "$number" "$2" || return 1; done
    return 0
}

# lines_at_numbers NUMBERS TEXT
#   Prints the lines of TEXT at the given NUMBERS.
lines_at_numbers() {
    local number
    for number in $1; do line_at "$number" "$2"; done
}

# picked_lines ANSWER ALL
#   Prints the lines of ALL picked by ANSWER: all of them for an empty answer, the numbered
#   ones otherwise, or nothing if the answer isn't valid.
picked_lines() {
    [ -z "$1" ] && { printf '%s\n' "$2"; return 0; }
    numbers_are_valid "$1" "$(count_lines "$2")" && lines_at_numbers "$1" "$2"
}

# ask_characters ALL
#   Asks which characters in ALL to install. Prints the picked names.
ask_characters() {
    list_numbered "$1"
    local reply picked
    while reply="$(ask "Which to install? (numbers separated by spaces, or Enter for all)")"; do
        picked="$(picked_lines "$reply" "$1")"
        [ -n "$picked" ] && { printf '%s\n' "$picked"; return 0; }
        log_info "Please type numbers from the list."
    done
    return 1
}

# pick_characters ALL
#   Prints the characters to install from ALL: asks when there's a real choice, else all.
pick_characters() {
    should_ask_characters "$1" || { printf '%s\n' "$1"; return 0; }
    ask_characters "$1"
}

# selected_characters
#   Prints the characters to install: those named with --character, or picked from all.
selected_characters() {
    [ -n "$REQUESTED_CHARACTERS" ] && { printf '%s\n' "$REQUESTED_CHARACTERS" | map_lines require_character; return; }
    local all
    all="$(discover_characters)"
    [ -n "$all" ] || die "No character folders found in $CHARACTERS_ROOT (each needs modinfo.lua and modmain.lua)."
    pick_characters "$all"
}

# ============================================================================ validating a character

# missing_modinfo_fields DIR
#   Prints a problem line for each setting modinfo.lua must have but doesn't.
missing_modinfo_fields() {
    local key
    for key in name api_version; do modinfo_has "$1" "$key" || printf 'modinfo.lua has no %s\n' "$key"; done
    return 0
}

# asset_paths DIR
#   Prints every file the mod's code says it needs: Asset(...) entries and the mod icon.
asset_paths() {
    grep -rhoE 'Asset\("(ANIM|IMAGE|ATLAS|SOUND|SOUNDPACKAGE)",[[:space:]]*"[^"]+"' \
        "$1/modmain.lua" "$1/scripts" 2>/dev/null | sed -E 's/.*"([^"]+)"$/\1/'
    modinfo_value "$1" icon_atlas
    modinfo_value "$1" icon
}

# missing_file DIR FILE
#   Prints a problem line if FILE is missing from DIR.
missing_file() { [ -f "$1/$2" ] || printf 'missing file %s\n' "$2"; }

# character_problems NAME
#   Prints one line per problem with a character folder (nothing if it's complete).
character_problems() {
    local dir
    dir="$(character_dir "$1")"
    missing_modinfo_fields "$dir"
    asset_paths "$dir" | non_empty_lines | map_lines missing_file "$dir"
}

# report_character NAME
#   Checks a character folder and says what is wrong. Prints NAME if it has problems.
report_character() {
    local problems
    problems="$(character_problems "$1")"
    [ -z "$problems" ] && log_ok "$1 ($(modinfo_value "$(character_dir "$1")" name)) is complete" && return 0
    printf '%s\n' "$problems" | map_lines log_warn "$1:"
    printf '%s\n' "$1"
}

# characters_to_install
#   Picks the characters and checks them. Prints their names.
characters_to_install() {
    log_step "Checking the characters in this repository"
    local characters broken
    characters="$(selected_characters)" || return 1
    broken="$(printf '%s\n' "$characters" | map_lines report_character)"
    [ -z "$broken" ] || die "Fix the problems above before installing."
    printf '%s\n' "$characters"
}

# ============================================================================ installing

# exclude_args
#   Prints one tar --exclude argument per mod-making file, unless --full was given.
exclude_args() {
    [ "$FULL" = 1 ] && return 0
    printf -- '--exclude=%s\n' "${DEV_ONLY[@]}"
}

# copy_to_stage SOURCE STAGE
#   Copies the character's files from SOURCE into a fresh STAGE folder.
copy_to_stage() {
    local excludes=()
    IFS=$'\n' read -r -d '' -a excludes < <(exclude_args)
    rm -rf -- "$2" && mkdir -p -- "$2" \
        && tar -C "$1" ${excludes[@]+"${excludes[@]}"} -cf - . | tar -C "$2" -xf -
}

# mismatch SOURCE STAGE FILE
#   Prints FILE if the copy in STAGE differs from the one in SOURCE.
mismatch() { cmp -s "$1/$3" "$2/$3" || printf '%s\n' "$3"; }

# copy_is_good SOURCE STAGE
#   Succeeds if every copied file matches the original and the mod files are there.
copy_is_good() {
    local bad
    bad="$(cd "$2" && find . -type f | sed 's|^\./||' | map_lines mismatch "$1" "$2")"
    [ -z "$bad" ] && is_character_dir "$2"
}

# abandon_stage STAGE MESSAGE
#   Removes the half-made STAGE folder and stops the script.
abandon_stage() {
    rm -rf -- "$1"
    die "$2 Nothing was changed."
}

# back_up_mod DIR NAME
#   Copies an installed mod outside the mods folder (a backup inside it would load as a
#   second mod). Prints where it went.
back_up_mod() {
    local backup
    backup="${TMPDIR:-/tmp}/dst-character-backups/$2-$(date +%Y%m%d-%H%M%S)"
    mkdir -p -- "$(dirname "$backup")" && cp -R -- "$1" "$backup" || die "Couldn't back up $1."
    log_ok "Old version backed up to $backup"
}

# replace_existing DIR NAME
#   Asks before replacing an installed mod and backs it up. Fails if the person says no.
replace_existing() {
    is_character_dir "$1" || die "$1 already exists and isn't a mod. Move it away and try again."
    ask_yes_no "$2 is already installed. Replace it with this version?" || { log_info "Skipped $2."; return 1; }
    back_up_mod "$1" "$2"
}

# ready_to_install DIR NAME
#   Succeeds if NAME can be installed at DIR (nothing there yet, or replacing is fine).
ready_to_install() {
    [ -e "$1" ] || return 0
    replace_existing "$1" "$2"
}

# swap_into_place STAGE DIR
#   Moves the checked copy in STAGE to DIR, replacing the old version.
swap_into_place() {
    rm -rf -- "$2"
    mv -- "$1" "$2" || die "Couldn't move the new copy into $2."
}

# copy_character SOURCE DIR NAME
#   Copies, checks and installs one character.
copy_character() {
    local stage
    stage="$(dirname "$2")/.$3.installing"
    copy_to_stage "$1" "$stage" || abandon_stage "$stage" "Copying $3 failed."
    copy_is_good "$1" "$stage" || abandon_stage "$stage" "The copy of $3 didn't match the original."
    swap_into_place "$stage" "$2"
    log_ok "Installed $3 -> $2"
}

# install_character MODS_DIR NAME
#   Installs one character into MODS_DIR (or describes it, for --dry-run).
install_character() {
    [ "$DRY_RUN" = 1 ] && { log_info "(dry run) would install $2 -> $1/$2"; return 0; }
    ready_to_install "$1/$2" "$2" || return 0
    copy_character "$(character_dir "$2")" "$1/$2" "$2"
}

# next_steps
#   Says what to do after installing.
next_steps() {
    log_step "Done"
    [ "$DRY_RUN" = 1 ] && log_info "Dry run: nothing was changed." && return 0
    log_info "Next: start Don't Starve Together, click Mods, open the Server Mods tab,"
    log_info "enable the character, and click Apply. Then host a game and pick them."
    log_info "Friends who join need to install the character too."
}

# install_all CHARACTERS MODS_DIR
#   Installs each character (one name per line) into MODS_DIR.
install_all() {
    log_step "Installing"
    printf '%s\n' "$1" | map_lines install_character "$2" || die "Installing stopped."
    next_steps
}

# ============================================================================ main

# show_help_if_asked ARGS...
#   Shows the help and exits when -h or --help is given.
show_help_if_asked() {
    flag_enabled '-h|--help' "$@" && { usage; exit 0; }
    return 0
}

# reject_unknown_options ARGS...
#   Shows the help and stops when an argument isn't a known option.
reject_unknown_options() {
    local unknown
    unknown="$(first_unknown_option "$@")"
    [ -z "$unknown" ] || { usage >&2; die "Unknown option: $unknown"; }
}

# main ARGS...
#   Picks and checks the characters, finds the game, and installs them.
main() {
    show_help_if_asked "$@"
    reject_unknown_options "$@"
    printf '%sDon'"'"'t Starve Together character installer%s (%s)\n' "$BOLD" "$RESET" "$PLATFORM" >&2
    local characters mods
    characters="$(characters_to_install)" || exit 1
    mods="$(locate_mods_folder)" || exit 1
    install_all "$characters" "$mods"
}

# ============================================================================ settings (read-only)

readonly DST_APPID=322330
readonly GAME_PROGRAMS=(bin64/dontstarve_steam_x64.exe bin64/dontstarve_steam_x64
                        bin/dontstarve_steam.exe bin/dontstarve_steam)
# Files that are for making a mod, not playing it. Left out unless --full is given.
readonly DEV_ONLY=(tools exported install.sh .git .gitignore .gitattributes __pycache__ '*.md' '*concept*')
readonly GAME_STRATEGIES=(mods_from_argument mods_from_defaults mods_from_search mods_from_prompt)

readonly SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
readonly MODE="$(install_mode)"
readonly CHARACTERS_ROOT="$(characters_root)"
readonly PLATFORM="$(platform_name "$(uname -s)" "$(cat /proc/version 2>/dev/null)")"
readonly HAVE_TTY="$(tty_flag)"
readonly BOLD="$(ansi 1)" GREEN="$(ansi 32)" YELLOW="$(ansi 33)" RED="$(ansi 31)" RESET="$(ansi 0)"

readonly ASSUME_YES="$(flag_value '-y|--yes' "$@")"
readonly ALL_CHARACTERS="$(flag_value '--all' "$@")"
readonly DRY_RUN="$(flag_value '--dry-run' "$@")"
readonly FULL="$(flag_value '--full' "$@")"
readonly NO_SEARCH="$(flag_value '--no-search' "$@")"
readonly GAME_DIR_ARG="$(option_values --game-dir "$@" | tail -n 1)"
readonly REQUESTED_CHARACTERS="$(option_values --character "$@")"

main "$@"
