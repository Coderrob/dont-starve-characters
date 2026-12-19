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
# Logging: every message is tagged with what the script is doing ([steam], [install], ...).
# --verbose also shows each check and command; --log-file PATH keeps a timestamped record of
# everything, including the verbose lines.
#
# Exit codes: 0 done (or nothing needed), 1 something wasn't installed, 2 bad options,
# 130 interrupted.
#
# How the code is written:
#   - Settings are worked out once, from the command line, into read-only values.
#   - Functions take their inputs as arguments (or lines on stdin), print their results on
#     stdout, and report success through their exit status. Messages go to stderr.
#   - Every function makes at most two decisions (cyclomatic complexity under 4).
#   - No "set -e": failures are checked where they matter, so a "no" from a yes/no check never
#     ends the script by accident. A die() inside $(...) only ends that subshell, so its
#     caller always checks the status.
#
# Testing hooks (environment variables, used by tests/install_test.sh):
#   INSTALL_SH_TTY_IN / INSTALL_SH_TTY_OUT   where questions are read from / written to
#                                            (default /dev/tty)
#   INSTALL_SH_STEAM_ROOTS                   Steam folders to check instead of the usual ones
#   INSTALL_SH_SEARCH_ROOTS                  folders to search instead of the drives
#   (one path per line)

set -uo pipefail

readonly SCRIPT_VERSION="2.0.0"

# ============================================================================ logging

# ansi CODE
#   Prints the terminal escape for CODE when stderr is a terminal, else nothing.
ansi() {
    [ -t 2 ] && printf '\033[%sm' "$1"
    return 0
}

# level_visible LEVEL
#   Succeeds if messages of LEVEL are shown on screen (debug only with --verbose).
level_visible() { [ "$1" != debug ] || [ "$VERBOSE" = 1 ]; }

# console_<level> CONTEXT MESSAGE
#   Show one message on screen in the style of its level.
console_step()  { printf '\n%s==> %s%s\n' "$BOLD" "$2" "$RESET" >&2; }
console_info()  { printf '  %s[%s]%s %s\n' "$DIM" "$1" "$RESET" "$2" >&2; }
console_ok()    { printf '  %s✓%s %s[%s]%s %s\n' "$GREEN" "$RESET" "$DIM" "$1" "$RESET" "$2" >&2; }
console_warn()  { printf '  %s!%s %s[%s]%s %s\n' "$YELLOW" "$RESET" "$DIM" "$1" "$RESET" "$2" >&2; }
console_error() { printf '%sError%s [%s] %s\n' "$RED" "$RESET" "$1" "$2" >&2; }
console_debug() { printf '  %s· [%s] %s%s\n' "$DIM" "$1" "$2" "$RESET" >&2; }

# log_to_file LEVEL CONTEXT MESSAGE
#   Appends one timestamped line to the --log-file, if there is one.
log_to_file() {
    [ -n "$LOG_FILE" ] || return 0
    printf '%s %-5s [%s] %s\n' "$(date '+%Y-%m-%dT%H:%M:%S')" "$1" "$2" "$3" >>"$LOG_FILE" 2>/dev/null
    return 0
}

# log LEVEL CONTEXT MESSAGE...
#   Records a message: on screen (if its level is shown) and in the --log-file.
log() {
    local level="$1" context="$2"
    shift 2
    level_visible "$level" && "console_$level" "$context" "$*"
    log_to_file "$level" "$context" "$*"
}

# log_step / log_info / log_ok / log_warn / log_error / log_debug CONTEXT MESSAGE...
#   Record a message at that level.
log_step()  { log step "$@"; }
log_info()  { log info "$@"; }
log_ok()    { log ok "$@"; }
log_warn()  { log warn "$@"; }
log_error() { log error "$@"; }
log_debug() { log debug "$@"; }

# die CONTEXT MESSAGE [FIX]
#   Records an error (and how to fix it, if known) and exits with status 1.
#   Inside $(...) this ends only that subshell.
die() {
    log_error "$1" "$2"
    [ -n "${3:-}" ] && log_info "$1" "How to fix: $3"
    exit 1
}

# die_usage MESSAGE
#   Records a problem with the command line and exits with status 2.
die_usage() {
    log_error options "$1"
    log_info options "Run ./install.sh --help to see the options."
    exit 2
}

# run_step CONTEXT WHAT COMMAND [ARGS...]
#   Runs a command that should print nothing. On failure, records what it was doing and the
#   system's own error message. Succeeds if the command did.
run_step() {
    local context="$1" what="$2" output
    shift 2
    log_debug "$context" "$what: $*"
    output="$("$@" 2>&1)" && return 0
    log_error "$context" "Failed while $what: ${output:-the command gave no error message}"
    return 1
}

