#!/bin/bash
# Starts Plex HTPC (flatpak, system install) as an X11 client of
# the screen container's Gamescope. Method after Wildlife's Plex image (Games
# on Whales, MIT, github.com/games-on-whales/gow apps/plex at c6f3f3d).
set -euo pipefail

if [[ -z ${DISPLAY:-} ]]; then
    echo "couchdogs: DISPLAY is not set, Plex needs the screen's X server" >&2
    exit 1
fi

# flatpak finds the app's desktop data through the system exports.
export XDG_DATA_DIRS=/var/lib/flatpak/exports/share:/usr/local/share:/usr/share

# Plex exports LIBVA_DRIVERS_PATH=<app>/lib/dri in its own launcher, so an
# --env here cannot win. The image puts the runtime's radeonsi driver where
# that export looks; see the Dockerfile.

# The app can freeze while its main process stays alive: a host-level earlyoom
# killed Plex's QtWebEngine renderer under memory pressure, the [Web] log
# stopped there, and only a restart brought the picture back. Supervise it here
# rather than leave a frame that takes no input. The renderer keeps the zygote's
# command line; the idle zygotes alone do not prove it is alive.
POLL=${COUCHDOGS_PLEX_POLL:-5}
MISSING_CHECKS=${COUCHDOGS_PLEX_MISSING_CHECKS:-3}
RECOVER_WINDOW=${COUCHDOGS_PLEX_RECOVER_WINDOW:-600}
MAX_RECOVERIES=${COUCHDOGS_PLEX_MAX_RECOVERIES:-3}
STOP_GRACE=${COUCHDOGS_PLEX_STOP_GRACE:-5}
# Poll Plex's status file often, but the UI only every POLL. The sleep runs in
# the background so SIGTERM interrupts wait at once; a foreground sleep would
# hold the trap until it ended.
TICK=$(awk -v p="$POLL" 'BEGIN { print (p < 0.2 ? p : 0.2) }')
UI_TICKS=$(awk -v p="$POLL" -v t="$TICK" 'BEGIN { n=int(p/t); if (n < 1) n=1; print n }')

# No --tv: Plex HTPC 1.70 does not know it ("Unknown option 'tv'") and then
# hangs before its first window (tried on the host, every start). HTPC is the
# TV interface and opens full screen without it.
PLEX_CMD=(flatpak run --branch=stable --arch=x86_64 tv.plex.PlexHTPC "$@")

PIDFILE=$(mktemp)
STATUSFILE=$(mktemp)
plex_pid=
watcher=
sleeper=
ui_seen=0
missing=0
recoveries=()

log() { echo "couchdogs: $*"; }

