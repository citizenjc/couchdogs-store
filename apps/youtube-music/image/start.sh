#!/bin/bash
# Starts VacuumTube as an X11 client of the screen container's Gamescope
# (DISPLAY comes from the runner), opening the real desktop music.youtube.com.
# Settings and the Google sign-in live in ~/.config/VacuumTube, on the profile
# folder.
#
# Music is the desktop site, not YouTube TV: VacuumTube hardcodes the TV URL,
# so vacuumtube-music.patch makes the start URL a --url option and, on the
# Music host, loads the desktop identity, the consent cookie and Couchdogs'
# pad layer. Zoom and full screen are set by the patch and these flags.
set -euo pipefail

if [[ -z ${DISPLAY:-} ]]; then
    echo "couchdogs: DISPLAY is not set, VacuumTube needs the screen's X server" >&2
    exit 1
fi

# --no-sandbox: Chromium's sandbox needs user namespaces or a setuid helper,
# and the app container has neither (Docker's default seccomp profile). The
# container is the boundary then: the page runs as retro in a container with
# only the profile folder, the GPU and the sound socket.
# --fullscreen and no decorations: Gamescope shows the window edge to edge.
# --fullscreen is forced, so leaving full screen is not remembered.
exec /opt/vacuumtube/vacuumtube --fullscreen --no-sandbox \
    --no-window-decorations --url https://music.youtube.com "$@"
