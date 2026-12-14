# syntax=docker/dockerfile:1
# Couchdogs Plex image (couchdogs-plex:local): Plex HTPC from Flathub, the
# only Linux build Plex ships. Method after Wildlife's Plex image (Games on
# Whales, MIT, github.com/games-on-whales/gow apps/plex at c6f3f3d): system
# flatpak. Unlike Wildlife, bwrap stays unprivileged: Fedora's bwrap refuses
# setuid ("setuid use of bubblewrap is not supported"); the recipe gives the
# container what unprivileged bwrap needs. Both the app and its runtime are
# pinned to a Flathub commit.
FROM couchdogs-base:local

# Fedora's version string really is "1.19.0^really1.18.4" (a rollback build).
RUN dnf -y install "flatpak-1.19.0^really1.18.4-1.fc45" \
    && dnf clean all

# Commits read from https://dl.flathub.org/repo/refs/heads/ on 2026-11-14:
# app/tv.plex.PlexHTPC/x86_64/stable (1.70.1.303) and
# runtime/org.freedesktop.Platform/x86_64/23.08. Flathub signs its commits
# with GPG, so the commit pin is the content check. Update both together.
ARG PLEX_COMMIT=fe71a2cc809547a884e8489ebe321ae4536bfad56b1a54221a881af975b52f79
ARG PLATFORM_COMMIT=065c61a337f78034498ad18e2707dacb6852823b150488b9f5c95e1548f70ab5
RUN <<'EOF2'
#!/bin/bash
set -euo pipefail
flatpak remote-add --system --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo
flatpak install --system -y --noninteractive flathub tv.plex.PlexHTPC//stable
flatpak update --system -y --noninteractive --commit="$PLEX_COMMIT" tv.plex.PlexHTPC//stable
flatpak update --system -y --noninteractive --commit="$PLATFORM_COMMIT" org.freedesktop.Platform//23.08
[[ $(flatpak info --system --show-commit tv.plex.PlexHTPC//stable) == "$PLEX_COMMIT" ]]
[[ $(flatpak info --system --show-commit org.freedesktop.Platform//23.08) == "$PLATFORM_COMMIT" ]]

# Plex's launcher exports LIBVA_DRIVERS_PATH=<app>/lib/dri (the string is in
# its Plex launcher), so an --env cannot override it. Put the runtime's
# radeonsi driver and the libraries it needs where that export looks. The
# targets are runtime paths inside the sandbox, not paths in this build root.
app=/var/lib/flatpak/app/tv.plex.PlexHTPC/x86_64/stable/active/files
install -d "$app/lib/dri"
for lib in libgallium-25.0.7.so libLLVM-17.so libdrm.so.2 libdrm_amdgpu.so.1 libdrm_intel.so.1; do
    ln -sf "/usr/lib/x86_64-linux-gnu/GL/default/lib/$lib" "$app/lib/$lib"
done
ln -sf ../libgallium-25.0.7.so "$app/lib/dri/radeonsi_drv_video.so"
EOF2

COPY --chmod=755 start.sh /usr/local/bin/couchdogs-start
CMD ["/usr/local/bin/couchdogs-start"]
