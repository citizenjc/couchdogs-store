"""The Plex start script restarts a live app whose QtWebEngine UI died.

A live Plex tree showed what the earlier check missed: the renderer keeps the
zygote's command line (--type=zygote), so a type label cannot tell it apart.
The renderer is the QtWebEngineProc whose parent is another QtWebEngineProc;
the idle zygotes' parent is plex-bin. These tests fake exactly that tree with
flatpak, a zygote and a renderer in a temporary PATH.
"""
import os
import signal
import subprocess
import time
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
START = REPO / "apps/plex/image/start.sh"


def write(path: Path, text: str) -> None:
    path.write_text(text)
    path.chmod(0o755)


FAKE_FLATPAK = """#!/bin/bash
set -u
echo "run $*" >> "$FAKE_LOG"
count=0
[ -f "$FAKE_STATE/count" ] && count=$(cat "$FAKE_STATE/count")
count=$((count + 1))
echo "$count" > "$FAKE_STATE/count"
if [ "$FAKE_SCENARIO" = exit ]; then
    exit "${FAKE_EXIT:-0}"
fi
"$FAKE_BIN/QtWebEngineProcess" --type=zygote &
zygote=$!
echo "$zygote" > "$FAKE_ZYGOTE_PID"
if [ "$FAKE_SCENARIO" = ui ] && [ "$count" -ge 2 ]; then
    sleep 0.3
    kill "$zygote" 2>/dev/null || true
    [ -f "$FAKE_UI_PID" ] && kill "$(cat "$FAKE_UI_PID")" 2>/dev/null || true
    exit 0
fi
if [ "$FAKE_SCENARIO" = limit ]; then
    sleep 0.3
    [ -f "$FAKE_UI_PID" ] && kill "$(cat "$FAKE_UI_PID")" 2>/dev/null || true
fi
while :; do sleep 1; done
"""

FAKE_ZYGOTE = """#!/bin/bash
set -u
# The same executable plays both roles, as QtWebEngine's fork does: the
# renderer keeps the zygote's command line, so only its parent tells them
# apart.
if [ "${1:-}" = "--type=renderer" ]; then
    while :; do sleep 1; done
fi
"$FAKE_BIN/QtWebEngineProcess" --type=renderer &
echo $! > "$FAKE_UI_PID"
while :; do sleep 1; done
"""


class Plex:
    def __init__(self, tmp_path: Path):
        self.tmp = tmp_path
        self.bin = tmp_path / "bin"
        self.state = tmp_path / "state"
        self.bin.mkdir()
        self.state.mkdir()
        self.log = tmp_path / "out"
        self.ui_pid = self.state / "ui_pid"
        self.zygote_pid = self.state / "zygote_pid"
        write(self.bin / "flatpak", FAKE_FLATPAK)
        write(self.bin / "QtWebEngineProcess", FAKE_ZYGOTE)
        self.proc: subprocess.Popen | None = None

    def start(self, scenario: str, max_recoveries: int = 2, exit_code: int = 0,
              poll: str = "0.05") -> subprocess.Popen:
        env = os.environ.copy()
        env.update({
            "PATH": f"{self.bin}:{env['PATH']}",
            "DISPLAY": ":0",
            "FAKE_BIN": str(self.bin),
            "FAKE_STATE": str(self.state),
            "FAKE_LOG": str(self.log),
            "FAKE_UI_PID": str(self.ui_pid),
            "FAKE_ZYGOTE_PID": str(self.zygote_pid),
            "FAKE_SCENARIO": scenario,
            "FAKE_EXIT": str(exit_code),
            "COUCHDOGS_PLEX_POLL": poll,
            "COUCHDOGS_PLEX_MISSING_CHECKS": "3",
            "COUCHDOGS_PLEX_RECOVER_WINDOW": "60",
            "COUCHDOGS_PLEX_MAX_RECOVERIES": str(max_recoveries),
            "COUCHDOGS_PLEX_STOP_GRACE": "1",
        })
        self.proc = subprocess.Popen(
            ["bash", str(START)],
            cwd=self.tmp,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
        return self.proc

    def wait_for(self, path: Path, timeout: float = 5.0) -> None:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if path.exists():
                return
            time.sleep(0.01)
        raise AssertionError(f"timed out waiting for {path}")

    def output(self) -> str:
        assert self.proc is not None
        out, _ = self.proc.communicate(timeout=15)
        return out

    def cleanup(self) -> None:
        if self.proc is not None and self.proc.poll() is None:
            self.proc.kill()
            self.proc.wait()
        for path in (self.ui_pid, self.zygote_pid):
            if not path.exists():
                continue
            try:
                os.kill(int(path.read_text()), signal.SIGKILL)
            except (ProcessLookupError, ValueError):
                pass


@pytest.fixture
def plex(tmp_path):
    runner = Plex(tmp_path)
    try:
        yield runner
    finally:
        runner.cleanup()


def test_normal_exit_keeps_the_exit_code(plex):
    plex.start("exit", exit_code=7)
    out = plex.output()
    assert plex.proc.returncode == 7
    assert "restarting Plex" not in out


def test_killed_renderer_restarts_once_then_exits(plex):
    plex.start("ui")
    plex.wait_for(plex.ui_pid)
    time.sleep(0.3)
    os.kill(int(plex.ui_pid.read_text()), signal.SIGKILL)
    out = plex.output()
    assert plex.proc.returncode == 0
    assert out.count("restarting Plex") == 1
    assert "1/2" in out
    assert (plex.state / "count").read_text().strip() == "2"


def test_sigterm_stops_plex_promptly(plex):
    plex.start("sigterm")
    plex.wait_for(plex.ui_pid)
    time.sleep(0.2)
    renderer = int(plex.ui_pid.read_text())
    started = time.monotonic()
    plex.proc.send_signal(signal.SIGTERM)
    out = plex.output()
    elapsed = time.monotonic() - started
    assert plex.proc.returncode == 143
    assert elapsed < 5
    assert "restarting Plex" not in out
    with pytest.raises(ProcessLookupError):
        os.kill(renderer, 0)


def test_restart_limit_gives_up(plex):
    plex.start("limit", max_recoveries=2)
    out = plex.output()
    assert plex.proc.returncode == 1
    assert out.count("restarting Plex") == 2
    assert "giving up" in out


def test_sigterm_production_poll_finishes_under_two_seconds(plex):
    plex.start("sigterm", poll="5")
    plex.wait_for(plex.ui_pid)
    started = time.monotonic()
    plex.proc.send_signal(signal.SIGTERM)
    out = plex.output()
    elapsed = time.monotonic() - started
    assert plex.proc.returncode == 143
    assert elapsed < 2
    assert "restarting Plex" not in out


def test_normal_exit_production_poll_returns_quickly(plex):
    plex.start("exit", exit_code=7, poll="5")
    started = time.monotonic()
    out = plex.output()
    elapsed = time.monotonic() - started
    assert plex.proc.returncode == 7
    assert elapsed < 2
    assert "restarting Plex" not in out
