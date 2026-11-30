# syntax=docker/dockerfile:1
# Couchdogs RTP Play image (couchdogs-rtp-play:local): our own Electron app for
# RTP Play's live channels and guide (github.com/citizenjc/couchdogs-rtp-play,
# MIT). Electron is castLabs' Electron for Content Security, pinned by tag and
# checked by sha256, so protected Widevine episodes play; the app comes from a
# pinned release tarball. Nothing is installed with npm. The one runtime
# download is Google's Widevine CDM: ECS fetches it on first launch, not baked
# in, and it lands in the Electron profile, which the runner keeps.
FROM couchdogs-base:local

# What Electron's Chromium loads from the system (the release tree brings its
# own ffmpeg and Vulkan loader). unzip unpacks the official Electron archive.
# The ldd check below fails the build if a library is missing.
RUN dnf -y install \
        nss nspr atk at-spi2-atk at-spi2-core cups-libs gtk3 pango cairo \
        libdrm libxshmfence libXcomposite libXdamage libXfixes libXtst \
        libXScrnSaver expat dbus-libs alsa-lib unzip \
    && dnf clean all

# castLabs Electron for Content Security 45.2.1+wvcus, the linux-x64 zip of
# electron-v45.2.1+wvcus. The sha256 is that release's SHASUMS256.txt line for
# this asset (read 2026-11-30). The zip has no CDM: ECS's components.whenReady()
# downloads Google's Widevine CDM at first launch into the Electron profile
# (~/.config/RTP Play/WidevineCdm), which lives on the app's profile folder.
RUN <<'EOF2'
#!/bin/bash
set -euo pipefail
work=$(mktemp -d)
cd "$work"
curl -fsSL --retry 5 -o electron.zip \
    'https://github.com/castlabs/electron-releases/releases/download/v45.2.1%2Bwvcus/electron-v45.2.1%2Bwvcus-linux-x64.zip'
echo "18953cdab1cdc2499f9b0089f85d069559bf992145008a40aacd0d7714b97960  electron.zip" | sha256sum -c -
mkdir -p /opt/rtp-play/electron
unzip -q electron.zip -d /opt/rtp-play/electron
chmod -R a+rX /opt/rtp-play/electron
missing=$(ldd /opt/rtp-play/electron/electron | grep 'not found' || true)
[[ -z $missing ]] || { echo "missing libraries: $missing" >&2; exit 1; }
cd /
rm -rf "$work"
EOF2

# The app's release asset, built by scripts/release.sh in citizenjc/couchdogs-rtp-play
# (reproducible: the same commit gives the same sha256). A new app release means
# a new version, URL and hash here.
ARG RTP_PLAY_VERSION=0.6.0
ARG RTP_PLAY_URL=https://github.com/citizenjc/couchdogs-rtp-play/releases/download/v0.6.0/couchdogs-rtp-play-0.6.0.tar.gz
ARG RTP_PLAY_SHA256=7c1f8d641ecf54c498c92262c3af2e3f8e7e11e1a19bb11e238987aad8faa027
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
# hls.js, shaka-player and Quicksand carry their own licence texts in the app
# tree; the notice expects a path it can list.
cp /opt/rtp-play/app/app/vendor/hls.js/LICENSE /usr/share/licenses/couchdogs/hls.js-LICENSE
cp /opt/rtp-play/app/app/vendor/shaka-player/LICENSE /usr/share/licenses/couchdogs/shaka-player-LICENSE
cp /opt/rtp-play/app/app/vendor/Quicksand-OFL.txt /usr/share/licenses/couchdogs/Quicksand-OFL.txt
cd /
rm -rf "$work"
EOF2

COPY --chmod=755 start.sh /usr/local/bin/couchdogs-start

# The third-party notice (ADR 0045). Electron's and Chromium's texts are in the
# release tree; hls.js's, shaka-player's and Quicksand's come from the app
# tarball above. The base ran the tool, but this image adds /opt/rtp-play, so
# it runs again last.
COPY --chmod=644 third-party.yaml /usr/share/licenses/couchdogs/third-party.yaml
RUN couchdogs-notice
CMD ["/usr/local/bin/couchdogs-start"]
