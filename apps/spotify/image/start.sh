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

exec /opt/spotify/bin/spotify "$@"
