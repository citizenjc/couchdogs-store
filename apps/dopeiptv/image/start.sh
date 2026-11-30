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
# On the first start only, the store seeds three choices:
#   tv_mode_start=true   starts in TV mode (ui/mw_tv._maybe_start_tv_mode). On
#                        the very first launch the app's guide comes first: the
#                        pad works only inside TV mode, and neither the guide
#                        nor TV mode can add a source from it. The household
#                        enters the first source with a keyboard or mouse, and
#                        the next launch enters TV mode by itself.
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
CONF
    )
fi

# Gamescope is an X server; Qt would otherwise take a Wayland socket if the
# runner happened to export one. TV mode's enter_tv_mode calls showFullScreen,
# so the window fills the Gamescope screen.
export QT_QPA_PLATFORM="${QT_QPA_PLATFORM:-xcb}"

# COUCHDOGS_DOPEIPTV_APP is a test hook; the image always uses /opt/dopeiptv.
app=${COUCHDOGS_DOPEIPTV_APP:-/opt/dopeiptv/AppRun}
exec "$app" "$@"
