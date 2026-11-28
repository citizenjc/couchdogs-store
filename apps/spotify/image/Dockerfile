# syntax=docker/dockerfile:1
# Couchdogs Spotify image (couchdogs-spotify:local): Spotify's own Linux
# client, unpacked from the snap that Flathub's com.spotify.Client manifest
# pins (github.com/flathub/com.spotify.Client at a3afae1), the same way that
# manifest's apply_extra does. There is no Flatpak here: com.spotify.Client is
# an extra-data app, so flatpak downloads the snap at install time and runs
# apply_extra inside bwrap, and Docker's build sandbox refuses the user
# namespace bwrap needs. Fetching the pinned file and unpacking it in the
# image gives the same client without a sandbox.
FROM couchdogs-base:local

# What the client loads from the system. libcef.so, bundled in the snap, links
# GTK, NSS, the AT-SPI bridge and the ayatana tray libraries Flathub builds
# from shared-modules; the rest are the packages those pull in by soname.
# ffmpeg-free is the libavcodec/librvorbis the deb recommends for local files.
# dbus-daemon for dbus-run-session in start.sh: without a session bus the
# client never maps its window (measured on the host 2026-11-28). xwininfo
# reads the screen's height for the scale in start.sh, and xdotool sizes the
# window to the screen.
# The build fails at the ldd check below if anything is still missing.
RUN dnf -y install \
        squashfs-tools gtk3 nss nspr atk at-spi2-atk at-spi2-core cups-libs \
        dbus-libs alsa-lib libatomic libXcomposite libXdamage libXfixes \
        libXrandr libxkbcommon libdbusmenu-gtk3 libayatana-appindicator-gtk3 \
        xdg-utils ffmpeg-free dbus-daemon xwininfo xdotool \
    && dnf clean all

# The snap Flathub's manifest at a3afae1 pins: appdata says 1.2.95.453, snap
# revision 99. Flathub signs the commit and checks the file by this sha256;
# the same check runs here before anything is unpacked. Update both together
# with the manifest.
ARG SPOTIFY_SNAP_URL=https://api.snapcraft.io/api/v1/snaps/download/pOBIoZ2LrCB3rDohMxoYGnbN14EHOgD7_99.snap
ARG SPOTIFY_SNAP_SHA256=49646e71a4fa7fa3e61dbd1fbf31be77a0ac757ab0894dd022e2a77d77f60181
RUN <<'EOF2'
#!/bin/bash
set -euo pipefail
work=$(mktemp -d)
cd "$work"
curl -fsSL --retry 5 -o spotify.snap "$SPOTIFY_SNAP_URL"
echo "$SPOTIFY_SNAP_SHA256  spotify.snap" | sha256sum -c -
# apply_extra's two paths, extracted to /opt/spotify instead of /app/extra.
# The snap's apt keys and desktop file belong to its own updater, as in
# apply_extra: the runner starts the app through start.sh.
unsquashfs -quiet -no-progress spotify.snap usr/bin usr/share/spotify
mkdir -p /opt/spotify
mv squashfs-root/usr/* /opt/spotify/
rm -rf squashfs-root
rm -rf /opt/spotify/share/spotify/apt-keys /opt/spotify/share/spotify/spotify.desktop
chmod -R a+rX /opt/spotify
# Fail now, not at a household's first launch, if a library is missing.
missing=$(ldd /opt/spotify/bin/spotify | grep 'not found' || true)
[[ -z $missing ]] || { echo "missing libraries: $missing" >&2; exit 1; }
cd /
rm -rf "$work"
EOF2

COPY --chmod=755 start.sh /usr/local/bin/couchdogs-start

# The third-party notice (ADR 0045). The client is under /opt/spotify, so the
# tool runs again to list it; its licence text is the one the snap ships.
COPY --chmod=644 third-party.yaml /usr/share/licenses/couchdogs/third-party.yaml
RUN couchdogs-notice
CMD ["/usr/local/bin/couchdogs-start"]
