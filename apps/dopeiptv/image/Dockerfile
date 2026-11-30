# syntax=docker/dockerfile:1
# Couchdogs dopeIPTV image (couchdogs-dopeiptv:local): dopeIPTV
# (github.com/slimture/dopeIPTV, GPL-3.0-or-later), an IPTV player for M3U,
# Xtream and Stalker sources. It runs the Couchdogs fork's source
# (github.com/citizenjc/dopeIPTV, release couchdogs-1.7.1.1): upstream v1.7.1
# plus "Add source" in TV mode, which upstream has not released yet. The fork
# is used until upstream releases that feature.
#
# Playback uses libmpv 0.34.1 and FFmpeg 4.4.2 from upstream's v1.7.1 x86_64
# AppImage, unpacked at build time with --appimage-extract (no FUSE). Fedora's
# mpv-libs/ffmpeg-free cannot decode H.264 or HEVC, and nearly all IPTV is
# H.264, so the AppImage's libraries are the only codecs. Only the libraries
# libmpv needs and Fedora lacks are kept, in /opt/dopeiptv-mpv; the AppImage's
# Python and Qt are not used. The app runs on Fedora's python3 with the fork's
# hash-pinned runtime requirements in /opt/dopeiptv/venv. No playlist, channel
# or provider is baked in.
FROM couchdogs-base:local

# Host libraries for both halves. libmpv is loaded by python-mpv, which asks
# ctypes.util.find_library for it: ldconfig is pointed at /opt/dopeiptv-mpv
# below, so the soname is in the cache. PyQt6 comes from its wheel and loads
# the X11 platform plugin, so the xcb-util libraries and fonts are host
# packages (the AppImage used to carry its own copies). The GL stack, libX11,
# libxkbcommon-x11, PulseAudio/ALSA, the Vulkan loader and the C++ runtime
# come from the base. xwininfo reads the screen's size for the scale in
# start.sh.
RUN dnf -y install \
        libwayland-client libwayland-cursor libwayland-egl \
        fontconfig freetype harfbuzz expat libxcb dbus-libs \
        xcb-util xcb-util-image xcb-util-keysyms xcb-util-renderutil \
        xcb-util-wm xcb-util-cursor xwininfo \
        python3 python3-pip python-pip-wheel \
    && dnf clean all

# dopeIPTV 1.7.1, dopeIPTV-1.7.1-x86_64.AppImage. The sha256 is the line for
# this asset in the release's SHA256SUMS (read 2026-11-30):
# 9ec349f5406f072772679a0e0e7c30e67cff7a61756bd1dc4cc44cb65449e17e.
# Only its bundled libmpv and the libraries Fedora lacks are kept.
RUN <<'EOF'
#!/bin/bash
set -euo pipefail
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cd "$work"
curl -fsSL --retry 5 -o dopeiptv.AppImage \
    https://github.com/slimture/dopeIPTV/releases/download/v1.7.1/dopeIPTV-1.7.1-x86_64.AppImage
echo "9ec349f5406f072772679a0e0e7c30e67cff7a61756bd1dc4cc44cb65449e17e  dopeiptv.AppImage" | sha256sum -c -
chmod +x dopeiptv.AppImage
# AppRun at the top of squashfs-root, then usr/dopeiptv (the PyInstaller tree).
./dopeiptv.AppImage --appimage-extract >/dev/null
[[ -x squashfs-root/AppRun ]]
internal=$work/squashfs-root/usr/dopeiptv/_internal
[[ -e $internal/libmpv.so.2 ]]

