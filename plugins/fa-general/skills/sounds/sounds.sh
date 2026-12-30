#!/bin/sh
# Plays fa-general's sounds and turns them on and off.
#
#   sounds.sh play done|input   what the hooks run; silent when off or unattended
#   sounds.sh on|off|status
#   sounds.sh test              plays both sounds, even when they are off
#   sounds.sh hush              skips this session's next "finished" sound; for other skills
#
# "Off" is a file in the plugin's data folder, which survives plugin updates.
# Hooks get CLAUDE_PLUGIN_DATA from Claude Code; the skill passes it in.

player() {  # <done|input>
    case "$(uname -s)" in
        Darwin)
            case "$1" in done) f=Glass ;; *) f=Ping ;; esac
            afplay "/System/Library/Sounds/$f.aiff" ;;
        MINGW* | MSYS* | CYGWIN*)
            case "$1" in done) f=chimes ;; *) f=notify ;; esac
            powershell.exe -NoProfile -NonInteractive -Command \
                "\$ErrorActionPreference = 'Stop'; (New-Object Media.SoundPlayer (Join-Path \$env:SystemRoot 'Media\\$f.wav')).PlaySync()" ;;
        *)
            echo "sounds.sh: no sounds for $(uname -s), only Windows and macOS" >&2
            return 1 ;;
    esac
}

usage() {
    echo "usage: sounds.sh play done|input | on | off | status | test | hush" >&2
    exit 2
}

if [ -z "${CLAUDE_PLUGIN_DATA:-}" ]; then
    echo "sounds.sh: CLAUDE_PLUGIN_DATA is not set" >&2
    exit 2
fi
off="$CLAUDE_PLUGIN_DATA/sounds-off"
# Empty when the session ID is missing or not safe in a file name.
case "${CLAUDE_CODE_SESSION_ID:-}" in
    "" | *[!A-Za-z0-9_-]*) hush= ;;
    *) hush="$CLAUDE_PLUGIN_DATA/hush-$CLAUDE_CODE_SESSION_ID" ;;
esac

status() {
    if [ -e "$off" ]; then echo "sounds: off"; else echo "sounds: on"; fi
    # The same sounds set up by hand would play on top of the plugin's.
    settings="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/settings.json"
    if grep -Eq 'SoundPlayer|afplay' "$settings" 2>/dev/null; then
        echo "NOTE: $settings also has a sound hook, so sounds can play twice"
    fi
}

case "${1:-}" in
    play)
        case "${2:-}" in done | input) ;; *) usage ;; esac
        # Before the "off" check, so that no file stays behind.
        if [ "$2" = done ] && [ -n "$hush" ] && [ -e "$hush" ]; then
            # If the file can't be deleted, play: better than silence for good.
            rm -f "$hush" && exit 0
        fi
        [ ! -e "$off" ] || exit 0
        # `claude -p` and SDK sessions: nobody is waiting at the terminal.
        case "${CLAUDE_CODE_ENTRYPOINT:-}" in sdk-*) exit 0 ;; esac
        case "$(uname -s)" in Darwin | MINGW* | MSYS* | CYGWIN*) player "$2" ;; esac ;;
    on) rm -f "$off" && status ;;
    off) mkdir -p "$CLAUDE_PLUGIN_DATA" && : > "$off" && status ;;
    status) status ;;
    test)
        echo "finished:" && player done && echo "waiting for you:" && player input && status ;;
    hush)
        if [ -z "$hush" ]; then
            echo "sounds.sh: CLAUDE_CODE_SESSION_ID is missing or not valid" >&2
            exit 2
        fi
        mkdir -p "$CLAUDE_PLUGIN_DATA" && : > "$hush" ;;
    *) usage ;;
esac
