# syntax=docker/dockerfile:1
# Couchdogs Spotify image (couchdogs-spotify:local): Spotify from Flathub
# (com.spotify.Client, a community package of Spotify's own Linux client).
# Same method as apps/plex: system flatpak, unprivileged bwrap, app and
# runtime pinned to a Flathub commit.
FROM couchdogs-base:local

# Fedora's version string really is "1.19.0^really1.18.4" (a rollback build).
RUN dnf -y install "flatpak-1.19.0^really1.18.4-1.fc45" \
    && dnf clean all

# Commits read from https://dl.flathub.org/repo/refs/heads/ on 2026-11-28:
# app/com.spotify.Client/x86_64/stable (manifest then: Spotify snap revision
# 99) and runtime/org.freedesktop.Platform/x86_64/25.08. Flathub signs its
# commits with GPG, so the commit pin is the content check. The client itself
# is extra-data: flatpak downloads Spotify's snap at install time and checks
# it against the sha256 in the manifest. Update both commits together.
ARG SPOTIFY_COMMIT=c220ff3a3fea1408ad4d5133d692eacaa1ac2399ff0d3a20a56c5292cd991f8d
ARG PLATFORM_COMMIT=d7954c51f78a8b34e20a4d01942bd7b4881982cb5563371b3cec9c9b4134ebef
RUN <<'EOF2'
#!/bin/bash
set -euo pipefail
flatpak remote-add --system --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo
flatpak install --system -y --noninteractive flathub com.spotify.Client//stable
flatpak update --system -y --noninteractive --commit="$SPOTIFY_COMMIT" com.spotify.Client//stable
flatpak update --system -y --noninteractive --commit="$PLATFORM_COMMIT" org.freedesktop.Platform//25.08
[[ $(flatpak info --system --show-commit com.spotify.Client//stable) == "$SPOTIFY_COMMIT" ]]
[[ $(flatpak info --system --show-commit org.freedesktop.Platform//25.08) == "$PLATFORM_COMMIT" ]]
EOF2

COPY --chmod=755 start.sh /usr/local/bin/couchdogs-start
CMD ["/usr/local/bin/couchdogs-start"]
