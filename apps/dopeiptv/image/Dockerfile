# syntax=docker/dockerfile:1
# Couchdogs dopeIPTV image (couchdogs-dopeiptv:local): dopeIPTV
# (github.com/slimture/dopeIPTV, GPL-3.0-or-later), an IPTV player for M3U,
# Xtream and Stalker sources, from its official stable v1.7.1 x86_64 AppImage.
# The AppImage is unpacked at build time with --appimage-extract (no FUSE),
# the method apps/es-de uses; it carries its own libmpv, FFmpeg, Qt and Python
# runtime. No playlist, channel or provider is baked in.
FROM couchdogs-base:local

# What the unpacked tree takes from the host. It bundles its own libraries, but
# PyInstaller keeps the GL stack, Wayland, the C++ runtime and the font stack on
# the host on purpose (pyinstaller/dopeiptv.spec), so the driver and the fonts
# match the machine. The base brings Mesa, libX11 and the C++ runtime;
# libwayland, fontconfig/freetype, harfbuzz/expat and the xcb stack are added
# here. The AppImage carries its own xcb-util-* and libxcb-cursor libraries,
# but the Qt xcb platform plugin is loaded at run time, so the Fedora packages
# are named too: the plugin must resolve even if the bundle path is not first.
# xwininfo reads the screen's size for the scale in start.sh.
# The ldd check below fails the build if anything else is missing.
RUN dnf -y install \
        libwayland-client libwayland-cursor libwayland-egl \
        fontconfig freetype harfbuzz expat libxcb \
        xcb-util xcb-util-image xcb-util-keysyms xcb-util-renderutil \
        xcb-util-wm xcb-util-cursor xwininfo \
    && dnf clean all

# dopeIPTV 1.7.1, dopeIPTV-1.7.1-x86_64.AppImage. The sha256 is the line for
# this asset in the release's SHA256SUMS (read 2026-11-30):
# 9ec349f5406f072772679a0e0e7c30e67cff7a61756bd1dc4cc44cb65449e17e.
RUN <<'EOF'
#!/bin/bash
set -euo pipefail
work=$(mktemp -d)
cd "$work"
curl -fsSL --retry 5 -o dopeiptv.AppImage \
    https://github.com/slimture/dopeIPTV/releases/download/v1.7.1/dopeIPTV-1.7.1-x86_64.AppImage
echo "9ec349f5406f072772679a0e0e7c30e67cff7a61756bd1dc4cc44cb65449e17e  dopeiptv.AppImage" | sha256sum -c -
chmod +x dopeiptv.AppImage
# AppRun at the top of squashfs-root, then usr/dopeiptv (the PyInstaller tree).
./dopeiptv.AppImage --appimage-extract >/dev/null
[[ -x squashfs-root/AppRun ]]
mv squashfs-root /opt/dopeiptv
chmod -R a+rX /opt/dopeiptv
# Fail now, not at a household's first launch, if a host library is missing.
# libmpv is dlopen()ed by python-mpv, and Qt loads its platform plugins at run
# time, so the launcher's own ldd is not enough: with the bundle on the path,
# check every shared object in the tree, the launcher and the bundled ffmpeg.
internal=/opt/dopeiptv/usr/dopeiptv/_internal
missing=""
while IFS= read -r -d '' lib; do
    out=$(LD_LIBRARY_PATH=$internal ldd "$lib" 2>/dev/null | grep 'not found' || true)
    [[ -z $out ]] || missing+="$lib: $out"$'\n'
done < <(find "$internal" -name '*.so*' -type f -print0)
for bin in /opt/dopeiptv/usr/dopeiptv/dopeiptv "$internal/ffmpeg"; do
    out=$(LD_LIBRARY_PATH=$internal ldd "$bin" | grep 'not found' || true)
    [[ -z $out ]] || missing+="$bin: $out"$'\n'
done
[[ -z $missing ]] || { printf 'missing libraries:\n%s' "$missing" >&2; exit 1; }
cd /
rm -rf "$work"
EOF

COPY --chmod=755 start.sh /usr/local/bin/couchdogs-start

# The third-party notice (ADR 0045). The AppImage's own GPL text, and the GPLv2
# text its bundled mpv and FFmpeg use, are fetched from their tags; the
# /opt/dopeiptv tree is declared in third-party.yaml. The base ran the tool, but
# this image adds /opt/dopeiptv, so it runs again last.
COPY --chmod=644 third-party.yaml /usr/share/licenses/couchdogs/third-party.yaml
ADD --checksum=sha256:3972dc9744f6499f0f9b2dbf76696f2ae7ad8af9b23dde66d6af86c9dfb36986 https://raw.githubusercontent.com/slimture/dopeIPTV/v1.7.1/LICENSE /usr/share/licenses/couchdogs/dopeiptv-LICENSE
ADD --checksum=sha256:8177f97513213526df2cf6184d8ff986c675afb514d4e68a404010521b880643 https://raw.githubusercontent.com/mpv-player/mpv/v0.34.1/LICENSE.GPL /usr/share/licenses/couchdogs/mpv-LICENSE.GPL
ADD --checksum=sha256:8177f97513213526df2cf6184d8ff986c675afb514d4e68a404010521b880643 https://raw.githubusercontent.com/FFmpeg/FFmpeg/n4.4.2/COPYING.GPLv2 /usr/share/licenses/couchdogs/ffmpeg-COPYING.GPLv2
RUN couchdogs-notice
CMD ["/usr/local/bin/couchdogs-start"]
