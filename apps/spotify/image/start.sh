#!/bin/bash
# Starts Spotify (the snap Flathub pins, unpacked under /opt/spotify by the
# image) as an X11 client of the screen container's Gamescope. Gamescope shows
# it full screen; the client has no TV mode of its own, so the household
# mostly drives it from a phone through Spotify Connect (the TV shows up as a
# device while Spotify is open).
#
# Flathub's spotify-bin wrapper is not copied: its LD_PRELOAD only renames the
# tray icon and its URI handling exists to reuse a desktop session, neither of
# which a TV uses. The one part that matters, the config folder it creates
# before the first start, is done here.
set -euo pipefail

if [[ -z ${DISPLAY:-} ]]; then
    echo "couchdogs: DISPLAY is not set, Spotify needs the screen's X server" >&2
    exit 1
fi

# Spotify does not save its proxy settings when its config folder is missing
# on the first start (the Flathub wrapper creates it for the same reason).
mkdir -p "${XDG_CONFIG_HOME:-$HOME/.config}/spotify"

# A private session bus, as apps/steam does. Without one the client waits on
# D-Bus calls before its first paint and never maps its window: on a virtual
# display it stayed unmapped for 60 s with DBUS_SESSION_BUS_ADDRESS=disabled:,
# and was on screen in 5 s under dbus-run-session (2026-11-28). On the TV
# that looked like a frozen screen.
# Chromium does not scale itself to a TV: on a 4K screen the desktop layout
# came out a quarter of the size and unreadable from the couch. Scale to the
# screen as if it were 1080p (1 on a 1080p TV, 2 on 4K), read from X.
height=$(xwininfo -root | awk '/Height:/ {print $2}')
scale=$(awk -v h="${height:-1080}" 'BEGIN { s = h / 1080; if (s < 1) s = 1; printf "%.2f", s }')

exec dbus-run-session -- /opt/spotify/bin/spotify --force-device-scale-factor="$scale" "$@"