# QtWebEngine's renderer keeps the zygote's command line (--type=zygote), so
# a type label cannot tell it apart. The renderer is the QtWebEngineProc whose
# parent is another QtWebEngineProc; the idle zygotes' parent is plex-bin.
ui_alive() {
    local -a pids
    # A zombie renderer is a dead one; ignore state Z when deciding whether
    # the UI process tree is still alive.
    mapfile -t pids < <(ps -eo pid=,stat=,comm= | awk '$3=="QtWebEngineProc" && substr($2,1,1)!="Z" {print $1}')
    ((${#pids[@]})) || return 1
    local list=" ${pids[*]} "
    local pid ppid
    for pid in "${pids[@]}"; do
        ppid=$(ps -o ppid= -p "$pid" 2>/dev/null | tr -d ' ')
        [[ -n $ppid ]] || continue
        case "$list" in
            *" $ppid "*) return 0 ;;
        esac
    done
    return 1
}

# setsid put flatpak and everything it starts in one process group, so a
# single group signal reaches Plex, bwrap and QtWebEngine. Wait for the whole
# group, not just its leader: bwrap can exit on TERM while Plex is still
# alive. TERM first, then KILL the group after the grace.
stop_app() {
    local pid=${1:-}
    [[ -n $pid ]] || return 0
    kill -TERM -- "-$pid" 2>/dev/null || true
    local i
    for ((i = 0; i < STOP_GRACE * 10; i++)); do
        kill -0 -- "-$pid" 2>/dev/null || return 0
        sleep 0.1
    done
    kill -KILL -- "-$pid" 2>/dev/null || true
    for ((i = 0; i < 50; i++)); do
        kill -0 -- "-$pid" 2>/dev/null || return 0
        sleep 0.1
    done
    return 1
}

# Any Plex process outside the stopped group would overlap the next instance.
# KILL them and say so before starting Plex again.
kill_stragglers() {
    local -a pids
    mapfile -t pids < <(ps -eo pid=,comm= | awk '$2=="Plex" || $2=="plex-bin" || $2=="QtWebEngineProc" {print $1}')
    ((${#pids[@]})) || return 0
    log "killing leftover Plex process(es): ${pids[*]}"
    kill -KILL "${pids[@]}" 2>/dev/null || true
    local i
    for ((i = 0; i < 50; i++)); do
        mapfile -t pids < <(ps -eo pid=,comm= | awk '$2=="Plex" || $2=="plex-bin" || $2=="QtWebEngineProc" {print $1}')
        ((${#pids[@]})) || return 0
        sleep 0.1
    done
    log "Plex process(es) still present after KILL: ${pids[*]}"
    return 1
}

app_pid() {
    local pid
    pid=$(cat "$PIDFILE" 2>/dev/null || true)
    printf '%s\n' "${pid:-$plex_pid}"
}

on_term() {
    trap - TERM INT
    if [[ -n ${sleeper:-} ]]; then
        kill "$sleeper" 2>/dev/null || true
        wait "$sleeper" 2>/dev/null || true
        sleeper=
    fi
    local pid
    pid=$(app_pid)
    stop_app "$pid" || true
    if [[ -n ${watcher:-} ]]; then
        wait "$watcher" 2>/dev/null || true
    fi
    rm -f "$PIDFILE" "$STATUSFILE"
    exit 143
}
trap on_term TERM INT

start_app() {
    rm -f "$PIDFILE" "$STATUSFILE"
    # The subshell waits on Plex and writes its exact status. The main shell
    # never uses wait -n, so Plex and a timer exiting together cannot lose
    # Plex's code.
    (
        setsid "${PLEX_CMD[@]}" &
        child=$!
        printf '%s\n' "$child" > "$PIDFILE"
        if wait "$child"; then status=0; else status=$?; fi
        printf '%s\n' "$status" > "$STATUSFILE"
    ) &
    watcher=$!
    local i
    for ((i = 0; i < 50; i++)); do
        [[ -s $PIDFILE ]] && break
        sleep 0.01
    done
    plex_pid=$(cat "$PIDFILE" 2>/dev/null || true)
    ui_seen=0
    missing=0
}

recover() {
    local now count
    now=$(date +%s)
    local kept=()
    for count in "${recoveries[@]}"; do
        if ((now - count < RECOVER_WINDOW)); then
            kept+=("$count")
        fi
    done
    recoveries=("${kept[@]}")
    local pid
    pid=$(app_pid)
    if ((${#recoveries[@]} >= MAX_RECOVERIES)); then
        log "Plex UI still missing; ${#recoveries[@]} recoveries in ${RECOVER_WINDOW}s, giving up so the TV returns home"
        stop_app "$pid" || true
        if [[ -n ${watcher:-} ]]; then wait "$watcher" 2>/dev/null || true; fi
        rm -f "$PIDFILE" "$STATUSFILE"
        exit 1
    fi
    recoveries+=("$now")
    log "Plex UI process missing for ${MISSING_CHECKS} checks; restarting Plex (${#recoveries[@]}/${MAX_RECOVERIES} in ${RECOVER_WINDOW}s)"
    stop_app "$pid" || true
    if [[ -n ${watcher:-} ]]; then wait "$watcher" 2>/dev/null || true; fi
    if ! kill_stragglers; then
        log "could not clear Plex processes; not starting another instance"
        exit 1
    fi
    start_app
}

# Playback froze for a fraction of a second when Plex's sound ran dry ("Audio
# device underrun detected" in its log, frames dropped at the same moment). Too
# little sound buffered is the likely cause, so keep more ready. Each key is
# added only if no line mentions it, active or commented out: the user's choice
# wins. New lines go at the top, because appended ones would land inside a
# user's last [profile]. A failure here only logs; Plex must start regardless.
MPV_CONF=$HOME/.var/app/tv.plex.PlexHTPC/data/plex/mpv.conf

ensure_mpv_buffers() {
    local conf=$MPV_CONF dir tmp key line
    local -a add=()
    dir=$(dirname -- "$conf")
    if [[ -L $conf ]]; then
        log "mpv.conf is a symlink; leaving it alone"
        return 0
    fi
    if [[ -e $conf && ( ! -f $conf || ! -w $conf ) ]]; then
        log "mpv.conf is not a writable file; leaving it alone"
        return 0
    fi
    if [[ ! -e $conf ]]; then
        mkdir -p -- "$dir" || return 1
        : > "$conf" || return 1
    fi
    for line in "pulse-buffer=500" "audio-buffer=1.0"; do
        key=${line%%=*}
        if ! grep -Eq "^[[:space:]]*#*[[:space:]]*(--)?${key}[[:space:]]*=" "$conf"; then
            add+=("$line")
        fi
    done
    ((${#add[@]})) || return 0
    tmp=$(mktemp -- "$dir/.mpv.conf.XXXXXX") || return 1
    {
        echo "# Couchdogs: keep more sound ready, so playback is less likely to freeze briefly." &&
            echo "# Change a line or put # before it to choose differently; it is not added back." &&
            printf '%s\n' "${add[@]}" && cat -- "$conf"
    } > "$tmp" || { rm -f -- "$tmp"; return 1; }
    chmod --reference="$conf" -- "$tmp" 2>/dev/null || true
    chown --reference="$conf" -- "$tmp" 2>/dev/null || true
    mv -f -- "$tmp" "$conf" || { rm -f -- "$tmp"; return 1; }
}

if ! ensure_mpv_buffers; then
    log "could not update mpv.conf; starting Plex without it"
fi

start_app
tick=0
while :; do
    if [[ -s $STATUSFILE ]]; then
        status=$(cat "$STATUSFILE")
        rm -f "$PIDFILE" "$STATUSFILE"
        exit "$status"
    fi
    if ((tick % UI_TICKS == 0)); then
        if ((ui_seen == 0)); then
            if ui_alive; then
                ui_seen=1
            fi
        elif ui_alive; then
            missing=0
        else
            missing=$((missing + 1))
            if ((missing >= MISSING_CHECKS)); then
                recover
                continue
            fi
        fi
    fi
    tick=$((tick + 1))
    sleep "$TICK" &
    sleeper=$!
    wait "$sleeper" 2>/dev/null || true
    sleeper=
done