# Keep libmpv.so.2 and, transitively, the libraries libmpv needs that Fedora
# does not have. Only sonames ldd reports missing are taken from the bundle,
# so Fedora's own build of a library is used where one exists. The loop is the
# closure over the copied set: a copied library can itself pull more from the
# bundle.
dst=/opt/dopeiptv-mpv
install -d "$dst"
cp -aL "$internal/libmpv.so.2" "$dst/"
for _ in $(seq 1 50); do
    missing=$(
        for lib in "$dst"/*.so*; do
            LD_LIBRARY_PATH=$dst ldd "$lib" 2>/dev/null || true
        done | awk '/not found/ { print $1 }' | sort -u
    )
    [[ -n $missing ]] || break
    for soname in $missing; do
        [[ -e $internal/$soname ]] || {
            printf 'missing library not in the AppImage: %s\n' "$soname" >&2
            exit 1
        }
        cp -aL "$internal/$soname" "$dst/"
    done
done
chmod -R a+rX "$dst"

# python-mpv calls ctypes.util.find_library("mpv"); on Linux that reads
# ldconfig's cache (its gcc and ld fallbacks are not installed). Register the
# folder and rebuild the cache, so the app finds libmpv.so.2 by soname without
# a patch to the fork.
printf '%s\n' "$dst" > /etc/ld.so.conf.d/dopeiptv-mpv.conf
ldconfig

# Fail now, not at a household's first launch, if a host library is missing.
missing=$(
    { for lib in "$dst"/*.so*; do ldd "$lib" 2>/dev/null || true; done
      ldd "$dst/libmpv.so.2" 2>/dev/null || true
    } | awk '/not found/ { print }' | sort -u
)
[[ -z $missing ]] || { printf 'missing libraries:\n%s\n' "$missing" >&2; exit 1; }

# Prove the loader and python-mpv's lookup agree, and name the file loaded.
python3 - "$dst" <<'PY'
import ctypes
import ctypes.util
import sys

dst = sys.argv[1]
name = ctypes.util.find_library("mpv")
assert name, "ctypes.util.find_library('mpv') found nothing"
ctypes.CDLL(name)
loaded = [line.split()[-1] for line in open("/proc/self/maps")
          if "libmpv" in line]
assert loaded and all(path.startswith(dst + "/") for path in loaded), loaded
print("libmpv lookup and load OK:", name, "->", loaded[0])
PY

# Two one-second clips for the H.264 and HEVC decode check. The bundled ffmpeg
# has libx264 and libx265; it runs from the whole extracted tree here, and only
# its clips stay in the image. They are tiny, and keep the check runnable from
# inside the built image.
install -d /usr/share/couchdogs/dopeiptv-test
LD_LIBRARY_PATH=$internal "$internal/ffmpeg" -hide_banner -loglevel error \
    -f lavfi -i testsrc2=size=320x240:rate=10 -t 1 \
    -c:v libx264 -pix_fmt yuv420p -movflags +faststart \
    -y /usr/share/couchdogs/dopeiptv-test/h264.mp4
LD_LIBRARY_PATH=$internal "$internal/ffmpeg" -hide_banner -loglevel error \
    -f lavfi -i testsrc2=size=320x240:rate=10 -t 1 \
    -c:v libx265 -pix_fmt yuv420p -tag:v hvc1 -movflags +faststart \
    -y /usr/share/couchdogs/dopeiptv-test/hevc.mp4
chmod 644 /usr/share/couchdogs/dopeiptv-test/*.mp4
EOF

# The fork's source, release couchdogs-1.7.1.1. Its sha256 is the line for
# dopeIPTV-couchdogs-1.7.1.1.tar.gz in that release's SHA256SUMS (read
# 2026-11-30): a1d3278e9fa0fd09ae43ac5561535ef1d7878ec928d559b4b6e40c7d9c14d6fe.
# The source tree is the app (its LICENSE is the one shipped in the notice),
# and the release lock is the fork's own hash-pinned runtime requirement set.
RUN <<'EOF'
#!/bin/bash
set -euo pipefail
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cd "$work"
curl -fsSL --retry 5 -o dopeiptv-fork.tar.gz \
    https://github.com/citizenjc/dopeIPTV/releases/download/couchdogs-1.7.1.1/dopeIPTV-couchdogs-1.7.1.1.tar.gz
echo "a1d3278e9fa0fd09ae43ac5561535ef1d7878ec928d559b4b6e40c7d9c14d6fe  dopeiptv-fork.tar.gz" | sha256sum -c -
tar -xzf dopeiptv-fork.tar.gz
install -d /opt/dopeiptv
cp -a dopeIPTV-couchdogs-1.7.1.1/. /opt/dopeiptv/

# The runtime requirements, still hash-pinned: the release lock also carries
# PyInstaller and the tools the packages are built with, so those entries are
# dropped here. Everything else keeps the fork's own version pins and hashes.
awk '/^[^ #]/ { name = $1; sub(/==.*/, "", name); skip = (name ~ /^(pyinstaller|pyinstaller-hooks-contrib|altgraph|build|pyproject-hooks|setuptools)$/) } !skip' \
    /opt/dopeiptv/packaging/requirements-release.txt > "$work/requirements-runtime.txt"
