#!/bin/bash
# Starts RTP Play as an X11 client of the screen container's Gamescope (DISPLAY
# comes from the runner). The app fetches RTP's pages and guide through
# Electron's main process, plays clear HLS with its vendored hls.js and
# protected Widevine DASH with shaka-player. Only a profile folder, the GPU and
# the sound socket are needed. The profile is ~/.config/RTP Play (the app's
# productName), and ECS installs the Widevine CDM under its WidevineCdm folder
# there, so the first-launch download survives later launches.
set -euo pipefail

if [[ -z ${DISPLAY:-} ]]; then
    echo "couchdogs: DISPLAY is not set, RTP Play needs the screen's X server" >&2
    exit 1
fi

# --no-sandbox: Chromium's sandbox needs user namespaces or a setuid helper,
# and the app container has neither (Docker's default seccomp profile). The
# container is the boundary then: RTP's pages run as retro in a container with
# only the profile folder, the GPU and the sound socket.
# --autoplay-policy: changing channels is a key press, but a stream that starts
# a fraction later must still play without a second gesture.
exec /opt/rtp-play/electron/electron --no-sandbox \
    --autoplay-policy=no-user-gesture-required \
    /opt/rtp-play/app "$@"
