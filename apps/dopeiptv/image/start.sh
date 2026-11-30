#!/bin/bash
# Starts dopeIPTV as an X11 client of the screen container's Gamescope (DISPLAY
# comes from the runner). The app is dopeIPTV's own AppImage, unpacked under
# /opt/dopeiptv by the image.
#
# Its settings are QSettings(ORG, ORG) with ORG = "dopeiptv" (dopeiptv/app.py
# 408, dopeiptv/__init__.py), which on Linux is
# ~/.config/dopeiptv/dopeiptv.conf (dopeiptv/core/settings_files.py 157-160
# expects that folder). The app's home folder is the recipe's persistent folder,
# so the file and the user's sources, guide cache and resume points survive a
# restart.
#
# On the first start only, the store seeds two choices:
#   tv_mode_start=true        starts in TV mode (ui/mw_tv.py 228-241).
#   welcome_files_only=true   keeps the first-run guide away. dopeIPTV will not
#                             start in TV mode while that guide is due
#                             (ui/mw_tv.py 228-234, ui/mw_onboarding.py 194-200),
#                             and the image carries no source to give the guide.
#                             The household adds its M3U/Xtream source from
#                             Settings > Sources, or the "Add your own source"
#                             strip after leaving TV mode (Options > Leave TV
#                             mode), which opens the guide again.
#   phone_remote=false        the phone remote's own default (ui/mw_phone.py 54,
#                             244-256): off until the person turns it on.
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
    # login, as dopeiptv/core/settings_files.py keeps it.
    (
        umask 077
        mkdir -p "$conf_dir"
        cat > "$conf" <<'CONF'
[General]
tv_mode_start=true
welcome_files_only=true
phone_remote=false
CONF
    )
fi

# Gamescope is an X server; Qt would otherwise take a Wayland socket if the
# runner happened to export one. TV mode calls showFullScreen itself (ui/mw_tv.py
# 308-309), so the window fills the Gamescope screen.
export QT_QPA_PLATFORM="${QT_QPA_PLATFORM:-xcb}"

# COUCHDOGS_DOPEIPTV_APP is a test hook; the image always uses /opt/dopeiptv.
app=${COUCHDOGS_DOPEIPTV_APP:-/opt/dopeiptv/AppRun}
exec "$app" "$@"
