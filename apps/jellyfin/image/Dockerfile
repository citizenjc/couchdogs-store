# syntax=docker/dockerfile:1
# Couchdogs Jellyfin image (couchdogs-jellyfin:local): Jellyfin Desktop
# (github.com/jellyfin/jellyfin-desktop, GPL-2.0) from Flathub, the Linux
# build the project ships. Same method as our Plex image (after Wildlife's,
# Games on Whales, MIT, github.com/games-on-whales/gow at c6f3f3d): system
# flatpak, unprivileged bwrap, the app and its runtime pinned to Flathub
# commits.
FROM couchdogs-base:local

# Fedora's version string really is "1.19.0^really1.18.4" (a rollback build).
# xwininfo reads the screen's size for the scale in start.sh.
RUN dnf -y install "flatpak-1.19.0^really1.18.4-1.fc45" xwininfo \
    && dnf clean all

# Commits read from https://dl.flathub.org/repo/refs/heads/ on 2026-12-14:
# app/org.jellyfin.JellyfinDesktop/x86_64/stable (2.1.0-pre2, the stable
# branch's published build) and runtime/org.kde.Platform/x86_64/6.11.
# Flathub signs its commits with GPG, so the commit pin is the content check.
# Update both together.
ARG JELLYFIN_COMMIT=4793f9c6a7dd8940bf3829294313521850c9d17bdaedc0f989c1dcc034d42b13
ARG KDE_COMMIT=2c059c881e5059ea801dc963cc970b83d775de03b98e9f570b31790e1f92ab5d
RUN <<'EOF2'
#!/bin/bash
set -euo pipefail
flatpak remote-add --system --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo
flatpak install --system -y --noninteractive flathub org.jellyfin.JellyfinDesktop//stable
# Without static deltas: Flathub does not keep them for older commits. In CI
# one broke off mid-download and the other was gone (404), 2026-12-26.
flatpak update --system -y --noninteractive --no-static-deltas --commit="$JELLYFIN_COMMIT" org.jellyfin.JellyfinDesktop//stable
flatpak update --system -y --noninteractive --no-static-deltas --commit="$KDE_COMMIT" org.kde.Platform//6.11
[[ $(flatpak info --system --show-commit org.jellyfin.JellyfinDesktop//stable) == "$JELLYFIN_COMMIT" ]]
[[ $(flatpak info --system --show-commit org.kde.Platform//6.11) == "$KDE_COMMIT" ]]
EOF2

COPY --chmod=755 start.sh /usr/local/bin/couchdogs-start

# The third-party notice (ADR 0045). The base wrote one before the Flatpak was
# installed, so run the tool again as the last build step to list Jellyfin
# Desktop and its runtime, commits and manifests included.
RUN couchdogs-notice
CMD ["/usr/local/bin/couchdogs-start"]