# usage
#   Prints the help text.
usage() {
    cat <<EOF
Usage: ./install.sh [options]

Copies character mods into Don't Starve Together's mods folder. At the top of the repository it
installs any of the characters; inside a character's folder it installs only that character.

Options:
  --character NAME   Install only this character folder (can be given more than once).
  --all              Install every character without asking.
  --game-dir PATH    Use this game folder instead of looking for one.
  --no-search        Don't search the drives if the game isn't in a default place.
  --full             Also copy the mod-making files (tools/, exported/, READMEs, concept art, previews).
  --dry-run          Show what would happen, but change nothing.
  --override         Back up and replace installed mods without asking about replacement.
  -y, --yes          Answer yes to questions (it never guesses a path).
  --verbose          Also show each check and command.
  --log-file PATH    Keep a timestamped record of everything in PATH.
  -h, --help         Show this help.

Exit codes: 0 done, 1 something wasn't installed, 2 bad options, 130 interrupted.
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

# unique_lines
#   Copies stdin to stdout, dropping repeated lines.
unique_lines() { awk '!seen[$0]++'; }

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

# joined TEXT
#   Prints the lines of TEXT joined by ", ".
joined() { printf '%s\n' "$1" | awk 'NF { printf "%s%s", sep, $0; sep = ", " }'; }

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

# option_count NAME ARGS...
#   Prints how many times option NAME is given.
option_count() {
    printf '%s\n' "${@:2}" | awk -v name="$1" '$0 == name || index($0, name "=") == 1 { n++ } END { print n + 0 }'
}

# first_unknown_option ARGS...
#   Prints the first argument that isn't a known option or an option's value.
first_unknown_option() {
    printf '%s\n' "$@" | awk '
        skip { skip = 0; next }
        /^--(character|game-dir|log-file)$/ { skip = 1; next }
        /^--(character|game-dir|log-file)=/ { next }
        /^(--all|--no-search|--full|--dry-run|--override|-y|--yes|--verbose|-h|--help)$/ { next }
        { print; exit }'
}

# option_missing_value ARGS...
#   Prints the first option that needs a value but has none (last, or followed by an option).
option_missing_value() {
    printf '%s\n' "$@" | awk '
        want { if ($0 ~ /^-/) { print want; exit } want = ""; next }
        /^--(character|game-dir|log-file)$/ { want = $0 }
        END { if (want != "") print want }'
}

# empty_value_option ARGS...
#   Prints the first option given an empty value (like --game-dir "").
empty_value_option() {
    printf '%s\n' "$@" | awk '
        want { if ($0 == "") { print want; exit } want = ""; next }
        /^--(character|game-dir|log-file)$/ { want = $0; next }
        /^--(character|game-dir|log-file)=$/ { sub(/=$/, ""); print; exit }'
}

# problem_if TEXT MESSAGE
#   Prints MESSAGE (with TEXT in place of %s) when TEXT isn't empty.
problem_if() {
    [ -n "$1" ] || return 0
    printf "$2\n" "$1"
}

# repeated_options ARGS...
#   Prints the options that may be given only once but were given more than once.
repeated_options() {
    local option
    for option in --game-dir --log-file; do [ "$(option_count "$option" "$@")" -gt 1 ] && echo "$option"; done
    return 0
}

# conflicting_options ARGS...
#   Prints a description of options that can't be used together.
conflicting_options() {
    flag_enabled '--all' "$@" && [ "$(option_count --character "$@")" -gt 0 ] && echo "--all or --character"
    return 0
}

# argument_problems ARGS...
#   Prints one line per problem with the command line.
argument_problems() {
    problem_if "$(first_unknown_option "$@")" "Unknown option: %s"
    problem_if "$(option_missing_value "$@")" "%s needs a value."
    problem_if "$(empty_value_option "$@")" "%s was given an empty value."
    problem_if "$(joined "$(repeated_options "$@")")" "Give %s only once."
    problem_if "$(conflicting_options "$@")" "Use either %s, not both."
}

# show_help_if_asked ARGS...
#   Shows the help and exits when -h or --help is given.
show_help_if_asked() {
    flag_enabled '-h|--help' "$@" && { usage; exit 0; }
    return 0
}

# reject_bad_arguments ARGS...
#   Stops with exit status 2 if there is any problem with the command line.
reject_bad_arguments() {
    local problems
    problems="$(argument_problems "$@")"
    [ -z "$problems" ] && return 0
    printf '%s\n' "$problems" | map_lines log_error options
    die_usage "The command line has $(count_lines "$problems") problem(s), so nothing was changed."
}

# ============================================================================ prompts

# ask QUESTION
#   Asks QUESTION on the terminal and prints the answer (empty at the end of input).
ask() {
    [ "$HAVE_TTY" = 1 ] || die prompt "I need to ask \"$1\", but there is no terminal to ask on." \
        "Run it in a terminal, or give the answer as an option (see --help)."
    printf '  %s ' "$1" >"$TTY_OUT"
    local reply=""
    IFS= read -r -u 3 reply
    log_debug prompt "Asked \"$1\"; answer: \"$reply\""
    printf '%s\n' "$reply"
}

# is_yes ANSWER
#   Succeeds if ANSWER means yes.
is_yes() { [[ $1 =~ ^[yY]([eE][sS])?$ ]]; }

# ask_yes_no QUESTION [FLAG]
#   Succeeds if the answer is yes: --yes, or the person says so. With no terminal to ask on,
#   the answer is no (and it says so).
ask_yes_no() {
    [ "$ASSUME_YES" = 1 ] && { log_info prompt "$1 Yes (--yes)."; return 0; }
    [ "$HAVE_TTY" = 1 ] || { log_warn prompt "$1 No: there is no terminal to ask on. Use ${2:---yes} to answer yes."; return 1; }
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
        log_warn prompt "\"$reply\" isn't a number from 1 to $1."
    done
    return 1
}

# require_interactive CONTEXT MESSAGE FIX
#   Stops when questions can't be asked (no terminal, or --yes).
require_interactive() {
    [ "$HAVE_TTY" = 1 ] && [ "$ASSUME_YES" = 0 ] && return 0
    die "$1" "$2" "$3"
}

# ============================================================================ platform, paths, tools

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

# platform_commands_<platform>
#   Prints the extra tools this platform needs.
platform_commands_windows() { echo cygpath; }
platform_commands_wsl()     { echo wslpath; }
platform_commands_linux()   { return 0; }
platform_commands_mac()     { return 0; }
platform_commands_unknown() { return 0; }

# missing_command NAME
#   Prints NAME if that tool can't be found.
missing_command() { command -v "$1" >/dev/null 2>&1 || echo "$1"; }

# require_commands
#   Stops if a tool the script needs is missing.
require_commands() {
    local missing
    missing="$({ printf '%s\n' "${REQUIRED_COMMANDS[@]}"; for_platform platform_commands; } | map_lines missing_command)"
    [ -z "$missing" ] || die tools "These tools are missing: $(joined "$missing")." \
        "Install them (Git for Windows, or your system's core utilities, include them all)."
    log_debug tools "All needed tools are available."
}

# ============================================================================ recognising the game

# has_game_program DIR
#   Succeeds if DIR holds a Don't Starve game program (Windows or Linux layout).
has_game_program() {
    local program
    for program in "${GAME_PROGRAMS[@]}"; do [ -e "$1/$program" ] && return 0; done
    return 1
}

# is_mac_layout DIR
#   Succeeds if DIR has the macOS game layout (the game is an app bundle).
is_mac_layout() { [ -d "$1/dontstarve_steam.app/Contents" ]; }

# mac_layout_problem DIR / pc_layout_problem DIR
#   Print why a macOS or Windows/Linux game folder can't be used (nothing if it can).
mac_layout_problem() {
    [ -d "$1/dontstarve_steam.app/Contents/mods" ] || echo "the game app has no mods folder"
    return 0
}
pc_layout_problem() {
    has_game_program "$1" || { echo "no game program in it (looked for ${GAME_PROGRAMS[*]})"; return 0; }
    [ -d "$1/mods" ] || echo "it has the game program but no mods folder"
    return 0
}

# layout_problem DIR
#   Prints why the folder DIR isn't a usable game folder (nothing if it is).
layout_problem() {
    is_mac_layout "$1" && { mac_layout_problem "$1"; return 0; }
    pc_layout_problem "$1"
}

# missing_folder_problem PATH
#   Prints why PATH isn't a folder.
missing_folder_problem() { [ -e "$1" ] && echo "it's a file, not a folder" || echo "that folder doesn't exist"; }

# game_dir_problem DIR
#   Prints why DIR isn't a usable game folder (nothing if it is).
game_dir_problem() {
    [ -d "$1" ] || { missing_folder_problem "$1"; return 0; }
    layout_problem "$1"
}

# mods_path_of DIR
#   Prints where the mods folder of a game folder is (macOS or Windows/Linux layout).
mods_path_of() {
    is_mac_layout "$1" && echo "$1/dontstarve_steam.app/Contents/mods" && return 0
    echo "$1/mods"
}

# mods_dir_of DIR
#   Prints the mods folder of the game in DIR, if DIR is a usable game folder.
mods_dir_of() { [ -z "$(game_dir_problem "$1")" ] && mods_path_of "$1"; }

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
    log_warn game "$1 looks like Don't Starve, but I can't tell whether it is Don't Starve Together"
    log_warn game "(its mods folder has no dedicated_server_mods_setup.lua; single-player Don't Starve looks the same)."
    ask_yes_no "Use $1 anyway?"
}

