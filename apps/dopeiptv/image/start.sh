#!/bin/bash
# Starts dopeIPTV as an X11 client of the screen container's Gamescope (DISPLAY
# comes from the runner). The app is dopeIPTV's own AppImage, unpacked under
# /opt/dopeiptv by the image.
#
# Its settings are QSettings(ORG, ORG) with ORG = "dopeiptv"
# (dopeiptv/__init__.py and app.py's _settings_at_start), which on Linux is
# ~/.config/dopeiptv/dopeiptv.conf (core/settings_files.protect expects that
# folder). The app's home folder is the recipe's persistent folder, so the file
# and the user's sources, guide cache and resume points survive a restart.
#
# On the first start only, the store seeds four choices:
#   tv_mode_start=true   starts in TV mode (ui/mw_tv._maybe_start_tv_mode).
#   welcome_files_only=true
#                        skips the first-run guide, which is a desktop dialog
#                        and would otherwise come before TV mode until a source
#                        exists (ui/mw_onboarding._welcome_due). It is read only
#                        while no source is stored. TV mode cannot add a source,
#                        so the household adds the first one once with a
#                        keyboard or mouse: Back twice on TV mode's Home leaves
#                        it, then the window's own source settings.
#   phone_remote=false   the phone remote stays off until the person turns it
#                        on (ui/mw_phone.ON_KEY and _phone_apply).
#   check_updates=false  the image is pinned to v1.7.1, so an in-app update
#                        cannot install anything (ui/set_system's update switch,
#                        read by ui/mw_updates._maybe_check_updates).
# Later starts leave the file alone, so the household's own choices persist.
set -euo pipefail

if [[ -z ${DISPLAY:-} ]]; then
    echo "couchdogs: DISPLAY is not set, dopeIPTV needs the screen's X server" >&2
    exit 1
fi

conf_dir="${XDG_CONFIG_HOME:-$HOME/.config}/dopeiptv"
conf="$conf_dir/dopeiptv.conf"

if [[ ! -e "$conf" ]]; then
    # 0700 folder, 0600 file from the first byte: it later holds the source's
    # login, as core/settings_files.protect keeps it.
    (
        umask 077
        mkdir -p "$conf_dir"
        cat > "$conf" <<'CONF'
[General]
tv_mode_start=true
phone_remote=false
check_updates=false
welcome_files_only=true
CONF
    )
fi

# Gamescope is an X server; Qt would otherwise take a Wayland socket if the
# runner happened to export one. TV mode's enter_tv_mode calls showFullScreen,
# so the window fills the Gamescope screen.
export QT_QPA_PLATFORM="${QT_QPA_PLATFORM:-xcb}"

# Qt does not scale itself to a TV: on the 4K screen the welcome guide came out
# a quarter of the size and unreadable from the couch (2026-11-30, as Spotify
# did). Scale as if the screen were 1080p (1 on a 1080p TV, 2 on 4K), read from
# X. Without xwininfo or a size it stays at 1.
if [[ -z ${QT_SCALE_FACTOR:-} ]]; then
    height=$(xwininfo -root 2>/dev/null | awk '/Height:/ {print $2}' || true)
    QT_SCALE_FACTOR=$(awk -v h="${height:-1080}" 'BEGIN { s = h / 1080; if (s < 1) s = 1; printf "%.2f", s }')
    export QT_SCALE_FACTOR
fi

# COUCHDOGS_DOPEIPTV_APP is a test hook; the image always uses /opt/dopeiptv.
app=${COUCHDOGS_DOPEIPTV_APP:-/opt/dopeiptv/AppRun}
exec "$app" "$@"
