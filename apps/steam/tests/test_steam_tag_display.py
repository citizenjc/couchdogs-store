"""tag-input-display (apps/steam/image/): names the nested display on our window.

A fake xprop lists two windows on the screen's display, ours and another
container's, and records the -set call.
"""
import os
import socket
import subprocess
from pathlib import Path

APP = Path(__file__).resolve().parents[1]
TAGGER = APP / "image" / "tag-input-display"

XPROP = """#!/bin/bash
if [[ $1 == -root ]]; then
    echo "GAMESCOPE_FOCUSABLE_WINDOWS(CARDINAL) = 100, 769, 0, 200, 1000, 0"
    exit 0
fi
if [[ " $* " == *" -set "* ]]; then
    echo "$DISPLAY $*" >> "$CALLS"
    exit 0
fi
case $2 in
    100) printf 'WM_CLASS(STRING) = "couchdogs-kiosk", "couchdogs-kiosk"\\nWM_CLIENT_MACHINE(STRING) = "other"\\n' ;;
    200) printf 'WM_CLASS(STRING) = "%s", "%s"\\nWM_CLIENT_MACHINE(STRING) = "%s"\\n' "$CLASS" "$CLASS" "$HOST" ;;
esac
"""


def run(tmp_path: Path, cls: str, host: str):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (bin_dir / "xprop").write_text(XPROP)
    (bin_dir / "xprop").chmod(0o755)
    calls = tmp_path / "calls"
    env = dict(os.environ, PATH=f"{bin_dir}:{os.environ['PATH']}", CALLS=str(calls),
               CLASS=cls, HOST=host, TAG_TRIES="2", TAG_INTERVAL="0.05")
    r = subprocess.run(["bash", str(TAGGER), ":0", ":1"], env=env, timeout=10,
                       capture_output=True, text=True, check=False)
    return r, calls.read_text().splitlines() if calls.exists() else []


def test_our_gamescope_window_gets_the_nested_display(tmp_path):
    r, calls = run(tmp_path, "gamescope", socket.gethostname())
    assert r.returncode == 0, r.stderr
    assert calls == [":0 -id 200 -f COUCHDOGS_INPUT_DISPLAY 8s -set COUCHDOGS_INPUT_DISPLAY :1"]


def test_another_containers_window_is_left_alone(tmp_path):
    r, calls = run(tmp_path, "gamescope", "someone-else")
    assert r.returncode == 1 and calls == []
    assert "touch stays on the screen's display" in r.stderr


def test_a_window_that_is_not_gamescope_is_left_alone(tmp_path):
    r, calls = run(tmp_path, "steamwebhelper", socket.gethostname())
    assert r.returncode == 1 and calls == []