# confirm_together KIND DIR MODS_DIR
#   Succeeds if the game is known to be Together: by its files, by Steam's install record
#   (KIND is "steam"), or by the person saying so.
confirm_together() {
    is_together "$3" && { log_debug game "$2 is Don't Starve Together (it has dedicated_server_mods_setup.lua)."; return 0; }
    [ "$1" = steam ] && { log_debug game "$2 is Don't Starve Together (Steam's install record for app $DST_APPID says so)."; return 0; }
    ask_use_unverified "$2"
}

# writable_mods_dir MODS_DIR
#   Prints MODS_DIR if this user can write to it; otherwise explains and fails.
writable_mods_dir() {
    [ -w "$1" ] && printf '%s\n' "$1" && return 0
    log_warn game "Can't write to the mods folder $1 (permission denied)."
    log_info game "How to fix: run the terminal as the owner of that folder, or pick another game folder with --game-dir."
    return 1
}

# usable_mods_dir KIND DIR
#   Prints the mods folder of DIR if DIR is a Don't Starve Together folder this user can
#   install into, explaining why not otherwise. KIND says where DIR came from (steam, found,
#   typed or given).
usable_mods_dir() {
    local problem
    problem="$(game_dir_problem "$2")"
    [ -z "$problem" ] || { log_warn game "Not using $2: $problem."; return 1; }
    confirm_together "$1" "$2" "$(mods_path_of "$2")" || { log_warn game "Not using $2: it isn't confirmed to be Don't Starve Together."; return 1; }
    writable_mods_dir "$(mods_path_of "$2")"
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
steam_roots_unknown() { log_warn steam "Unknown system, so I don't know where Steam usually is."; }

# steam_roots
#   Prints the Steam folders to check (INSTALL_SH_STEAM_ROOTS replaces them, for tests).
steam_roots() {
    [ -n "$STEAM_ROOTS_OVERRIDE" ] && { printf '%s\n' "$STEAM_ROOTS_OVERRIDE" | map_lines normalize_path; return 0; }
    for_platform steam_roots
}

# report_steam_root DIR
#   Prints DIR if Steam is installed there, and says whether it was found.
report_steam_root() {
    if [ -d "$1/steamapps" ]; then log_ok steam "Steam found: $1"; printf '%s\n' "$1"; return 0; fi
    log_info steam "No Steam here: $1"
}

# library_paths_in_vdf FILE
#   Prints the library folders listed in Steam's libraryfolders.vdf FILE. Only absolute paths
#   are kept (the same file also lists apps and sizes as "number" "number").
library_paths_in_vdf() {
    [ -f "$1" ] || { log_debug steam "No library list at $1"; return 0; }
    log_debug steam "Reading the library list $1"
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
    if [ -d "$1/steamapps" ]; then log_info steam "Checking library: $1"; printf '%s\n' "$1"; return 0; fi
    log_warn steam "Steam lists a library that isn't there (an unplugged drive?): $1"
}

# manifest_field FILE KEY
#   Prints the value of KEY in a Steam .acf FILE.
manifest_field() {
    tr -d '\r' <"$1" | sed -n -E "s/^[[:space:]]*\"$2\"[[:space:]]+\"(.*)\"[[:space:]]*$/\\1/p" | head -n 1
}

# install_dir_from_name LIBRARY NAME MANIFEST
#   Prints LIBRARY/steamapps/common/NAME if it exists; explains if it doesn't.
install_dir_from_name() {
    [ -n "$2" ] || { log_warn steam "$3 has no installdir entry, so I'll look at the game folders instead."; return 0; }
    [ -d "$1/steamapps/common/$2" ] || { log_warn steam "$3 names the folder \"$2\", but it isn't in $1/steamapps/common (still installing, or moved?)."; return 0; }
    printf '%s\n' "$1/steamapps/common/$2"
}

# manifest_install_dir LIBRARY
#   Prints the game folder named in LIBRARY's install record for Don't Starve Together.
manifest_install_dir() {
    local manifest="$1/steamapps/appmanifest_${DST_APPID}.acf"
    [ -f "$manifest" ] || { log_debug steam "$1 has no install record for Don't Starve Together."; return 0; }
    log_debug steam "Reading the install record $manifest"
    install_dir_from_name "$1" "$(manifest_field "$manifest" installdir)" "$manifest"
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
    steam_roots | unique_paths | map_lines report_steam_root | map_lines libraries_of \
        | unique_paths | map_lines report_library | map_lines games_in_library \
        | unique_by_last_field
}

# ============================================================================ strategy: search

# existing_dirs DIR...
#   Prints each DIR that exists.
existing_dirs() {
    local dir
    for dir in "$@"; do [ -d "$dir" ] && printf '%s\n' "$dir"; done
    return 0
}

# search_roots_<platform>
#   Prints where to search for the game on this platform.
search_roots_windows() { existing_dirs /[a-z] /cygdrive/[a-z]; }
search_roots_wsl()     { existing_dirs /mnt/[a-z]; }
search_roots_linux()   { existing_dirs "$HOME" /mnt /media /run/media /opt /games; }
search_roots_mac()     { existing_dirs "$HOME" /Applications /Volumes; }
search_roots_unknown() { log_warn search "Unknown system, so I don't know which drives to search."; }

# search_roots
#   Prints the folders to search (INSTALL_SH_SEARCH_ROOTS replaces them, for tests).
search_roots() {
    [ -n "$SEARCH_ROOTS_OVERRIDE" ] && { printf '%s\n' "$SEARCH_ROOTS_OVERRIDE" | map_lines normalize_path; return 0; }
    for_platform search_roots
}

# find_markers DIR
#   Prints files under DIR that mark a Don't Starve Together install: Steam install records
#   and the game's dedicated-server mod setup file.
find_markers() {
    log_info search "Searching $1"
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
    log_debug search "Found $1"
    case "$1" in
        *.acf) games_in_library "$(dirname "$(dirname "$1")")" ;;
        *) tag found "$(game_dir_from_mods_path "$(dirname "$1")")" ;;
    esac
}

