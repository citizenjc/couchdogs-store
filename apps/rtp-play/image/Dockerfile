# syntax=docker/dockerfile:1
# Couchdogs RTP Play image (couchdogs-rtp-play:local): our own Electron app for
# RTP Play's live channels and guide (github.com/citizenjc/couchdogs-rtp-play,
# MIT). Electron comes from its official release, pinned by version and checked
# by sha256; the app comes from a pinned release tarball. Nothing is installed
# with npm, at build time or at run time.
FROM couchdogs-base:local

# What Electron's Chromium loads from the system (the release tree brings its
# own ffmpeg and Vulkan loader). unzip unpacks the official Electron archive.
# The ldd check below fails the build if a library is missing.
RUN dnf -y install \
        nss nspr atk at-spi2-atk at-spi2-core cups-libs gtk3 pango cairo \
        libdrm libxshmfence libXcomposite libXdamage libXfixes libXtst \
        libXScrnSaver expat dbus-libs alsa-lib unzip \
    && dnf clean all

# Electron 45.3.2, electron-v45.3.2-linux-x64.zip. The sha256 is the official
# SHASUMS256.txt line for this asset (read 2026-11-28), the same release the
# YouTube app's VacuumTube tree carries.
RUN <<'EOF2'
#!/bin/bash
set -euo pipefail
work=$(mktemp -d)
cd "$work"
curl -fsSL --retry 5 -o electron.zip \
    https://github.com/electron/electron/releases/download/v45.3.2/electron-v45.3.2-linux-x64.zip
echo "0ae270dcca192d2f0a0e2be585307a2460f59303d76b7d19171fc6442d72a829  electron.zip" | sha256sum -c -
mkdir -p /opt/rtp-play/electron
unzip -q electron.zip -d /opt/rtp-play/electron
chmod -R a+rX /opt/rtp-play/electron
missing=$(ldd /opt/rtp-play/electron/electron | grep 'not found' || true)
[[ -z $missing ]] || { echo "missing libraries: $missing" >&2; exit 1; }
cd /
rm -rf "$work"
EOF2

# TODO: the citizenjc/couchdogs-rtp-play GitHub release does not exist yet.
# When the orchestrator publishes the first release, set RTP_PLAY_VERSION to
# its tag, RTP_PLAY_URL to that release's couchdogs-rtp-play-<version>.tar.gz
# asset, and RTP_PLAY_SHA256 to the sha256 that scripts/release.sh printed for
# that tarball in the app repo. Until then this image cannot build, which is
# why the store branch is not pushed.
ARG RTP_PLAY_VERSION=0.1.0
ARG RTP_PLAY_URL=https://github.com/citizenjc/couchdogs-rtp-play/releases/download/v0.1.0/couchdogs-rtp-play-0.1.0.tar.gz
ARG RTP_PLAY_SHA256=0000000000000000000000000000000000000000000000000000000000000000
RUN <<'EOF2'
#!/bin/bash
set -euo pipefail
work=$(mktemp -d)
cd "$work"
curl -fsSL --retry 5 -o app.tar.gz "$RTP_PLAY_URL"
echo "$RTP_PLAY_SHA256  app.tar.gz" | sha256sum -c -
tar xzf app.tar.gz
mv couchdogs-rtp-play /opt/rtp-play/app
chmod -R a+rX /opt/rtp-play/app
# hls.js and Quicksand carry their own licence texts in the app tree; the
# notice expects a path it can list.
cp /opt/rtp-play/app/app/vendor/hls.js/LICENSE /usr/share/licenses/couchdogs/hls.js-LICENSE
cp /opt/rtp-play/app/app/vendor/Quicksand-OFL.txt /usr/share/licenses/couchdogs/Quicksand-OFL.txt
cd /
rm -rf "$work"
EOF2

COPY --chmod=755 start.sh /usr/local/bin/couchdogs-start

# The third-party notice (ADR 0045). Electron's and Chromium's texts are in the
# release tree; hls.js's and Quicksand's come from the app tarball above. The
# base ran the tool, but this image adds /opt/rtp-play, so it runs again last.
COPY --chmod=644 third-party.yaml /usr/share/licenses/couchdogs/third-party.yaml
RUN couchdogs-notice
CMD ["/usr/local/bin/couchdogs-start"]
