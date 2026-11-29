# syntax=docker/dockerfile:1
# Couchdogs YouTube Music image (couchdogs-youtube-music:local): VacuumTube
# (github.com/shy1132/VacuumTube, MIT), the same pinned release as
# apps/vacuumtube, opened at https://music.youtube.com with a desktop Chrome
# identity, Google's consent cookie and Couchdogs' pad layer (spatial focus
# over the page, not a TV overlay). The release hardcodes youtube.com/tv, so
# vacuumtube-music.patch makes the start URL a --url option (default unchanged)
# and, on the Music host, loads only the preload modules that apply there.
# The release's app.asar is unpacked to resources/app (Electron runs that too)
# and patched at build time; nothing is built from source.
FROM couchdogs-base:local

# What Electron's Chromium loads from the system (the tree brings its own
# ffmpeg and Vulkan loader). The build fails at the ldd check if a library is
# missing.
RUN dnf -y install \
        nss nspr atk at-spi2-atk at-spi2-core cups-libs gtk3 pango cairo \
        libdrm libxshmfence libXcomposite libXdamage libXfixes libXtst \
        libXScrnSaver expat dbus-libs alsa-lib \
    && dnf clean all

# v2.1.0, VacuumTube-x64.tar.gz; the hash equals the digest GitHub lists and
# the one apps/vacuumtube pins, so the two apps share one release tree.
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

# Unpack app.asar with the release's own Electron as Node, so the image needs
# no extra runtime, then apply the URL/preload patch and drop the archive:
# Electron runs resources/app when resources/app.asar is absent. patch is
# installed and removed in this one layer, so it does not stay in the image.
COPY --chmod=755 extract-asar.js /tmp/extract-asar.js
COPY --chmod=644 vacuumtube-music.patch /tmp/vacuumtube-music.patch
RUN <<'EOF2'
#!/bin/bash
set -euo pipefail
dnf -y install patch
ELECTRON_RUN_AS_NODE=1 /opt/vacuumtube/vacuumtube /tmp/extract-asar.js \
    /opt/vacuumtube/resources/app.asar /opt/vacuumtube/resources/app
rm /opt/vacuumtube/resources/app.asar
patch -p1 -d /opt/vacuumtube/resources/app < /tmp/vacuumtube-music.patch
rm /tmp/extract-asar.js /tmp/vacuumtube-music.patch
dnf -y remove patch
dnf clean all
chmod -R a+rX /opt/vacuumtube
EOF2

COPY --chmod=755 start.sh /usr/local/bin/couchdogs-start

# The third-party notice (ADR 0045). Electron's and Chromium's texts are in the
# release tree; VacuumTube's own MIT text comes from its release tag. The base
# ran the tool, but this image adds /opt/vacuumtube, so it runs again last.
COPY --chmod=644 third-party.yaml /usr/share/licenses/couchdogs/third-party.yaml
ADD --checksum=sha256:298749dc21f7c3747cef0f15ce93e7d2c275a47af6f860377c310858f15e315a https://raw.githubusercontent.com/shy1132/VacuumTube/v2.1.0/LICENSE /usr/share/licenses/couchdogs/vacuumtube-LICENSE
RUN couchdogs-notice
CMD ["/usr/local/bin/couchdogs-start"]