python3 -m venv /opt/dopeiptv/venv
/opt/dopeiptv/venv/bin/python -m pip install --disable-pip-version-check \
    --no-cache-dir --require-hashes -r "$work/requirements-runtime.txt"

install -D -m 644 /opt/dopeiptv/LICENSE /usr/share/licenses/couchdogs/dopeiptv-LICENSE
chmod -R a+rX /opt/dopeiptv
# Compile once as root: the app runs as retro and cannot write beside its
# source under /opt.
/opt/dopeiptv/venv/bin/python -m compileall -q /opt/dopeiptv/dopeiptv

# Fail now if the app cannot import its own package and load libmpv. This is
# the same lookup start.sh's python3 gets.
cd /opt/dopeiptv
QT_QPA_PLATFORM=offscreen /opt/dopeiptv/venv/bin/python -c \
    'import dopeiptv.media.players as p; assert p._libmpv is not None, p._libmpv_error'

# A real H.264 and HEVC decode through libmpv, headless, with the clips made
# above: the reason the AppImage's libraries are kept at all.
QT_QPA_PLATFORM=offscreen /opt/dopeiptv/venv/bin/python - <<'PY'
import mpv

for name in ("h264", "hevc"):
    path = f"/usr/share/couchdogs/dopeiptv-test/{name}.mp4"
    player = mpv.MPV(vo="null", ao="null", terminal=False, idle=True, config=False)
    player.play(path)
    player.wait_until_playing(timeout=30)
    codec = (player.video_codec or "").lower()
    assert codec.startswith(name), (path, codec)
    print(f"{name}: {player.video_codec} {player.width}x{player.height}")
    player.terminate()
PY
rm -rf "$work"
EOF

COPY --chmod=755 start.sh /usr/local/bin/couchdogs-start

# The third-party notice (ADR 0045). dopeIPTV's own text comes from the fork
# tarball above; the GPL texts of the bundled mpv and FFmpeg are fetched from
# their tags. The notice runs with the app's venv python first on PATH so the
# Python packages it installs (PyQt6, python-mpv, requests, pychromecast and
# their dependencies) are listed with their own licences and PyPI sources.
COPY --chmod=644 third-party.yaml /usr/share/licenses/couchdogs/third-party.yaml
ADD --checksum=sha256:8177f97513213526df2cf6184d8ff986c675afb514d4e68a404010521b880643 https://raw.githubusercontent.com/mpv-player/mpv/v0.34.1/LICENSE.GPL /usr/share/licenses/couchdogs/mpv-LICENSE.GPL
ADD --checksum=sha256:8177f97513213526df2cf6184d8ff986c675afb514d4e68a404010521b880643 https://raw.githubusercontent.com/FFmpeg/FFmpeg/n4.4.2/COPYING.GPLv2 /usr/share/licenses/couchdogs/ffmpeg-COPYING.GPLv2
RUN PATH=/opt/dopeiptv/venv/bin:$PATH couchdogs-notice

CMD ["/usr/local/bin/couchdogs-start"]
