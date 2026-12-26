#!/bin/bash
# Starts Jellyfin Desktop (flatpak, system install) in TV mode as an X11
# client of the screen container's Gamescope (DISPLAY comes from the runner).
set -euo pipefail

if [[ -z ${DISPLAY:-} ]]; then
    echo "couchdogs: DISPLAY is not set, Jellyfin needs the screen's X server" >&2
    exit 1
fi

# flatpak finds the app's desktop data through the system exports.
export XDG_DATA_DIRS=/var/lib/flatpak/exports/share:/usr/local/share:/usr/share
# --device=input: the Flathub build only asks for the GPU, so the pad's
# /dev/input node would not be in its sandbox (jellyfin-desktop issue #237).
# --platform xcb: the screen has an X server only.
# QTWEBENGINE_DISABLE_SANDBOX: in a Flatpak, Qt WebEngine starts its renderers
# through the Flatpak portal over the session bus; neither exists here, and
# Chromium then stops itself at start (exit 133, tried on the host). The
# container and Flatpak's own bwrap stay the boundary.
# --scale-factor: the app does not size itself to a TV; on the 4K screen the
# server page came out at half size and unreadable from the couch (2026-12-26).
# Scale as if the screen were 1080p (1 on a 1080p TV, 2 on 4K), read from X.
# Without a size it stays at 1.
height=$(xwininfo -root 2>/dev/null | awk '/Height:/ {print $2}' || true)
scale=$(awk -v h="${height:-1080}" 'BEGIN { s = h / 1080; if (s < 1) s = 1; printf "%.2f", s }')
exec flatpak run --branch=stable --arch=x86_64 --device=input \
    --env=QTWEBENGINE_DISABLE_SANDBOX=1 org.jellyfin.JellyfinDesktop \
    --tv --fullscreen --platform xcb --scale-factor "$scale" "$@"
