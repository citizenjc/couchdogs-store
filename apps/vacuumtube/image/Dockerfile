# syntax=docker/dockerfile:1
# Couchdogs YouTube image (couchdogs-vacuumtube:local): VacuumTube
# (github.com/shy1132/VacuumTube, MIT), an Electron wrapper of YouTube's TV
# interface with controller support built in. The release's unpacked Linux
# tree, pinned by version and checked by hash: no Flatpak, no FUSE, and an
# install that is not an AppImage or Flatpak never updates itself
# (src/updater.js calls it a "package").
FROM couchdogs-base:local

# What Electron's Chromium loads from the system (the tree brings its own
# ffmpeg and Vulkan loader). The build fails below if anything is missing.
RUN dnf -y install \
        nss nspr atk at-spi2-atk at-spi2-core cups-libs gtk3 pango cairo \
        libdrm libxshmfence libXcomposite libXdamage libXfixes libXtst \
        libXScrnSaver expat dbus-libs alsa-lib \
    && dnf clean all

# v2.1.0, VacuumTube-x64.tar.gz; the hash equals the digest GitHub lists.
RUN <<'EOF2'
#!/bin/bash
set -euo pipefail
work=$(mktemp -d)
cd "$work"
curl -fsSL --retry 5 -o vt.tar.gz https://github.com/shy1132/VacuumTube/releases/download/v2.1.0/VacuumTube-x64.tar.gz
echo "34a373d6de7ade98b18516905dc6a4800c26c8c9e20a254d633cd55931f63f3f  vt.tar.gz" | sha256sum -c -
tar xzf vt.tar.gz
mv VacuumTube-x64 /opt/vacuumtube
# chrome-sandbox is never used (the app runs with --no-sandbox), so it stays
# without its setuid bit.
chmod -R a+rX /opt/vacuumtube
missing=$(ldd /opt/vacuumtube/vacuumtube | grep 'not found' || true)
[[ -z $missing ]] || { echo "missing libraries: $missing" >&2; exit 1; }
cd /
rm -rf "$work"
EOF2

COPY --chmod=755 start.sh /usr/local/bin/couchdogs-start

# The third-party notice (ADR 0045). Electron's and Chromium's texts are in the
# release tree; VacuumTube's own MIT text comes from its release tag. The base
# ran the tool, but this image adds /opt/vacuumtube, so it runs again last.
COPY --chmod=644 third-party.yaml /usr/share/licenses/couchdogs/third-party.yaml
ADD --checksum=sha256:298749dc21f7c3747cef0f15ce93e7d2c275a47af6f860377c310858f15e315a https://raw.githubusercontent.com/shy1132/VacuumTube/v2.1.0/LICENSE /usr/share/licenses/couchdogs/vacuumtube-LICENSE
RUN couchdogs-notice
CMD ["/usr/local/bin/couchdogs-start"]