# search_candidates
#   Prints candidate game folders found by searching.
search_candidates() {
    search_roots | map_lines find_markers | map_lines candidates_from_marker | unique_by_last_field
}

# ============================================================================ choosing a candidate

# keep_if_game KIND_TAB_DIR
#   Prints the candidate line if its folder is a usable game folder; says why not otherwise.
keep_if_game() {
    local problem
    problem="$(game_dir_problem "${1#*$'\t'}")"
    [ -z "$problem" ] && { printf '%s\n' "$1"; return 0; }
    log_warn game "Skipping ${1#*$'\t'}: $problem."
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

# choose_from_none / choose_from_one / choose_from_many SOURCE LINES
#   Pick the game from zero, one or several candidates. Print its mods folder.
choose_from_none() {
    log_info game "No Don't Starve Together found this way."
    return 1
}
choose_from_one() {
    log_ok game "Don't Starve Together found: ${2#*$'\t'}"
    confirm_candidate "$1" "${2#*$'\t'}" || { log_info game "Not using ${2#*$'\t'}."; return 1; }
    use_candidate "$2"
}
choose_from_many() {
    log_info game "Found $(count_lines "$2") copies of the game:"
    list_numbered "$(printf '%s\n' "$2" | cut -f2)"
    require_interactive game "More than one game folder was found, and I can't ask which one to use." \
        "Pick one with --game-dir PATH."
    local pick
    pick="$(ask_number "$(count_lines "$2")")"
    [ -n "$pick" ] || { log_info game "None picked."; return 1; }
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
    log_step game "Checking the game folder you gave: $GAME_DIR_ARG"
    usable_mods_dir given "$(game_dir_from_mods_path "$(normalize_path "$GAME_DIR_ARG")")" \
        || die game "$GAME_DIR_ARG can't be used (see above), so nothing was installed." \
            "Give the folder Steam opens with Manage > Browse local files, or leave out --game-dir to look for it."
}

# mods_from_defaults
#   Looks in Steam's default places. Prints the mods folder.
mods_from_defaults() {
    log_step steam "Looking for Steam and the game in their usual places"
    choose_candidate default < <(default_candidates)
}

# mods_from_search
#   Searches the drives (unless --no-search). Prints the mods folder.
mods_from_search() {
    [ "$NO_SEARCH" = 0 ] || { log_info search "Not searching the drives (--no-search)."; return 1; }
    log_step search "Searching for Don't Starve Together (this can take a minute; Ctrl+C stops)"
    choose_candidate search < <(search_candidates)
}

# try_typed_path ANSWER
#   Prints the mods folder for a path the person typed, or explains why it won't work.
try_typed_path() {
    usable_mods_dir typed "$(game_dir_from_mods_path "$(normalize_path "$1")")" && return 0
    log_info path "Please try again, or press Enter to quit."
    return 1
}

# require_answer ANSWER
#   Stops the script if the person gave no answer.
require_answer() {
    [ -n "$1" ] || die path "No game folder given, so nothing was installed." "Run again and type the game folder, or use --game-dir PATH."
}

# mods_from_prompt
#   Asks the person for the game folder until a usable one is given. Prints the mods folder.
mods_from_prompt() {
    log_step path "Please tell me where Don't Starve Together is installed"
    log_info path "In Steam: right-click Don't Starve Together > Manage > Browse local files,"
    log_info path "then copy the folder path from the window that opens."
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
    mods="$(first_success "${GAME_STRATEGIES[@]}")" || die game "Couldn't find Don't Starve Together, so nothing was installed." \
        "Install the game with Steam, or give its folder with --game-dir PATH."
    log_ok game "Installing into the mods folder: $mods"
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
#   Prints NAME (without a trailing slash) if it is one of the characters this script can
#   install; otherwise stops the script.
require_character() {
    is_character_name "${1%/}" || die characters "There is no character named '$1' here." \
        "Use one of: $(joined "$(discover_characters)")."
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
#   Prints the lines of TEXT at the given NUMBERS (each once).
lines_at_numbers() {
    local number
    for number in $1; do line_at "$number" "$2"; done | unique_lines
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
    while reply="$(ask "Which to install? (numbers separated by spaces, or Enter to pick them all)")"; do
        picked="$(picked_lines "$reply" "$1")"
        [ -n "$picked" ] && { printf '%s\n' "$picked"; return 0; }
        log_warn characters "\"$reply\" isn't a list of numbers from 1 to $(count_lines "$1")."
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
    [ -n "$REQUESTED_CHARACTERS" ] && { printf '%s\n' "$REQUESTED_CHARACTERS" | map_lines require_character | unique_lines; return; }
    local all
    all="$(discover_characters)"
    [ -n "$all" ] || die characters "No character folders found in $CHARACTERS_ROOT." \
        "Each character needs its own folder with modinfo.lua and modmain.lua in it."
    pick_characters "$all"
}

# ============================================================================ validating a character

# missing_modinfo_fields DIR
#   Prints a problem line for each setting modinfo.lua must have but doesn't.
missing_modinfo_fields() {
    local key
    for key in name api_version; do modinfo_has "$1" "$key" || printf 'modinfo.lua has no %s setting\n' "$key"; done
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

# asset_problem DIR FILE
#   Prints a problem line if FILE leaves the mod folder or is missing from it.
asset_problem() {
    [[ $2 != *..* ]] || { printf 'asset path leaves the mod folder: %s\n' "$2"; return 0; }
    [ -f "$1/$2" ] || printf 'missing file %s (the mod asks for it)\n' "$2"
}

# character_problems NAME
#   Prints one line per problem with a character folder (nothing if it's complete).
character_problems() {
    local dir
    dir="$(character_dir "$1")"
    missing_modinfo_fields "$dir"
    asset_paths "$dir" | non_empty_lines | unique_lines | map_lines asset_problem "$dir"
}

# report_character NAME
#   Checks a character folder and says what is wrong. Prints NAME if it has problems.
report_character() {
    local problems
    problems="$(character_problems "$1")"
    [ -z "$problems" ] && log_ok characters "$1 ($(modinfo_value "$(character_dir "$1")" name)) is complete." && return 0
    printf '%s\n' "$problems" | map_lines log_error characters "$1:"
    printf '%s\n' "$1"
}

# characters_to_install
#   Picks the characters and checks them. Prints their names.
characters_to_install() {
    log_step characters "Checking the characters to install"
    local characters broken
    characters="$(selected_characters)" || return 1
    broken="$(printf '%s\n' "$characters" | map_lines report_character)"
    [ -z "$broken" ] || die characters "Not installing anything, because $(joined "$broken") has problems (see above)." \
        "Add the missing files or settings to the character folder, then run again."
    printf '%s\n' "$characters"
}

# ============================================================================ copying

# exclude_args
#   Prints one tar --exclude argument per mod-making file, unless --full was given.
exclude_args() {
    [ "$FULL" = 1 ] && return 0
    printf -- '--exclude=%s\n' "${DEV_ONLY[@]}"
}

# tar_create SOURCE
#   Writes a tar stream of the character's game files (mod-making files left out).
tar_create() {
    local excludes=()
    IFS=$'\n' read -r -d '' -a excludes < <(exclude_args)
    tar -C "$1" ${excludes[@]+"${excludes[@]}"} -cf - .
}

# tar_copy SOURCE STAGE
#   Copies the character's game files from SOURCE into STAGE. Prints only errors.
tar_copy() { tar_create "$1" | tar -C "$2" -xf -; }

# expected_files SOURCE
#   Prints the files (relative paths) that a copy of SOURCE should contain.
expected_files() { tar_create "$1" | tar -tf - | grep -v '/$' | sed 's|^\./||'; }

# copy_mismatch SOURCE STAGE FILE
#   Prints a problem line if FILE is missing from STAGE or differs from SOURCE.
copy_mismatch() {
    [ -f "$2/$3" ] || { echo "missing $3"; return 0; }
    cmp -s "$1/$3" "$2/$3" || echo "different $3"
}

# verify_stage SOURCE STAGE NAME
#   Succeeds if STAGE holds an exact copy of the game files in SOURCE; explains otherwise.
verify_stage() {
    local expected problems
    expected="$(expected_files "$1")"
    problems="$(printf '%s\n' "$expected" | non_empty_lines | map_lines copy_mismatch "$1" "$2")"
    [ -z "$problems" ] && log_debug install "Checked the copy of $3: all $(count_lines "$expected") files match." && return 0
    log_error install "The copy of $3 doesn't match the original ($(count_lines "$problems") problem(s)), for example: $(joined "$(printf '%s\n' "$problems" | head -n 3)")"
    return 1
}

# remove_leftover STAGE
#   Removes a half-finished copy left by an earlier run that was stopped.
remove_leftover() {
    [ -e "$1" ] || return 0
    log_warn install "Removing a half-finished copy from an earlier run: $1"
    run_step install "removing the half-finished copy" rm -rf -- "$1"
}

# stage_copy SOURCE STAGE NAME
#   Makes a checked copy of the character in STAGE.
stage_copy() {
    remove_leftover "$2" || return 1
    run_step install "making the folder for the new copy" mkdir -p -- "$2" || return 1
    copy_and_verify "$1" "$2" "$3"
}

# copy_and_verify SOURCE STAGE NAME
#   Copies the game files into STAGE and checks the copy.
copy_and_verify() {
    log_info install "Copying $3 from $1"
    run_step install "copying $3's files" tar_copy "$1" "$2" || return 1
    verify_stage "$1" "$2" "$3"
}

# ============================================================================ replacing safely

# set_aside_path DIR
#   Prints where the old version of DIR is kept while the new one is moved in.
set_aside_path() { printf '%s/.%s.replacing\n' "$(dirname "$1")" "$(basename "$1")"; }

# restore_old OLD DIR
#   Puts the old version back after a failed replace, and says what happened.
restore_old() {
    run_step install "putting the old version back" mv -- "$1" "$2" && { log_warn install "The old version was put back in $2."; return 0; }
    log_error install "Couldn't put the old version back. It is at $1 (rename it to $(basename "$2") to use it), and there is a backup in $BACKUP_ROOT."
}

# remove_set_aside OLD
#   Removes the old version once the new one is in place.
remove_set_aside() {
    run_step install "removing the old version" rm -rf -- "$1" && return 0
    log_warn install "The old version is still at $1; it's safe to delete."
}

# replace_safely STAGE DIR
#   Replaces DIR with STAGE so that a failure at any step leaves the old version in place.
replace_safely() {
    local old
    old="$(set_aside_path "$2")"
    run_step install "setting the old version aside" mv -- "$2" "$old" || return 1
    run_step install "moving the new copy into place" mv -- "$1" "$2" || { restore_old "$old" "$2"; return 1; }
    remove_set_aside "$old"
}

# swap_into_place STAGE DIR
#   Moves the checked copy in STAGE to DIR, replacing any old version safely.
swap_into_place() {
    [ -e "$2" ] || { run_step install "moving the new copy into place" mv -- "$1" "$2"; return; }
    replace_safely "$1" "$2"
}

# restore_or_drop_set_aside OLD DIR
#   Deals with an old version left aside by an interrupted run: puts it back if DIR is
#   missing, or removes it if DIR is there.
restore_or_drop_set_aside() {
    [ -e "$2" ] && { log_warn install "Removing an old version left from an interrupted run: $1"; run_step install "removing the left-over old version" rm -rf -- "$1"; return; }
    log_warn install "An earlier run was stopped while replacing $2. Putting the old version back first."
    run_step install "putting the old version back" mv -- "$1" "$2"
}

# recover_interrupted MODS_DIR NAME
#   Cleans up after an earlier run that was stopped halfway through replacing NAME.
recover_interrupted() {
    local old
    old="$(set_aside_path "$1/$2")"
    [ -e "$old" ] || return 0
    restore_or_drop_set_aside "$old" "$1/$2"
}

# discard_stage STAGE
#   Removes a copy that won't be used.
discard_stage() {
    [ -e "$1" ] || return 0
    run_step install "removing the unused copy" rm -rf -- "$1" || log_warn install "Couldn't remove $1; it's safe to delete."
}

# back_up_mod DIR NAME
#   Copies an installed mod outside the mods folder (a backup inside it would load as a
#   second mod).
back_up_mod() {
    local backup
    backup="$BACKUP_ROOT/$2-$(date +%Y%m%d-%H%M%S)-$$"
    run_step backup "making the backup folder $BACKUP_ROOT" mkdir -p -- "$BACKUP_ROOT" || return 1
    run_step backup "backing up $1" cp -R -- "$1" "$backup" || return 1
    log_ok backup "Old version backed up to $backup"
}

# ============================================================================ installing one character

# copy_character SOURCE MODS_DIR NAME
#   Copies, checks and installs one character. Prints "installed" or "failed". If Ctrl+C
#   stops it, the half-made copy is removed.
copy_character() {
    local stage="$2/.$3.installing"
    trap "rm -rf -- $(printf '%q' "$stage"); exit 130" INT TERM
    stage_copy "$1" "$stage" "$3" && swap_into_place "$stage" "$2/$3" && { log_ok install "Installed $3 in $2/$3"; echo installed; return 0; }
    discard_stage "$stage"
    log_error install "$3 was not installed. What was there before is unchanged, unless a message above says otherwise."
    echo failed
}

# same_folder A B
#   Succeeds if A and B are the same folder.
same_folder() { [ "$(cd "$1" 2>/dev/null && pwd -P)" = "$(cd "$2" 2>/dev/null && pwd -P)" ]; }

# folder_kind DIR
#   Prints "mod" if DIR is a mod folder, else "folder".
folder_kind() { is_character_dir "$1" && echo mod || echo folder; }

# existing_kind PATH
#   Prints what is at an existing PATH: "file", "mod" or "folder".
existing_kind() {
    [ -d "$1" ] || { echo file; return 0; }
    folder_kind "$1"
}

# destination_state SOURCE DIR
#   Prints what is where the character would go: absent, self (the source is the installed
#   copy), mod, folder or file.
destination_state() {
    [ -e "$2" ] || { echo absent; return 0; }
    same_folder "$1" "$2" && { echo self; return 0; }
    existing_kind "$2"
}

# install_when_<state> MODS_DIR NAME
#   Install a character, given what is already at its place. Print the outcome:
#   installed, skipped, blocked or failed.
install_when_absent() { copy_character "$(character_dir "$2")" "$1" "$2"; }
install_when_self() {
    log_info install "Skipped $2: this copy is already the installed one ($1/$2)."
    echo skipped
}
install_when_mod() {
    if [ "$OVERRIDE" = 0 ] && ! ask_yes_no "$2 is already installed in $1. Replace it with this version?" --override; then
        log_info install "Skipped $2: kept the installed version."
        echo skipped
        return 0
    fi
    back_up_mod "$1/$2" "$2" || { log_error install "Not replacing $2, because the old version couldn't be backed up."; echo failed; return 0; }
    install_when_absent "$1" "$2"
}
install_when_folder() {
    log_error install "$1/$2 already exists, but it isn't a mod (no modinfo.lua and modmain.lua), so I won't overwrite it."
    log_info install "How to fix: move that folder somewhere else, then run again."
    echo blocked
}
install_when_file() {
    log_error install "$1/$2 is a file, not a folder, so $2 can't be installed there."
    log_info install "How to fix: move or delete that file, then run again."
    echo blocked
}

# plan_<state> MODS_DIR NAME
#   Describe what a real run would do (for --dry-run). Print the outcome: planned, skipped
#   or blocked.
plan_absent() { log_info install "(dry run) Would install $2 in $1/$2."; echo planned; }
plan_self()   { install_when_self "$@"; }
plan_mod() {
    local steps="after confirmation and backup"
    [ "$OVERRIDE$ASSUME_YES" = 00 ] || steps="after backup"
    log_info install "(dry run) Would replace the installed $2 in $1/$2 ($steps)."
    echo planned
}
plan_folder() { install_when_folder "$@"; }
plan_file()   { install_when_file "$@"; }

# install_outcome MODS_DIR NAME
#   Installs one character (or plans it, for --dry-run). Prints the outcome.
install_outcome() {
    [ "$DRY_RUN" = 1 ] && { "plan_$(destination_state "$(character_dir "$2")" "$1/$2")" "$1" "$2"; return 0; }
    recover_interrupted "$1" "$2" || { echo failed; return 0; }
    "install_when_$(destination_state "$(character_dir "$2")" "$1/$2")" "$1" "$2"
}

# install_character MODS_DIR NAME
#   Installs one character. Prints "OUTCOME<tab>NAME".
install_character() {
    log_debug install "Installing $2 from $(character_dir "$2") into $1"
    printf '%s\t%s\n' "$(install_outcome "$1" "$2")" "$2"
}

# ============================================================================ summary

# outcome_label OUTCOME / outcome_level OUTCOME
#   Print how an outcome is described, and the log level it is shown at.
outcome_label() { printf '%s\n' "$1" | sed -e 's/^installed$/Installed/' -e 's/^planned$/Would install/' -e 's/^skipped$/Skipped/' -e 's/^blocked$/Blocked/' -e 's/^failed$/Failed/'; }
outcome_level() { printf '%s\n' "$1" | sed -e 's/^installed$/ok/' -e 's/^planned$/info/' -e 's/^skipped$/info/' -e 's/^blocked$/warn/' -e 's/^failed$/error/'; }

# names_with_outcome OUTCOME RESULTS
#   Prints the names in RESULTS ("OUTCOME<tab>NAME" lines) that had OUTCOME, joined.
names_with_outcome() { printf '%s\n' "$2" | awk -F'\t' -v k="$1" '$1 == k { printf "%s%s", sep, $2; sep = ", " }'; }

# report_outcome OUTCOME RESULTS
#   Records one summary line for OUTCOME, if any character had it.
report_outcome() {
    local names
    names="$(names_with_outcome "$1" "$2")"
    [ -n "$names" ] && "log_$(outcome_level "$1")" summary "$(outcome_label "$1"): $names"
    return 0
}

# summarize RESULTS
#   Records what happened to each character.
summarize() {
    log_step summary "Summary"
    local outcome
    for outcome in installed planned skipped blocked failed; do report_outcome "$outcome" "$1"; done
}

# has_problems RESULTS
#   Succeeds if any character was blocked or failed.
has_problems() { printf '%s\n' "$1" | grep -qE $'^(blocked|failed)\t'; }

# run_result RESULTS / install_result RESULTS
#   Print how the run went: dry_run, problems or done.
run_result() {
    [ "$DRY_RUN" = 1 ] && { echo dry_run; return 0; }
    install_result "$1"
}
install_result() { has_problems "$1" && echo problems || echo done; }

# next_steps_<result>
#   Say what to do next.
next_steps_dry_run()  { log_info next "Dry run: nothing was changed. Run again without --dry-run to install."; }
next_steps_problems() { log_info next "Some characters weren't installed; the messages above say why. Fix that and run again (installed ones are fine)."; }
next_steps_done() {
    log_info next "Start Don't Starve Together, click Mods, open the Server Mods tab,"
    log_info next "enable the character, and click Apply. Then host a game and pick them."
    log_info next "Friends who join need to install the character too."
}

# install_all CHARACTERS MODS_DIR
#   Installs each character (one name per line) into MODS_DIR and reports how it went.
#   Succeeds unless a character was blocked or failed.
install_all() {
    log_step install "Installing"
    local results
    results="$(printf '%s\n' "$1" | map_lines install_character "$2")"
    log_to_file debug install "Results: $(printf '%s' "$results" | tr '\t\n' ': ')"
    summarize "$results"
    "next_steps_$(run_result "$results")"
    ! has_problems "$results"
}

# ============================================================================ main

# start_log_file
#   Checks the --log-file can be written, and records the start of this run in it.
start_log_file() {
    [ -n "$LOG_FILE" ] || return 0
    printf '\n%s start [run] install.sh %s\n' "$(date '+%Y-%m-%dT%H:%M:%S')" "$SCRIPT_VERSION" >>"$LOG_FILE" 2>/dev/null \
        || die_usage "Can't write the log file $LOG_FILE (does its folder exist, and can you write to it?)."
}

# describe_run ARGS...
#   Records what this run is about to do and with which settings.
describe_run() {
    log_info run "Don't Starve Together character installer $SCRIPT_VERSION on $PLATFORM"
    log_info run "Installing from $CHARACTERS_ROOT ($MODE mode)"
    log_debug run "Arguments: ${*:-none}"
    log_debug run "Settings: dry-run=$DRY_RUN override=$OVERRIDE yes=$ASSUME_YES all=$ALL_CHARACTERS full=$FULL no-search=$NO_SEARCH verbose=$VERBOSE terminal=$HAVE_TTY"
    log_debug run "Backups go to $BACKUP_ROOT"
}

# prepare_run ARGS...
#   Handles --help, rejects bad options, starts the log, and checks the tools.
prepare_run() {
    show_help_if_asked "$@"
    reject_bad_arguments "$@"
    start_log_file
    describe_run "$@"
    require_commands
}

# run_install
#   Picks and checks the characters, finds the game, and installs them.
run_install() {
    local characters mods
    characters="$(characters_to_install)" || exit 1
    mods="$(locate_mods_folder)" || exit 1
    install_all "$characters" "$mods"
}

# main ARGS...
#   Runs the installer. Exits 0 when done, 1 if something wasn't installed, 2 for bad options.
main() {
    prepare_run "$@"
    run_install
}

# ============================================================================ settings (read-only)

readonly DST_APPID=322330
readonly GAME_PROGRAMS=(bin64/dontstarve_steam_x64.exe bin64/dontstarve_steam_x64
                        bin/dontstarve_steam.exe bin/dontstarve_steam)
# Files that are for making a mod, not playing it. Left out unless --full is given.
readonly DEV_ONLY=(tools exported character.json install.sh .git .gitignore .gitattributes __pycache__ '*.md' '*concept*' '*preview*')
readonly GAME_STRATEGIES=(mods_from_argument mods_from_defaults mods_from_search mods_from_prompt)
readonly REQUIRED_COMMANDS=(awk sed grep tar cmp find cut wc tr date mkdir cp mv rm)

readonly SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
readonly PLATFORM="$(platform_name "$(uname -s)" "$(cat /proc/version 2>/dev/null)")"
readonly MODE="$(install_mode)"
readonly CHARACTERS_ROOT="$(characters_root)"
readonly BACKUP_ROOT="${TMPDIR:-/tmp}/dst-character-backups"
readonly BOLD="$(ansi 1)" DIM="$(ansi 2)" GREEN="$(ansi 32)" YELLOW="$(ansi 33)" RED="$(ansi 31)" RESET="$(ansi 0)"

readonly TTY_IN="${INSTALL_SH_TTY_IN:-/dev/tty}"
readonly TTY_OUT="${INSTALL_SH_TTY_OUT:-/dev/tty}"
readonly STEAM_ROOTS_OVERRIDE="${INSTALL_SH_STEAM_ROOTS:-}"
readonly SEARCH_ROOTS_OVERRIDE="${INSTALL_SH_SEARCH_ROOTS:-}"
# Answers are read from file descriptor 3, opened once, so every question reads the next line.
if { exec 3<"$TTY_IN"; } 2>/dev/null; then readonly HAVE_TTY=1; else readonly HAVE_TTY=0; fi

readonly OVERRIDE="$(flag_value '--override' "$@")"
readonly ASSUME_YES="$(flag_value '-y|--yes' "$@")"
readonly ALL_CHARACTERS="$(flag_value '--all' "$@")"
readonly DRY_RUN="$(flag_value '--dry-run' "$@")"
readonly FULL="$(flag_value '--full' "$@")"
readonly NO_SEARCH="$(flag_value '--no-search' "$@")"
readonly VERBOSE="$(flag_value '--verbose' "$@")"
readonly GAME_DIR_ARG="$(option_values --game-dir "$@" | tail -n 1)"
readonly REQUESTED_CHARACTERS="$(option_values --character "$@")"
readonly LOG_FILE="$(option_values --log-file "$@" | tail -n 1 | map_lines normalize_path)"

# Run only when executed, not when sourced (the tests source this file to check its parts).
if [ "${BASH_SOURCE[0]}" = "$0" ]; then main "$@"; fi
