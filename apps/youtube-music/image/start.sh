#!/bin/bash
# Starts VacuumTube as an X11 client of the screen container's Gamescope
# (DISPLAY comes from the runner), opening YouTube Music's TV layout. Settings
# and the sign-in live in ~/.config/VacuumTube, on the profile folder.
#
# music.youtube.com/tv is not linked from YouTube Music's normal site; it is
# the leanback layout Google serves when the user agent is a TV. VacuumTube
# hardcodes youtube.com/tv, so this image patches in --url (see
# vacuumtube-music.patch) and keeps VacuumTube's own TV user agent.
set -euo pipefail

if [[ -z ${DISPLAY:-} ]]; then
    echo "couchdogs: DISPLAY is not set, VacuumTube needs the screen's X server" >&2
    exit 1
fi

# --no-sandbox: Chromium's sandbox needs user namespaces or a setuid helper,
# and the app container has neither (Docker's default seccomp profile). The
# container is the boundary then: the page runs as retro in a container with
# only the profile folder, the GPU and the sound socket.
# --fullscreen is forced, so leaving full screen is not remembered.
exec /opt/vacuumtube/vacuumtube --fullscreen --no-sandbox \
    --url https://music.youtube.com/tv "$@"
