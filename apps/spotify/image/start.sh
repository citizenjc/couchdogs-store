#!/bin/bash
# Starts Spotify (flatpak, system install) as an X11 client of the screen
# container's Gamescope. Gamescope shows it full screen; the client has no TV
# mode of its own, so the household mostly drives it from a phone through
# Spotify Connect (the TV shows up as a device while Spotify is open).
set -euo pipefail

if [[ -z ${DISPLAY:-} ]]; then
    echo "couchdogs: DISPLAY is not set, Spotify needs the screen's X server" >&2
    exit 1
fi

# flatpak finds the app's desktop data through the system exports.
export XDG_DATA_DIRS=/var/lib/flatpak/exports/share:/usr/local/share:/usr/share
exec flatpak run --branch=stable --arch=x86_64 com.spotify.Client "$@"
